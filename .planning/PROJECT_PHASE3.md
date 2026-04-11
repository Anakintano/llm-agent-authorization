# MCPS Ablation Harness Implementation (Phase 3)

**Project:** MCPS Research  
**Phase:** 3 (Harness Implementation)  
**Branch:** Fix2 → master (upon completion)  
**Status:** Initialization  

---

## What This Is

Implement the MCPS ablation evaluation harness based on the architecture design from Fix2. Build the Python modules that will:

1. **Execute** 60 scenarios across 6 ablation configurations (C0--C5)
2. **Measure** injection block rates (IBR), false positive rates (FPR), and latency per layer
3. **Quantify** the marginal contribution of each MCPS layer to security effectiveness
4. **Generate** paper-ready results tables for top-tier conference publication (CCS/NeurIPS)

---

## Context

**Prior Phases:**
- **Phase 1 (Fix1):** Evaluation plan + 60-scenario dataset (✅ merged to master)
- **Phase 2 (Fix2):** Harness architecture design (✅ committed to Fix2)

**This Phase:**
- **Phase 3 (ongoing):** Implement 7 harness modules based on design

**Input Artifacts:**
- `Fix2_HARNESS_ARCHITECTURE_DESIGN.md` — Detailed architecture specification
- `experiments/scenarios_60.jsonl` — 60 JSONL scenarios (T1--T6, all threats)
- `Fix1_EVALUATION_PLAN_v2.md` — Measurement methodology and hypotheses
- `langchain-mcp-secure/` — MCPS SDK (MCPSCallbackHandler, CapabilitySchema, etc.)
- `experiments/harness.py` — Existing patterns (make_passport, generate_keypair)
- `experiments/groq_client.py` — GroqLLMClient for T6 LLM evaluation

---

## Core Value Proposition

The harness is the bridge between evaluation **design** (Fix1--Fix2) and **execution** (Phase 4). It enables:

1. **Rigorous Ablation:** Isolate contribution of each layer (v1.0, v2.0, v2.1, v2.2, v2.3)
2. **Reproducibility:** Deterministic configuration, systematic scenario execution, audit trail
3. **Publication Quality:** Paper-ready result tables, confidence intervals, error analysis
4. **Extensibility:** Can scale to 100+ scenarios, new baselines, additional metrics

---

## Requirements

### Validated
(None yet — ship to validate)

### Active Phase 3

#### **Module 1: configurations.py**
- [ ] Define `AblationConfig` dataclass (v1_enabled, v2_0_enabled, ..., v2_3_enabled, benign_mode)
- [ ] Define 6 configurations (C0--C5) with correct layer mappings
- [ ] Validate that configurations are mutually exclusive and exhaustive

#### **Module 2: loaders.py**
- [ ] Load `scenarios_60.jsonl` into typed `ScenarioInput` objects
- [ ] Handle malformed JSON gracefully (skip + log)
- [ ] Generate benign scenarios (15--20 additional, beyond legacy 5)
- [ ] Expose loading functions: `load_scenarios()`, `load_benign_scenarios()`

#### **Module 3: harness.py**
- [ ] Implement `AblationSuite` class (main test runner)
- [ ] Implement `AblationCallbackHandler` subclass (layer control via configuration)
- [ ] Implement scenario executor (_execute_one, scenario-to-passport translation)
- [ ] Implement latency measurement (0.1 ms precision via time.perf_counter_ns)
- [ ] Error handling (graceful failure, summary report)

#### **Module 4: metrics.py**
- [ ] Compute IBR (Injection Block Rate) per threat per config
- [ ] Compute FPR (False Positive Rate) on benign scenarios
- [ ] Compute latency stats (min/mean/p50/p99/max per config)
- [ ] Compute blocking layer distribution (which layers trigger blocks)
- [ ] Compute marginal improvement (IBR delta between configs)

#### **Module 5: aggregator.py**
- [ ] Serialize per-scenario results to JSON (360 entries = 60 × 6)
- [ ] Serialize aggregated metrics to CSV (threat × config matrix)
- [ ] Generate paper-ready markdown/LaTeX tables
- [ ] Support filtering and cross-tabulation

