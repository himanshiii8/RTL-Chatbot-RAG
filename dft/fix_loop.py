# dft/fix_loop.py: propose RTL fixes, and let the DFT flow judge them.
# Attempt 1 is a deterministic rule-based repair. If the flow still rejects the
# result, the LLM proposes fixes (RTL only), using the rejection logs as feedback.
import os
import re
import sys

import requests

import run_flow
import scan_insert

MODEL = "llama3.2"
MAX_ATTEMPTS = 3         # LLM attempts after the rule-based repair
FENCE = "`" * 3          # three backticks, built here so none appear in the source


def ask_llm(prompt, temperature):
    resp = requests.post(
        "http://localhost:11434/api/generate",
        json={"model": MODEL, "prompt": prompt, "stream": False,
              "options": {"temperature": temperature}},
        timeout=180,
    )
    return resp.json()["response"]


def extract_verilog(reply):
    # 1. prefer a fenced code block
    pattern = FENCE + r"(?:systemverilog|verilog)?\s*\n(.*?)" + FENCE
    m = re.search(pattern, reply, re.DOTALL)
    code = m.group(1) if m else reply
    # 2. keep only module ... endmodule, so any explanation text around it is dropped
    mod = re.search(r"module\b.*?endmodule", code, re.DOTALL)
    if mod:
        code = mod.group(0)
    return code.strip() + "\n"


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return re.sub(r"//.*", "", text)


def ports(text):
    text = strip_comments(text)
    pat = r"\b(?:input|output)\s+(?:wire\s+|reg\s+)*(?:signed\s+)?(?:\[[^\]]*\]\s*)?(\w+)"
    return set(re.findall(pat, text))


def interface_problems(original, candidate):
    # the fix must keep the module name, ports and register unchanged
    problems = []
    mod_o = re.search(r"module\s+(\w+)", original)
    mod_c = re.search(r"module\s+(\w+)", candidate)
    if not mod_c:
        return ["no module found in the reply"]
    if mod_o.group(1) != mod_c.group(1):
        problems.append(f"module name changed to {mod_c.group(1)}")
    if not scan_insert.REG_PATTERN.search(candidate):
        problems.append("the 'output reg [N:0] name' declaration is missing")
    elif scan_insert.find_register(original) != scan_insert.find_register(candidate):
        problems.append("register name or width changed")
    po, pc = ports(original), ports(candidate)
    if po != pc:
        problems.append(f"port list changed (expected {sorted(po)}, got {sorted(pc)})")
    n_o = len(re.findall(r"\balways\b", strip_comments(original)))
    n_c = len(re.findall(r"\balways\b", strip_comments(candidate)))
    if n_o != n_c:
        problems.append(f"number of always blocks changed (expected {n_o}, got {n_c})")
    return problems


def is_clean(r):
    # accepted only if: no rule violations, and the chain test passed
    return not r["violations"] and r.get("chain_test") == "PASS"


def describe(r):
    if "error" in r:
        return r["error"]
    parts = [f"Line {n}: {m}" for n, m in r["violations"]]
    parts.append("chain test: " + r.get("chain_test", "not run"))
    return "; ".join(parts)


def rule_fix(code, violations):
    # deterministic repair of the two mechanical violations
    lines = code.split("\n")
    flagged = {n for n, m in violations if m.startswith("Blocking")}
    for n in flagged:
        # blocking '=' becomes non-blocking '<=' on the flagged line only
        lines[n - 1] = re.sub(r"(?<![<>=!])=(?!=)", "<=", lines[n - 1])
    fixed = "\n".join(lines)
    # async reset becomes synchronous: drop the second edge from the sensitivity list
    fixed = re.sub(
        r"always\s*@\s*\(\s*(posedge|negedge)\s+(\w+)\s+or\s+(?:posedge|negedge)\s+\w+\s*\)",
        r"always @(\1 \2)", fixed)
    return fixed


