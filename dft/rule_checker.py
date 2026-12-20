# dft/rule_checker.py: flags DFT problems in a Verilog file
import re
import sys

# Rule 1: async reset. Looks for an always block whose sensitivity list
# has an edge on the clock AND an edge on another signal.
ASYNC_PATTERN = re.compile(r"always\s*@\s*\(\s*(posedge|negedge)\s+\w+\s+or\s+(posedge|negedge)\s+\w+")

def check_async_reset(lines):
    findings = []
    for line_no, line in enumerate(lines, start=1):
        if ASYNC_PATTERN.search(line):
            message = "Async reset found. It can clear flops during scan shifting, so it must be controllable in test mode."
            findings.append((line_no, message))
    return findings

# Rule 2: blocking assignment (=) inside a clocked block
# lone '=' only: not <=, >=, == or !=
BLOCKING = re.compile(r"(?<![<>=!])=(?!=)")
CLOCKED  = re.compile(r"always\s*@\s*\(\s*(posedge|negedge)")

def check_blocking_in_clocked(lines):
    findings = []
    in_clocked = False
    depth = 0
    for line_no, line in enumerate(lines, start=1):
        code = line.split("//")[0]            # ignore comments
        if CLOCKED.search(code):
            in_clocked = True
            depth = 0
        if in_clocked:
            if BLOCKING.search(code):
                findings.append((line_no, "Blocking assignment (=) in a clocked block. Use non-blocking (<=) so scan chains shift correctly."))
            depth += len(re.findall(r"\bbegin\b", code))
            depth -= len(re.findall(r"\bend\b", code))
            if depth <= 0:
                in_clocked = False
    return findings

if __name__ == "__main__":
    path = sys.argv[1]
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    results = check_async_reset(lines) + check_blocking_in_clocked(lines)
    results.sort()
    if not results:
        print("No DFT violations found")
    for line_no, message in results:
        print(f"Line {line_no}: {message}")