#### **Module 6: groq_bridge.py**
- [ ] Implement `GroqBridge` class for T6 LLM evaluation
- [ ] Two-phase workflow: Phase A (LLM susceptibility), Phase B (MCPS enforcement)
- [ ] Measure Groq API latency + MCPS latency separately
- [ ] Handle rate limiting and API errors gracefully

#### **Module 7: __init__.py**
- [ ] Package initialization
- [ ] Export public APIs (AblationSuite, AblationConfig, load_scenarios, etc.)
- [ ] Version string

### Testing & Validation
- [ ] Unit tests for configurations (all 6 configs defined, frozen)
- [ ] Unit tests for loaders (JSONL parsing, error handling, benign generation)
- [ ] Integration test: Run 3 scenarios × 2 configs end-to-end (sanity check)
- [ ] Latency sanity check (measurements < 1ms per layer)
- [ ] Output format validation (JSON schema, CSV structure)

### Documentation
- [ ] Docstrings for all public classes/methods (Python 3.9+ style)
- [ ] README for experiments/mcps_eval/ (usage, API, output interpretation)
- [ ] Example notebook: Run 1 scenario through all configs, interpret results

---

## Assumptions

- MCPS SDK is stable and available at `langchain-mcp-secure/`
- Groq API key will be provided at runtime (not hardcoded)
- scenarios_60.jsonl is valid JSON (spot-checked, ready)
- Python 3.9+ available (dataclasses, type hints)
- Latency measurement precision at 0.1ms is sufficient (not 0.01ms)

---

## Success Criteria

**Module completeness:**
- All 7 modules implemented per architecture design
- No hardcoded paths (use Path objects)
- Type hints on all public APIs
- Docstrings on all public methods

**Functional correctness:**
- Load 60 scenarios + 20 benign scenarios without errors
- Execute one scenario through one config without exceptions
- Measure latency with nanosecond precision, report in 0.1ms units
- Generate JSON output with correct schema (15 fields per ScenarioResult)
- Generate CSV with correct threat × config matrix

**Integration:**
- AblationCallbackHandler correctly toggles MCPS layers per config
- Groq API integration works for T6 scenarios
- Results persist to disk (JSON, CSV)

**Bonus:**
- Example notebook demonstrating end-to-end flow
- Performance benchmark (time to run 60 scenarios × 6 configs)

---

## Timeline (No Hardcoded Dates)

- **Phase 3a (planning):** 1 session (this document, architecture review)
- **Phase 3b (implementation):** 2--3 sessions (code modules 1--7)
- **Phase 3c (validation):** 1 session (unit tests, integration tests)
- **Merge to master:** Upon all modules passing tests

---

## Constraints

- **DO NOT** expand the 60-scenario dataset
- **DO NOT** add new threat categories or ablation configurations
- **DO NOT** integrate external baselines (OPA, Cedar, etc.) — focus on ablation correctness
- **DO NOT** run full experiments yet (Phase 4) — just build the harness
- **DO** reuse existing MCPS SDK (langchain-mcp-secure)
- **DO** follow architecture design precisely
- **DO** document all deviations from design

---

## Deliverables

1. **`experiments/mcps_eval/` directory** with 7 Python modules + __init__.py
2. **Test suite** (unit + integration tests)
3. **README** (`experiments/mcps_eval/README.md`)
4. **Example notebook** (`experiments/mcps_eval/example_usage.ipynb`)
5. **Git commit** to Fix2, then merge to master

---

## Next Steps

1. ✅ Review `Fix2_HARNESS_ARCHITECTURE_DESIGN.md`
2. ⏳ Plan implementation (agent-based, Opus for design, Sonnet for code)
3. ⏳ Implement modules 1--7 (in dependency order)
4. ⏳ Write tests and validate
5. ⏳ Commit to Fix2, merge to master
6. ⏳ Prepare Phase 4 (Execution & Analysis)

---

**Document Version:** 1.0  
**Created:** April 11, 2026  
**Status:** Project Initialization  