def build_prompt(code, violations, history, context):
    found = "\n".join(f"- Line {n}: {m}" for n, m in violations)
    return f"""You are fixing Verilog RTL so that it passes DFT (scan) checks. Edit the RTL only.

Rules:
- Keep the module name, all ports, and the output register name and width exactly the same.
- Declare ports exactly as in the original code. Do not add wire keywords.
- Only change operators and the sensitivity list: use non-blocking assignments (<=) in the clocked block, and a synchronous reset (always @(posedge clk) only, no reset edge).
- Do NOT add, remove or duplicate any statement. The module must have exactly one always block.
- Return the complete corrected module inside one {FENCE}verilog block and nothing else.

Example of a correct fix (a different module):
Before:
{FENCE}verilog
always @(posedge clk or posedge rst) begin
    if (rst) q = 4'b0000;
    else if (en) q = q + 1;
end
{FENCE}
After:
{FENCE}verilog
always @(posedge clk) begin
    if (rst) q <= 4'b0000;
    else if (en) q <= q + 1;
end
{FENCE}

Knowledge base notes:
{context}

Violations found:
{found}

{history}
Code to fix:
{FENCE}verilog
{code}
{FENCE}"""


def fix(src_path, context="", max_attempts=MAX_ATTEMPTS):
    with open(src_path, encoding="utf-8") as f:
        original = f.read()
    first = run_flow.run_flow(src_path)
    if is_clean(first):
        return {"clean": True, "fixed": True, "attempts": [], "code": original}
    os.makedirs("scan_out", exist_ok=True)
    attempts = []
    history = ""

    # attempt 1: deterministic rule-based repair, judged by the same flow
    cand = rule_fix(original, first["violations"])
    if cand.strip() != original.strip():
        path = os.path.join("scan_out", "fix_attempt1.v")
        with open(path, "w", encoding="utf-8") as f:
            f.write(cand)
        result = run_flow.run_flow(path)
        accepted = is_clean(result)
        log = "rule-based repair. " + describe(result)
        attempts.append({"n": 1, "code": cand, "log": log,
                         "accepted": accepted, "result": result})
        if accepted:
            return {"clean": False, "fixed": True, "attempts": attempts, "code": cand}
        history += f"Rule-based repair was rejected: {describe(result)}\n"

    # LLM attempts, with the rejection logs fed into the next try
    start = len(attempts) + 1
    for n in range(start, start + max_attempts):
        temperature = 0.1 + 0.2 * (n - start)      # 0.1, 0.3, 0.5
        prompt = build_prompt(original, first["violations"], history, context)
        candidate = extract_verilog(ask_llm(prompt, temperature))
        cand_path = os.path.join("scan_out", f"fix_attempt{n}.v")
        with open(cand_path, "w", encoding="utf-8") as f:
            f.write(candidate)
        problems = interface_problems(original, candidate)
        if problems:
            result = None
            accepted = False
            log = "LLM proposal. interface changed: " + "; ".join(problems)
        else:
            result = run_flow.run_flow(cand_path)
            accepted = is_clean(result)
            log = "LLM proposal. " + describe(result)
        attempts.append({"n": n, "code": candidate, "log": log,
                         "accepted": accepted, "result": result})
        if accepted:
            return {"clean": False, "fixed": True, "attempts": attempts, "code": candidate}
        history += f"Attempt {n} was rejected: {log}\n"
    return {"clean": False, "fixed": False, "attempts": attempts, "code": original}


if __name__ == "__main__":
    out = fix(sys.argv[1])
    if out["clean"]:
        print("Block is already clean")
    for a in out["attempts"]:
        print(f"--- Attempt {a['n']}: {'ACCEPTED' if a['accepted'] else 'rejected'}")
        print("   ", a["log"])
    print("FIXED" if out["fixed"] else "NOT FIXED")
    if out["fixed"] and not out["clean"]:
        print(out["code"])
