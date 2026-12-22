# dft/run_flow.py: rule check -> scan insertion -> chain test, in one command
import os
import re
import subprocess
import sys

import rule_checker
import scan_insert

TB_TEMPLATE = """`timescale 1ns/1ps
module chain_tb;
    reg clk = 0;
{decls}
    wire scan_out;
    wire [{hi}:0] {reg};

    {mod}_scan dut ({conns});

    always #5 clk = ~clk;

    localparam N = {n};
    reg [7:0] pattern = 8'b10110010;
    integer i, j, errors;

    initial begin
        $dumpfile("{vcd}");
        $dumpvars(0, chain_tb);
        errors = 0;
        #12 rst = 0;
        scan_en = 1;
        for (i = 0; i < 8 + N; i = i + 1) begin
            scan_in = (i < 8) ? pattern[7-i] : 1'b0;
            @(posedge clk); #1;
            j = i - (N - 1);
            if (j >= 0 && j < 8) begin
                if (scan_out !== pattern[7-j]) errors = errors + 1;
            end
        end
        if (errors == 0) $display("CHAIN TEST PASS");
        else             $display("CHAIN TEST FAIL: %0d mismatches", errors);
        $finish;
    end
endmodule
"""

def run_flow(src, inject_fault=False):
    result = {"block": os.path.basename(src)}
    with open(src, encoding="utf-8") as f:
        text = f.read()
    lines = text.splitlines()

    # 1. DFT rule check
    violations = (rule_checker.check_async_reset(lines)
                  + rule_checker.check_blocking_in_clocked(lines))
    violations.sort()
    result["violations"] = violations

    # 2. scan insertion
    if not scan_insert.REG_PATTERN.search(text):
        result["error"] = "No 'output reg [N:0] name' register found"
        return result
    name, width = scan_insert.find_register(text)
    mod = re.search(r"module\s+(\w+)", text).group(1)
    scan_text = scan_insert.add_ports(text)
    scan_text = scan_insert.add_shift_branch(scan_text, name, width)
    scan_text = scan_insert.add_scan_out(scan_text, name, width)
    scan_text = scan_insert.rename_module(scan_text)
    if inject_fault:
    # stuck-at-0 fault: scan_out is tied to 0
        scan_text = re.sub(r"assign\s+scan_out\s*=\s*[^;]+;",
                           "assign scan_out = 1'b0;  // injected stuck-at-0 fault",
                           scan_text)

    os.makedirs("scan_out", exist_ok=True)
    base = os.path.splitext(os.path.basename(src))[0]
    scan_file = os.path.join("scan_out", base + "_scan.v")
    with open(scan_file, "w", encoding="utf-8") as f:
        f.write(scan_text)
    result["scan_file"] = scan_file
    result["chain_length"] = width
    result["fault_injected"] = inject_fault

    # 3. generate the chain testbench from the port list
    clean = re.sub(r"//.*", "", scan_text)
    inputs = [p for p in re.findall(r"input\s+(\w+)", clean) if p != "clk"]
    decls = "\n".join(f"    reg {p} = {1 if p == 'rst' else 0};" for p in inputs)
    conns = ", ".join([".clk(clk)"] + [f".{p}({p})" for p in inputs]
                      + [".scan_out(scan_out)", f".{name}({name})"])
    vcd_file = os.path.join("scan_out", base + ("_fault" if inject_fault else "") + ".vcd").replace("\\", "/")
    result["vcd_file"] = vcd_file
    tb = TB_TEMPLATE.format(decls=decls, hi=width - 1, reg=name,
                            mod=mod, conns=conns, n=width, vcd=vcd_file)
    tb_file = os.path.join("scan_out", base + "_chain_tb.v")
    with open(tb_file, "w", encoding="utf-8") as f:
        f.write(tb)

    # 4. compile and simulate
    sim = os.path.join("scan_out", base + ".out")
    comp = subprocess.run(["iverilog", "-o", sim, scan_file, tb_file],
                          capture_output=True, text=True)
    if comp.returncode != 0:
        result["chain_test"] = "COMPILE ERROR: " + comp.stderr.strip()
        return result
    run = subprocess.run(["vvp", sim], capture_output=True, text=True)
    result["chain_test"] = "PASS" if "CHAIN TEST PASS" in run.stdout else "FAIL"
    return result

if __name__ == "__main__":
    r = run_flow(sys.argv[1])
    print(f"=== DFT flow: {r['block']} ===")
    print(f"Rule check: {len(r['violations'])} violation(s)")
    for line_no, message in r["violations"]:
        print(f"  Line {line_no}: {message}")
    if "error" in r:
        print("Error:", r["error"])
    else:
        print(f"Scan insertion: {r['scan_file']} (chain length {r['chain_length']})")
        print("Chain test:", r["chain_test"])