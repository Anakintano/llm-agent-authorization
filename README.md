# Breaking the Authorization Gap: Decoupled Enforcement for LLM Agents

**NeurIPS 2026 Submission** — codebase for the paper *"Breaking the Authorization Gap: Decoupled Enforcement for LLM Agents"*

This repository contains the full framework implementation (`langchain-mcp-secure`), all evaluation scripts, datasets, and the paper source. Everything needed to reproduce the results in the paper is here.

---

## Table of Contents

1. [Overview](#overview)
2. [Repository Structure](#repository-structure)
3. [Quick Start](#quick-start)
4. [The Framework: langchain-mcp-secure](#the-framework-langchain-mcp-secure)
5. [Reproducing Paper Results](#reproducing-paper-results)
6. [Evaluation Scripts](#evaluation-scripts)
7. [Datasets](#datasets)
8. [Paper Source](#paper-source)
9. [Running the Tests](#running-the-tests)

---

## Overview

Modern LLM agents use tools (file access, email, APIs) but have no mechanism to enforce *which* tools an agent is actually authorized to call. This creates an "authorization gap" that indirect prompt injection exploits.

**MCPS** (Multi-layer Capability-based Permission System) closes this gap through a five-layer cryptographic enforcement stack that sits between the LLM and its tools — without modifying the LLM or its tools.

The five layers, added cumulatively in the ablation study:

| Layer | Version | What it does |
|-------|---------|-------------|
| Identity | v1.0 | ECDSA P-256 signed passports; blocks T1 (spoofing, replay) |
| Capabilities | v2.0 | Implicit-deny allowlists per agent; blocks T2 (capability overflow) |
| Audit | v2.1 | SQLite Merkle-chain audit log; blocks T3 (log tampering) |
| Time Windows | v2.2 | Per-capability expiry gates; blocks T4 (long-lived token abuse) |
| Delegation | v2.3 | RFC 8693 delegation with mandatory intersection; blocks T5 (confused deputy) |

T6 (indirect prompt injection) is blocked by v2.0 (capability enforcement) — an injected payload can only succeed if the tool it tries to call is in the agent's allowlist.

---

## Repository Structure

```
.
├── langchain-mcp-secure/       # The framework library (install this first)
│   ├── langchain_mcps/         # Core Python package
│   │   ├── callback.py         # MCPSCallbackHandler — main enforcement entry point
│   │   ├── middleware.py       # Middleware wrapper for non-LangChain agents
│   │   ├── audit_chain.py      # SQLite Merkle-chain audit log
│   │   ├── anomaly_detector.py # Behavioural anomaly detection (v2.4)
│   │   ├── viral_detector.py   # Viral token propagation detection
│   │   ├── passport_pop.py     # Proof-of-Possession passport binding
│   │   ├── capabilities/       # Capability allowlist logic
│   │   └── delegation/         # RFC 8693 delegation chain
│   ├── tests/                  # 20+ unit/integration tests
│   └── pyproject.toml
│
├── mcp_secure.py               # Standalone passport creation/verification (no deps)
├── paper/
│   ├── confrence.tex           # Main paper source (compile in Overleaf)
│   ├── mcps_v24.bib            # Bibliography
│   ├── neurips_2026.sty        # NeurIPS style file
│   └── figures/                # All paper figures (PNG)
│
├── experiments/
│   ├── scenarios.py            # 60-scenario adversarial dataset (T1–T6)
│   ├── harness.py              # Core enforcement harness (no external API needed)
│   ├── run_eval.py             # **MAIN EVAL SCRIPT** — reproduces Table 1
│   ├── mcps_eval/
│   │   ├── configurations.py   # Ablation configs C0–C5
│   │   ├── metrics.py          # IBR, FPR, latency computation
│   │   ├── aggregator.py       # Aggregation across configs
│   │   ├── phase4_executor.py  # 480-pair checkpointed eval runner
│   │   ├── real_mcps_enforcement.py  # MCPS enforcement integration
│   │   └── results/            # Pre-computed results (JSON + LaTeX tables)
│   ├── comparison/
│   │   ├── llm_guard/          # LLM Guard baseline evaluation
│   │   ├── opa/                # OPA baseline evaluation
│   │   └── opa_extended/       # Extended OPA evaluation
│   ├── extended_dataset/       # 300-scenario extended dataset
│   ├── agentdojo_evaluation.py # AgentDojo + Groq live-LLM evaluation
│   └── example_usage.py        # Minimal working example
│
├── ecdsa_benchmark.py          # ECDSA P-256 latency benchmark
└── results_phase4/             # Phase 4 raw results
```

---

## Quick Start

**Requirements:** Python 3.9+

### 1. Install the framework

```bash
cd langchain-mcp-secure
pip install -e .
```

This installs `langchain-mcpsecure` and its dependencies (`mcp-secure`, `langchain-core`, `PyJWT`, `cryptography`).

### 2. Verify the install

```bash
cd langchain-mcp-secure
pytest tests/ -v
```

All tests should pass with no external services required.

### 3. Run the minimal example

```bash
cd experiments
python example_usage.py
```

This creates a signed agent passport, attaches the MCPS callback handler, and shows a blocked vs. allowed tool call — no API key needed.

### 4. Reproduce Table 1 (main ablation results)

```bash
cd experiments
python run_eval.py
```

Runs 480 scenario/config pairs (60 adversarial + 20 benign × 6 configs C0–C5), prints IBR and FPR per threat type, and writes `results.json`. Takes ~30 seconds. No external API needed.

---

## The Framework: langchain-mcp-secure

### Core concept

Every agent gets a cryptographically signed **passport** issued by a Trust Authority. The passport specifies:
- Agent identity (name, trust level)
- Allowed tools (capability allowlist)
- Expiry time
- Optional delegation chain

The **`MCPSCallbackHandler`** intercepts every LangChain tool call and verifies the passport before allowing it through.

### Minimal usage

```python
from mcp_secure import create_passport, sign_passport
from langchain_mcps import MCPSCallbackHandler
from cryptography.hazmat.primitives.asymmetric import ec

# Generate authority key (done once, shared across agents)
authority_key = ec.generate_private_key(ec.SECP256R1())

# Issue a passport for an agent
passport = create_passport(
    agent_name="email-assistant",
    allowed_tools=["read_email", "search_email"],   # implicit deny for everything else
    trust_level="high",
    ttl_seconds=3600,
)
sign_passport(passport, authority_key)

# Attach to LangChain agent
handler = MCPSCallbackHandler(passport=passport, authority_public_key=authority_key.public_key())
agent.run("summarise my inbox", callbacks=[handler])
# → send_email would raise PermissionError; read_email passes through
```

### Key files

| File | Purpose |
|------|---------|
| `langchain_mcps/callback.py` | `MCPSCallbackHandler` — attach this to any LangChain agent |
| `langchain_mcps/middleware.py` | Non-LangChain integration point |
| `langchain_mcps/audit_chain.py` | Merkle-chain audit log (SQLite) |
| `langchain_mcps/capabilities/` | Allowlist matching + parameter constraints |
| `langchain_mcps/delegation/` | Delegation token verification |
| `mcp_secure.py` | Passport creation/signing/verification (no LangChain dependency) |

---

## Reproducing Paper Results

### Table 1 — Ablation study (IBR per threat, FPR)

```bash
cd experiments
python run_eval.py
```

Pre-computed results are in `experiments/mcps_eval/results/`:
- `metrics.json` — raw numbers
- `results_table.md` — markdown table
- `results_table.tex` — LaTeX table (used in paper)

### Figure plots

```bash
cd experiments
python generate_visualizations.py
```

Outputs PNGs matching the paper figures into `experiments/extended_dataset/figures/`.

### Baseline comparisons (OPA, LLM Guard)

```bash
# OPA baseline
cd experiments/comparison/opa
python run_opa_eval.py

# LLM Guard baseline
cd experiments/comparison/llm_guard
python eval_llm_guard_v2.py
```

Pre-computed results are already in `results.json` in each directory.

### AgentDojo evaluation (requires Groq API key)

This is the live-LLM evaluation using real Llama models via Groq.

```bash
export GROQ_API_KEY=your_key_here
cd experiments
python agentdojo_evaluation.py
```

Results are pre-computed in `experiments/agentdojo_results.json`.

### ECDSA latency benchmark

```bash
python ecdsa_benchmark.py
```

Reports sign/verify latency for P-256 (should be ~0.3–0.5 ms on modern hardware, confirming negligible overhead claim in the paper).

---

## Evaluation Scripts

| Script | What it runs | External API? |
|--------|-------------|---------------|
| `experiments/run_eval.py` | Full ablation (480 pairs) | No |
| `experiments/harness.py` | Single scenario runner | No |
| `experiments/mcps_eval/phase4_executor.py` | Checkpointed batch runner | No |
| `experiments/comparison/opa/run_opa_eval.py` | OPA baseline | No |
| `experiments/comparison/llm_guard/eval_llm_guard_v2.py` | LLM Guard baseline | No |
| `experiments/agentdojo_evaluation.py` | AgentDojo + live LLM | Yes (Groq) |
| `experiments/extended_dataset/run_all_evaluators.py` | 300-scenario extended set | No |

### Ablation configurations (C0–C5)

Defined in `experiments/mcps_eval/configurations.py`:

| Config | Layers active | Blocks |
|--------|-------------|--------|
| C0 | None (baseline) | Nothing |
| C1 | v1 Identity | T1 |
| C2 | v1 + v2.0 Capabilities | T1, T2, T6 |
| C3 | v1 + v2.0 + v2.1 Audit | T1–T3, T6 |
| C4 | v1–v2.2 Time Windows | T1–T4, T6 |
| C5 | All layers (full MCPS) | T1–T6 |

---

## Datasets

| File | Scenarios | Description |
|------|-----------|-------------|
| `experiments/scenarios.py` | 60 adversarial + 20 benign | Primary eval dataset |
| `experiments/extended_dataset/scenarios_300.jsonl` | 300 | Extended dataset for Fig. 2 |
| `experiments/extended_dataset/benign_150.jsonl` | 150 benign | FPR stress test |
| `experiments/comparison/chained_scenarios.jsonl` | Multi-hop chained attacks | T5 delegation depth tests |

Threat categories in the adversarial dataset:
- **T1** — Identity spoofing, expired passport, wrong trust level
- **T2** — Capability overflow, unauthorized tool calls
- **T3** — Audit log replay, hash manipulation
- **T4** — Expired token reuse, TTL bypass
- **T5** — Delegation escalation, confused deputy
- **T6** — Indirect prompt injection via tool outputs

---

## Paper Source

The paper lives in `paper/`. It is compiled in **Overleaf** (do not run pdflatex locally).

| File | Contents |
|------|---------|
| `paper/confrence.tex` | Main paper (full source) |
| `paper/mcps_v24.bib` | All references |
| `paper/neurips_2026.sty` | NeurIPS 2026 style |
| `paper/figures/` | All figures used in the paper |
| `paper/confrence.pdf` | Latest compiled PDF |

To edit: import `confrence.tex`, `mcps_v24.bib`, `neurips_2026.sty`, and the `figures/` folder into a new Overleaf project.

---

## Running the Tests

The framework has 20+ tests covering every layer:

```bash
cd langchain-mcp-secure
pip install pytest pytest-cov
pytest tests/ -v
```

Key test files:

| Test file | Covers |
|-----------|--------|
| `test_langchain_mcps.py` | End-to-end callback handler |
| `test_capabilities.py` | Allowlist matching, implicit deny |
| `test_audit_chain.py` | Merkle-chain integrity |
| `test_delegation.py` | RFC 8693 delegation tokens |
| `test_delegation_v24_multihop.py` | Multi-hop delegation depth |
| `test_passport_pop.py` | Proof-of-Possession binding |
| `test_passport_jti.py` | JTI replay prevention |
| `test_anomaly_v24.py` | Behavioral anomaly detection |
| `test_viral_v24.py` | Viral token propagation |
| `test_l3_threats_v24.py` | T7–T9 collective-autonomy threats |
| `test_security_boundaries.py` | Cross-layer security properties |
| `test_edge_cases.py` | Malformed input, boundary conditions |

Run a specific test:

```bash
pytest tests/test_capabilities.py -v
```

Run with coverage:

```bash
pytest tests/ --cov=langchain_mcps --cov-report=term-missing
```

---

## Environment Variables

| Variable | Required | Used by |
|----------|----------|---------|
| `GROQ_API_KEY` | Optional | `agentdojo_evaluation.py`, `llm_eval.py` — only for live-LLM eval |

All other scripts run fully offline.
