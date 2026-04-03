---
quick_id: 260403-lcp
description: fix groq api agentdojo integration and run experiments
date: 2026-04-03
status: completed
must_haves:
  truths:
    - langchain_groq installed so llm_eval.py can import ChatGroq
    - agentdojo_evaluation.py uses real MCPSCallbackHandler (not MockMCPSDefender)
    - Both experiments run to completion with real data
  artifacts:
    - experiments/agentdojo_results.json
    - experiments/results_llm.json
---

# Quick Task 260403-lcp: Fix Groq + AgentDojo Integration

## Tasks

### Task 1: Install langchain-groq
- **files**: requirements / pip
- **action**: pip install langchain-groq
- **verify**: `from langchain_groq import ChatGroq` succeeds
- **done**: ✅

### Task 2: Add RealMCPSDefender to agentdojo_evaluation.py
- **files**: experiments/agentdojo_evaluation.py
- **action**: Replace MockMCPSDefender usage in main() with RealMCPSDefender that wraps MCPSCallbackHandler. Add suite→tool mappings so each AgentDojo injection attack tries to call the unauthorized tool and MCPS blocks it.
- **verify**: All 27 attacks show BLOCKED
- **done**: ✅

### Task 3: Run both experiments
- **files**: experiments/agentdojo_results.json, experiments/results_llm.json
- **action**: Run agentdojo_evaluation.py and llm_eval.py
- **verify**: Results files written with real numbers
- **done**: ✅
