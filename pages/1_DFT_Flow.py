# pages/1_DFT_Flow.py: runs the DFT flow from the browser
import glob
import os
import sys

import matplotlib.pyplot as plt
import requests
import streamlit as st
from langchain_community.vectorstores import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "dft"))
import fix_loop
import run_flow
import waveform

DB_DIR = "chroma_db_dft"      # must match DB_DIR in build_db.py


@st.cache_resource
def load_vectorstore():
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    return Chroma(persist_directory=DB_DIR, embedding_function=embeddings)


def search_kb(query, k=3):
    # ChromaDB sometimes fails on the first load: clear the cache and retry once
    try:
        return load_vectorstore().similarity_search(query, k=k)
    except Exception:
        load_vectorstore.clear()
        return load_vectorstore().similarity_search(query, k=k)


def explain(r):
    # status text is written in code, so the LLM cannot misreport a PASS or FAIL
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

    # the LLM is used only to explain violations, from the knowledge base
    if r["violations"]:
        violations = [f"Line {n}: {m}" for n, m in r["violations"]]
        query = "scan chain " + " ".join(m for _, m in r["violations"])
        try:
            docs = search_kb(query)
        except Exception as e:
            return text + f"\n\nViolation advice unavailable (knowledge base error: {e})."
        context = "\n\n".join(d.page_content for d in docs)
        prompt = f"""You are a DFT engineer. Use ONLY the context below. Do not invent terms.
If the context does not say how to fix something, say the fix is not in the knowledge base.

Context:
{context}

These rule violations were found:
{chr(10).join(violations)}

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


st.set_page_config(page_title="DFT Flow", page_icon="🔌")
st.title("DFT Flow")
st.write("Rule check, then scan insertion, then a scan chain test in Icarus Verilog.")

source = st.radio("Input", ["IP library block", "Broken example", "Paste Verilog"])

os.makedirs("scan_out", exist_ok=True)
src_path = None

if source == "IP library block":
    files = sorted(glob.glob("ip_library/*.v"))
    files = [f for f in files if not f.endswith("_tb.v")]
    src_path = st.selectbox("Block", files)
elif source == "Broken example":
    files = sorted(glob.glob("tests/bad_counter_*.v"))
    src_path = st.selectbox("Broken block", files)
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
            fig = waveform.draw(r["vcd_file"], label)
            st.pyplot(fig)
            plt.close(fig)

    st.subheader("4. Explanation")
    with st.spinner("Explaining the results..."):
        st.write(explain(r))

if src_path:
    st.divider()
    st.subheader("AI fix proposal")
    st.caption("A rule-based repair is tried first, then the LLM (RTL only). The DFT flow decides whether a fix is accepted.")
    if st.button("Propose a fix"):
        try:
            docs = search_kb("fix asynchronous reset and blocking assignment for scan", k=2)
            context = "\n\n".join(d.page_content for d in docs)
        except Exception:
            context = ""
        with st.spinner("Repairing and re-running the DFT flow..."):
            out = fix_loop.fix(src_path, context)
        if out["clean"]:
            st.success("This block already passes the DFT checks. Nothing to fix.")
        else:
            for a in out["attempts"]:
                label = f"Attempt {a['n']}: " + ("ACCEPTED" if a["accepted"] else "rejected")
                with st.expander(label, expanded=a["accepted"]):
                    st.write(a["log"])
                    st.code(a["code"], language="verilog")
            if out["fixed"]:
                st.success("Fix accepted: the corrected block passes the rule check and the scan chain test.")
                st.caption("This means the DFT checks pass. It does not prove the block's behavior is unchanged.")
            else:
                st.error("No attempt passed. The original block is unchanged.")
