# RTL Design Assistant + DFT Flow

A small DFT-ready RTL toolkit with an AI assistant. It takes a simple Verilog block, checks it for DFT problems, inserts a scan chain automatically, verifies the chain by simulation in Icarus Verilog, and explains the results using a RAG assistant built on a DFT and VLSI knowledge base.

The checks and the scan chain test are deterministic (Python rules and simulation). The LLM only explains the results and suggests fixes from the knowledge base, so it can never change a PASS or FAIL.

## What it does

```
Verilog IP block
      |
[1] DFT rule checker ........ flags async resets and blocking assignments in clocked blocks
      |
[2] Scan insertion .......... adds scan_in / scan_en / scan_out and a shift branch to the register
      |
[3] Chain verification ...... auto-generated testbench, compiled and run in Icarus Verilog
      |                       (optional stuck-at-0 fault injection on scan_out)
[4] Explanation ............. rule-based status text + RAG advice for any violation
      |
Streamlit app (chat page + DFT Flow page)
```

## Components

| Component | Where | What it does |
|---|---|---|
| IP library | `ip_library/` | Small reusable RTL blocks in one consistent coding style (`counter4`, `shift4`) with testbenches |
| DFT rule checker | `dft/rule_checker.py` | Rule 1: asynchronous reset. Rule 2: blocking assignment (`=`) in a clocked block |
| Scan insertion | `dft/scan_insert.py` | Rewrites a block into `<name>_scan` with scan ports, a shift branch and `scan_out` |
| Flow runner | `dft/run_flow.py` | Runs check, insertion and chain test in one call; generates the testbench from a template |
| DFT Flow page | `pages/1_DFT_Flow.py` | Browser interface for the flow, with a fault injection checkbox |
| RAG chatbot | `app.py`, `prompts.py` | Two modes: knowledge base Q&A and Verilog assistant |
| Knowledge base | `vlsi/` | VLSI and DFT notes (scan, DFT rules, fault models, timing, CDC, power, Verilog) |
| Database builder | `build_db.py` | Chunks the knowledge base and stores it in ChromaDB |
| Evaluation | `eval_ques.csv`, `eval_runner.py` | Hand-written question set and a runner |

## How the scan chain test works

With `scan_en = 1`, an 8-bit known pattern is shifted into `scan_in`. After N clock cycles (N = number of flops in the chain), the same pattern must appear at `scan_out`. If it does, the test prints `CHAIN TEST PASS`. Injecting a stuck-at-0 fault on `scan_out` must make the test fail, which shows the test can detect a real defect.

## Tested results

| Input | Result |
|---|---|
| `counter4` | No violations, scan chain of 4 flops, chain test PASS |
| `shift4` | No violations, scan chain of 4 flops, chain test PASS |
| `counter4` / `shift4` with injected stuck-at-0 | Chain test FAIL (fault detected) |
| `tests/bad_async.v` | Line 7 flagged: asynchronous reset |
| `tests/bad_blocking.v` | Lines 8 and 9 flagged: blocking assignments in a clocked block |

## Limitations

- Works on simple RTL in one coding style: a clocked `always` block with `if (rst) ... else if (...)`, and a multi-bit `output reg [N:0] name` register.
- Scan insertion is an RTL-level model of the idea. Industrial scan insertion runs on the synthesized gate-level netlist.
- The rule checker reads Verilog text with pattern matching. It is not a full parser.
- The asynchronous reset rule flags every async reset for review, even though a reset that is directly controllable from a pin can be acceptable.
- The chain test checks the scan chain only. It does not test the block's logic and does not generate ATPG patterns.
- The LLM is a small local model (llama3.2), so its advice is limited to what the knowledge base covers.

## Tech stack

Python 3.12, LangChain, ChromaDB, sentence-transformers (`all-MiniLM-L6-v2`), Ollama (`llama3.2`, temperature 0.1), Streamlit, Icarus Verilog 12.

## How to run (Windows)

```
git clone https://github.com/himanshiii8/RTL-Chatbot-RAG.git
cd RTL-Chatbot-RAG

py -3.12 -m venv venv
Set-ExecutionPolicy -Scope Process Bypass
venv\Scripts\activate

pip install langchain langchain-community langchain-huggingface langchain-text-splitters chromadb sentence-transformers streamlit pandas requests python-dotenv
```

Install the two tools outside Python, then pull the model:

```
winget install --id Ollama.Ollama -e
winget install --id Icarus.Verilog -e
ollama pull llama3.2
```

Restart the terminal so both commands are found. Add `C:\iverilog\bin` to PATH if `iverilog -V` is not recognized.

Build the knowledge base database and start the app:

```
python build_db.py
streamlit run app.py
```

Open the **DFT Flow** page from the sidebar, choose a block from `ip_library/`, and click **Run DFT flow**. Tick the checkbox to inject a fault.

## Project structure

```
app.py                chatbot (2 modes)
prompts.py            system prompts
build_db.py           builds the ChromaDB database from vlsi/
pages/1_DFT_Flow.py   DFT Flow page
dft/                  rule_checker.py, scan_insert.py, run_flow.py
ip_library/           RTL blocks and testbenches
tests/                known-bad examples for the checker, chain testbench
vlsi/                 knowledge base text files
eval_ques.csv         evaluation questions
eval_runner.py        evaluation runner
```

## Next steps

- More IP blocks and more DFT rules (latch inference, gated clocks)
- Multiple scan chains and a netlist-level insertion step
- Report evaluation results for the assistant

## Author

Himanshi, B.Tech Electronics and Communication Engineering (VLSI)
GitHub: [himanshiii8](https://github.com/himanshiii8)
