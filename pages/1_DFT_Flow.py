# pages/1_DFT_Flow.py: runs the DFT flow from the browser
import glob
import os
import sys

import streamlit as st

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "dft"))
import run_flow

st.set_page_config(page_title="DFT Flow", page_icon="🔌")
st.title("DFT Flow")
st.write("Rule check, then scan insertion, then a scan chain test in Icarus Verilog.")

source = st.radio("Input", ["IP library block", "Paste Verilog"])

os.makedirs("scan_out", exist_ok=True)
src_path = None

if source == "IP library block":
    files = sorted(glob.glob("ip_library/*.v"))
    files = [f for f in files if not f.endswith("_tb.v")]
    src_path = st.selectbox("Block", files)
else:
    code = st.text_area("Verilog", height=250)
    if code.strip():
        src_path = os.path.join("scan_out", "pasted.v")
        with open(src_path, "w", encoding="utf-8") as f:
            f.write(code)
inject = st.checkbox("Inject stuck-at-0 fault on scan_out")
if src_path and st.button("Run DFT flow"):
    r = run_flow.run_flow(src_path, inject)

    st.subheader("1. DFT rule check")
    if r["violations"]:
        for line_no, message in r["violations"]:
            st.error(f"Line {line_no}: {message}")
    else:
        st.success("No DFT violations found")

    if "error" in r:
        st.warning(r["error"])
    else:
        st.subheader("2. Scan insertion")
        st.caption(f"Chain length: {r['chain_length']} flops")
        with open(r["scan_file"], encoding="utf-8") as f:
            st.code(f.read(), language="verilog")

        st.subheader("3. Chain test")
        if r["chain_test"] == "PASS":
            st.success("Scan chain test PASSED")
        else:
            if r.get("fault_injected"):
                st.error("Chain test FAILED, so the injected stuck-at-0 fault was detected.")
            else:
                st.error(r["chain_test"])