# dft/scan_insert.py: adds a scan chain to a simple Verilog block
import os
import re
import sys

REG_PATTERN = re.compile(r"output\s+reg\s*\[(\d+):0\]\s*(\w+)")
SCAN_PORTS = "\n    input        scan_in,\n    input        scan_en,\n    output       scan_out,"

def find_register(text):
    m = REG_PATTERN.search(text)
    return m.group(2), int(m.group(1)) + 1

def add_ports(text):
    # put the scan ports right after "module <name> ("
    return re.sub(r"(module\s+\w+\s*\()", r"\1" + SCAN_PORTS, text, count=1)

def add_shift_branch(text, name, width):
    out = []
    done = False
    for line in text.split("\n"):
        if not done and "else if" in line:
            indent = line[:len(line) - len(line.lstrip())]
            out.append(f"{indent}else if (scan_en)                 // scan shift mode")
            out.append(f"{indent}    {name} <= {{{name}[{width-2}:0], scan_in}};")
            done = True
        out.append(line)
    return "\n".join(out)

def add_scan_out(text, name, width):
    # the last flop of the chain drives scan_out
    i = text.rfind("endmodule")
    return text[:i] + f"    assign scan_out = {name}[{width-1}];\n\n" + text[i:]

def rename_module(text):
    # shift4 becomes shift4_scan, so both versions can exist side by side
    return re.sub(r"(module\s+)(\w+)", r"\1\2_scan", text, count=1)

if __name__ == "__main__":
    src = sys.argv[1]
    with open(src, encoding="utf-8") as f:
        text = f.read()
    name, width = find_register(text)
    text = add_ports(text)
    text = add_shift_branch(text, name, width)
    text = add_scan_out(text, name, width)
    text = rename_module(text)

    os.makedirs("scan_out", exist_ok=True)
    base = os.path.splitext(os.path.basename(src))[0]
    dest = os.path.join("scan_out", base + "_scan.v")
    with open(dest, "w", encoding="utf-8") as f:
        f.write(text)
    print("Scan version written to", dest)