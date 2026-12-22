# pages/1_DFT_Flow.py: runs the DFT flow from the browser
import glob
import os
import sys

import streamlit as st

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "dft"))
import run_flow
import waveform
import requests
from langchain_community.vectorstores import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
st.set_page_config(page_title="DFT Flow", page_icon="🔌")
st.title("DFT Flow")
st.write("Rule check, then scan insertion, then a scan chain test in Icarus Verilog.")
@st.cache_resource
def load_vectorstore():
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    return Chroma(persist_directory="chroma_db_dft", embedding_function=embeddings)

def explain(r):
    notes = []
    if "chain_test" in r:
        n = r.get("chain_length", "N")
        result = r["chain_test"]
        if result.startswith("COMPILE ERROR"):
            notes.append("The generated scan Verilog did not compile, so the chain test could not run.")
        elif r.get("fault_injected"):
            if result == "PASS":
                notes.append("A stuck-at-0 fault was injected on scan_out, but the chain test still passed. A working test should fail here, so the test needs checking.")
            else:
                notes.append("A stuck-at-0 fault was injected on scan_out and the chain test FAILED. The test detected the defect, which is the correct result.")
        else:
            if result == "PASS":
                notes.append(f"The chain test passed: the pattern shifted through all {n} flops and appeared at scan_out unchanged. This shows the scan chain itself works. It does not test the block's logic.")
            else:
                notes.append("The chain test failed with no fault injected, so the scan chain is broken (for example a wrong connection).")
    elif "error" in r:
        notes.append("Scan insertion was skipped. This prototype only handles blocks with a multi-bit register declared as 'output reg [N:0] name'. This is a limitation of the tool, not a design error.")
    text = "\n\n".join(notes)

    if r["violations"]:
        violations = [f"Line {n}: {m}" for n, m in r["violations"]]
        query = "scan chain " + " ".join(m for _, m in r["violations"])
        try:
            docs = load_vectorstore().similarity_search(query, k=3)
        except Exception:
            load_vectorstore.clear()
            try:
                docs = load_vectorstore().similarity_search(query, k=3)
            except Exception as e:
                return text + f"\n\nViolation advice unavailable (knowledge base error: {e})."
        context = "\n\n".join(d.page_content for d in docs)
        prompt = f"""You are a DFT engineer. Use ONLY the context below. Do not invent terms.
If the context does not say how to fix something, say the fix is not in the knowledge base.

Context:
{context}

These rule violations were found:
{violations}

For each violation write two short sentences: why it breaks scan testing, and how to fix it. Say nothing about anything else."""
        try:
            resp = requests.post(
                "http://localhost:11434/api/generate",
                json={"model": "llama3.2", "prompt": prompt, "stream": False,
                      "options": {"temperature": 0.1}},
                timeout=120,
            )
            text += "\n\n**Why the violations matter and how to fix them:**\n\n" + resp.json()["response"]
        except Exception as e:
            text += f"\n\nCould not reach Ollama: {e}"
    return text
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
    if r.get("vcd_file") and os.path.exists(r["vcd_file"]):
        st.subheader("Waveform")
        label = r["block"] + (" (fault injected)" if r.get("fault_injected") else "")
        st.pyplot(waveform.draw(r["vcd_file"], label))
    st.subheader("4. Explanation")
    with st.spinner("Explaining the results..."):
        st.write(explain(r))