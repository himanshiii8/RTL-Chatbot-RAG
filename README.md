RTL Design Assistant + DFT Flow

A small DFT-ready RTL toolkit with an AI assistant. It takes a simple Verilog block, checks it for DFT problems, inserts a scan chain automatically, verifies the chain by simulation in Icarus Verilog, and explains the results using a RAG assistant built on a DFT and VLSI knowledge base.
The checks and the scan chain test are deterministic (Python rules and simulation). The LLM only explains the results and suggests fixes from the knowledge base, so it can never change a PASS or FAIL.

## What it does

VLSI engineers and ECE students constantly look up RTL concepts,
timing definitions, protocol details, and Verilog syntax across 
multiple textbooks and websites. This chatbot centralizes that 
knowledge into one assistant that retrieves accurate, 
domain-specific answers instantly.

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

## Architecture
<img width="1066" height="590" alt="image" src="https://github.com/user-attachments/assets/47feb97c-f034-423c-a165-43d29cc266c2" />


## Tech stack
| Component | Tool |
|-----------|------|
| RAG framework | LangChain |
| Vector database | ChromaDB |
| Embedding model | sentence-transformers (all-MiniLM-L6-v2) |
| LLM | LLaMA 3.2 via Ollama (local, free) |
| UI | Streamlit |
| Language | Python 3.11 |

## Results
Tested on a hand-written benchmark of 50 VLSI questions 
across 3 categories: timing, flip-flops, combinational logic.
| Model | Accuracy |
|-------|----------|
| Baseline LLM (no RAG) | 44% |
| RTL Chatbot (with RAG) | 78% |
| **Improvement** | **+34%** |

