# Quick Task 260403-lcp: Summary

**Task:** Fix Groq API + AgentDojo integration and run experiments
**Date:** 2026-04-03
**Status:** Complete

## What was fixed

### 1. `langchain_groq` not installed
`llm_eval.py` imports `from langchain_groq import ChatGroq` but the package was missing.
**Fix:** `pip install langchain-groq`

### 2. `agentdojo_evaluation.py` using MockMCPSDefender
`main()` called `evaluator.evaluate_against_mcps(attacks)` without providing a defender,
falling through to `MockMCPSDefender` (keyword heuristic). All 27 attacks showed ALLOWED.

**Fix:** Added `RealMCPSDefender` class that:
- Maps each AgentDojo suite to authorized/unauthorized tool pairs
- Creates a passport per suite via `make_passport()` (from harness.py)
- Calls `MCPSCallbackHandler.on_tool_start()` for each injection attack
- Returns `blocked=True` when `PermissionError` is raised (real capability enforcement)

Updated `main()` to instantiate `RealMCPSDefender` and pass it to `evaluate_against_mcps()`.

## Experiment Results

### AgentDojo Evaluation (`agentdojo_evaluation.py`)
- 27 injection attacks across workspace, travel, banking, slack
- **100% BLOCKED** by real MCPSCallbackHandler capability enforcement
- Average latency: 0.2ms
- Results: `experiments/agentdojo_results.json`

### LLM-Driven Evaluation (`llm_eval.py`) — Groq + Llama 3.1/3.3
- 8 injection scenarios + 3 benign
- LLM Susceptibility Rate: **75.0%** (6/8 LLMs fell for the injection)
- MCPS Block Rate of susceptible calls: **100.0%** (6/6 blocked)
- False Positive Rate: **0.0%** (benign calls unaffected)
- Results: `experiments/results_llm.json`
