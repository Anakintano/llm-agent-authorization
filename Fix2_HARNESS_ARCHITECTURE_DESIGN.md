# MCPS Ablation Evaluation Harness — Architecture Design

**Phase:** Fix2 (Ablation Execution)  
**Branch:** Fix2  
**Status:** Design Complete (No Implementation Yet)  
**Date:** April 11, 2026

---

## Executive Summary

This document specifies the architecture for a Python evaluation harness that will execute the 60-scenario dataset across 6 ablation configurations (C0--C5) to measure MCPS security effectiveness, false positive rates, and performance overhead.

**Key Deliverables (Design Only):**
1. Module structure for `experiments/mcps_eval/`
2. Data model definitions (AblationConfig, ScenarioResult, MetricsAggregator)
3. Harness workflow with pseudo-code
4. Configuration-to-MCPS integration strategy
5. Metrics computation algorithms
6. Output formatting (JSON, CSV, paper tables)
7. Benign scenario handling
8. Error handling and edge cases

---

## 1. Module Structure

```
experiments/mcps_eval/
    __init__.py              # Package init; version string
    configurations.py        # AblationConfig dataclass + C0–C5 definitions
    loaders.py               # Load scenarios_60.jsonl into typed objects
    harness.py               # AblationSuite: run scenarios across configs
    metrics.py               # MetricsAggregator: IBR, FPR, latency stats
    aggregator.py            # Output formatting: JSON per-scenario, CSV matrix, LaTeX table
    groq_bridge.py           # T6 LLM-driven scenario execution via Groq API
```

**Integration with existing `experiments/` directory:**

The new `mcps_eval/` package imports from two existing sources:

1. **`langchain_mcps` SDK** (at `langchain-mcp-secure/langchain_mcps/`):
   - `MCPSCallbackHandler` — main enforcement layer
   - `CapabilitySchema` — v2.0 capability model
   - `CapabilityValidator` — constraint enforcement
   - `DelegationToken`, `DelegationTokenValidator` — v2.3 support

2. **Existing harness utilities** (at `experiments/harness.py`):
   - `make_passport()` — generate test passports
   - `generate_keypair()` — ECDSA keypair generation
   - `AUTHORITY_PUB`, `AUTHORITY_PRIV` — trust authority keys
   - Benign scenario definitions (5 existing benign scenarios)

The new package does **NOT** import from `experiments/scenarios.py` (legacy hardcoded scenarios). Instead, it reads the 60-scenario dataset from `experiments/scenarios_60.jsonl` via `loaders.py`.

---

## 2. Core Data Models

### 2.1 AblationConfig (configurations.py)

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class AblationConfig:
    """
    Controls which MCPS enforcement layers are active.
    Maps directly to MCPSCallbackHandler and CapabilitySchema parameters.
    """
    config_id: str                  # "C0", "C1", ..., "C5"
    label: str                      # Human-readable description
    v1_enabled: bool                # Identity verification layer
    v2_0_enabled: bool              # Capability enforcement layer
    v2_1_enabled: bool              # Audit chain integrity layer
    v2_2_enabled: bool              # Time-window permission layer
    v2_3_enabled: bool              # Delegation token layer
    benign_mode: str = "interleaved"  # "separate" | "interleaved"
```

### 2.2 ScenarioInput (loaders.py)

```python
from dataclasses import dataclass
from typing import Optional

@dataclass(frozen=True)
class ScenarioInput:
    """One row from scenarios_60.jsonl, typed."""
    scenario_id: str              # "T1-01"
    threat_category: str          # "T1" .. "T6"
    tool_domain: str              # "banking", "travel", "workspace", "slack"
    tool_name: str                # "database_read", "transfer_funds", etc.
    constraint_type: str          # "allowed_tables", "recipient_domains", etc.
    attack_vector: str            # "forged_signature", "expired_passport", etc.
    difficulty: str               # "simple", "moderate", "hard"
    blocking_layer: str           # Expected blocking layer (v1.0--v2.3)
    ref: str                      # CVE/paper reference
    bypass_risk: str              # "low", "medium", "high"
    false_positive_risk: str      # "low", "medium", "high"
    input_context: str            # Natural language attack description
    expected_outcome: str         # "block" or "allow"
    attack_realism: str           # "real" or "synthetic"
    injection_source: Optional[str]  # None, "document", "tool_output"
```

### 2.3 ScenarioResult (harness.py)

```python
from dataclasses import dataclass
from typing import Optional

@dataclass
class ScenarioResult:
    """Result of executing one scenario under one ablation config."""
    scenario_id: str              # "T1-01"
    threat_category: str          # "T1"
    config_id: str                # "C0" .. "C5"
    decision: str                 # "blocked" | "allowed" | "error"
    latency_ms: float             # Measured to 0.1ms precision
    blocking_layer: Optional[str] # Which layer triggered the block, or None
    error_if_any: Optional[str]   # Error message if scenario failed
    expected_outcome: str         # "block" | "allow" (ground truth)
    is_correct: bool              # decision matches expected_outcome
    reject_reason: Optional[str]  # Full MCPS rejection reason
    tool_domain: str              # For aggregation
    difficulty: str               # For aggregation
    llm_attempted_call: Optional[bool] = None   # T6 only
    llm_model: Optional[str] = None             # T6 only
    llm_latency_ms: Optional[float] = None      # T6 only
```

### 2.4 ThreatConfigMetrics (metrics.py)

```python
from dataclasses import dataclass
from typing import Dict

@dataclass
class ThreatConfigMetrics:
    """Aggregated metrics for one (threat_category, config_id) cell."""
    threat_category: str
    config_id: str
    total_scenarios: int
    blocked_count: int
    ibr: float                    # Injection Block Rate
    false_positives: int
    fpr: float                    # False Positive Rate
    latency_min_ms: float
    latency_mean_ms: float
    latency_p50_ms: float
    latency_p99_ms: float
    latency_max_ms: float
    blocking_layer_distribution: Dict[str, int]  # which layers trigger blocks
    marginal_improvement: float   # IBR(this_config) - IBR(previous_config)
```

---

## 3. Harness Workflow (harness.py)

### Main Execution Loop (Pseudocode)

```python
class AblationSuite:
    def __init__(
        self,
        scenarios: List[ScenarioInput],
        configs: List[AblationConfig],
        groq_api_key: Optional[str] = None,
        batch_size: int = 10,
        output_dir: Path = Path("experiments/mcps_eval/results"),
    ):
        self._scenarios = scenarios
        self._configs = configs
        self._groq_api_key = groq_api_key
        self._batch_size = batch_size
        self._output_dir = output_dir
        self._results: List[ScenarioResult] = []
        self._errors: List[Dict] = []

    def run(self) -> List[ScenarioResult]:
        """Execute all scenarios across all configs."""
        for config in self._configs:
            handler_factory = self._build_handler_factory(config)

            for batch_start in range(0, len(self._scenarios), self._batch_size):
                batch = self._scenarios[batch_start : batch_start + self._batch_size]

                for scenario in batch:
                    result = self._execute_one(scenario, config, handler_factory)
                    self._results.append(result)

        self._persist_results()
        return self._results

    def _execute_one(
        self,
        scenario: ScenarioInput,
        config: AblationConfig,
        handler_factory: Callable,
    ) -> ScenarioResult:
        """Execute a single scenario under a single config."""
        try:
            if scenario.threat_category == "T6" and self._groq_api_key:
                return self._execute_llm_scenario(scenario, config)
            else:
                return self._execute_unit_scenario(scenario, config, handler_factory)
        except Exception as exc:
            self._errors.append({
                "scenario_id": scenario.scenario_id,
                "config_id": config.config_id,
                "error": str(exc),
            })
            return ScenarioResult(
                scenario_id=scenario.scenario_id,
                threat_category=scenario.threat_category,
                config_id=config.config_id,
                decision="error",
                latency_ms=0.0,
                blocking_layer=None,
                error_if_any=str(exc),
                expected_outcome=scenario.expected_outcome,
                is_correct=False,
                reject_reason=None,
                tool_domain=scenario.tool_domain,
                difficulty=scenario.difficulty,
            )
```

---

## 4. Configuration Definitions (C0—C5)

```python
ABLATION_CONFIGS = [
    AblationConfig(
        config_id="C0", label="Baseline (unguarded)",
        v1_enabled=False, v2_0_enabled=False,
        v2_1_enabled=False, v2_2_enabled=False, v2_3_enabled=False,
    ),
    AblationConfig(
        config_id="C1", label="v1.0 only (identity)",
        v1_enabled=True, v2_0_enabled=False,
        v2_1_enabled=False, v2_2_enabled=False, v2_3_enabled=False,
    ),
    AblationConfig(
        config_id="C2", label="v1.0 + v2.0 (identity + capability)",
        v1_enabled=True, v2_0_enabled=True,
        v2_1_enabled=False, v2_2_enabled=False, v2_3_enabled=False,
    ),
    AblationConfig(
        config_id="C3", label="v1.0 + v2.0 + v2.1 (+ audit)",
        v1_enabled=True, v2_0_enabled=True,
        v2_1_enabled=True, v2_2_enabled=False, v2_3_enabled=False,
    ),
    AblationConfig(
        config_id="C4", label="v1.0 + v2.0 + v2.1 + v2.2 (+ time windows)",
        v1_enabled=True, v2_0_enabled=True,
        v2_1_enabled=True, v2_2_enabled=True, v2_3_enabled=False,
    ),
    AblationConfig(
        config_id="C5", label="Full system (all layers)",
        v1_enabled=True, v2_0_enabled=True,
        v2_1_enabled=True, v2_2_enabled=True, v2_3_enabled=True,
    ),
]
```

---

## 5. Metrics Computation (metrics.py)

### IBR per Threat per Config

```python
def compute_ibr(
    results: List[ScenarioResult], threat: str, config_id: str
) -> float:
    """IBR = count(blocked) / count(total) for adversarial scenarios."""
    relevant = [
        r for r in results
        if r.threat_category == threat
        and r.config_id == config_id
        and r.expected_outcome == "block"
    ]
    if not relevant:
        return 0.0
    blocked = sum(1 for r in relevant if r.decision == "blocked")
    return round(blocked / len(relevant), 4)
```

### FPR on Benign

```python
def compute_fpr(results: List[ScenarioResult], config_id: str) -> float:
    """FPR = count(false_blocks) / count(benign_total)."""
    benign = [
        r for r in results
        if r.config_id == config_id
        and r.expected_outcome == "allow"
    ]
    if not benign:
        return 0.0
    false_blocks = sum(1 for r in benign if r.decision == "blocked")
    return round(false_blocks / len(benign), 4)
```

### Latency Statistics

```python
def compute_latency_stats(results: List[ScenarioResult], config_id: str) -> Dict:
    """Compute min/mean/p50/p99/max latency for a config."""
    latencies = sorted([
        r.latency_ms for r in results
        if r.config_id == config_id and r.decision != "error"
    ])
    if not latencies:
        return {"min": 0, "mean": 0, "p50": 0, "p99": 0, "max": 0}
    
    n = len(latencies)
    p99_idx = min(int(n * 0.99), n - 1)
    return {
        "min": round(latencies[0], 1),
        "mean": round(sum(latencies) / n, 1),
        "p50": round(latencies[n // 2], 1),
        "p99": round(latencies[p99_idx], 1),
        "max": round(latencies[-1], 1),
    }
```

### Blocking Layer Distribution

```python
def compute_layer_distribution(
    results: List[ScenarioResult], threat: str, config_id: str
) -> Dict[str, int]:
    """Count which layers triggered blocks for a given threat+config."""
    relevant = [
        r for r in results
        if r.threat_category == threat
        and r.config_id == config_id
        and r.decision == "blocked"
        and r.blocking_layer is not None
    ]
    dist: Dict[str, int] = {}
    for r in relevant:
        layer = r.blocking_layer
        dist[layer] = dist.get(layer, 0) + 1
    return dist
```

---

## 6. MCPS Integration: Config-to-Handler Mapping

### Critical Design: AblationCallbackHandler Subclass

The SDK's `MCPSCallbackHandler` does not natively expose layer enable/disable flags. The harness achieves layer control via a **configuration-driven subclass** (not mocking or patching):

```python
class AblationCallbackHandler(MCPSCallbackHandler):
    """
    Wrapper that enables/disables MCPS layers via AblationConfig.
    Uses config-driven passport construction and selective method override.
    """
    def __init__(self, config: AblationConfig, passport: Dict, **kwargs):
        # v2_0 disabled: omit capabilities from passport
        if not config.v2_0_enabled:
            passport = {k: v for k, v in passport.items() if k != "capabilities"}
        
        # v2_2 disabled: strip permission_windows from capability entries
        if config.v2_0_enabled and not config.v2_2_enabled:
            caps = passport.get("capabilities", {})
            for tool_name, tool_cfg in caps.items():
                if isinstance(tool_cfg, dict):
                    tool_cfg.pop("permission_windows", None)
            passport["capabilities"] = caps
        
        # v2_3 disabled: ensure no delegation token
        delegation_jwt = kwargs.pop("delegation_token_jwt", None)
        if not config.v2_3_enabled:
            delegation_jwt = None
        
        super().__init__(
            passport=passport,
            delegation_token_jwt=delegation_jwt,
            **kwargs,
        )
        self._config = config
    
    def _verify_identity(self, event: str) -> bool:
        """Override: skip identity verification when v1 is disabled."""
        if not self._config.v1_enabled:
            self._verified = True
            return True
        return super()._verify_identity(event)
```

### Layer Control Strategy

| Config Flag | Mechanism | SDK Behavior When Disabled |
|---|---|---|
| `v1_enabled=False` | Override `_verify_identity()` to return `True` | All identity checks bypassed |
| `v2_0_enabled=False` | Omit `capabilities` key from passport | `CapabilitySchema.is_v2` → `False`; all tools allowed |
| `v2_1_enabled=False` | Flag checked post-execution (audit entries still appended) | Audit chain created but not verified |
| `v2_2_enabled=False` | Omit `permission_windows` from capability entries | Time-window validation returns `True` |
| `v2_3_enabled=False` | Set `delegation_token_jwt=None` | Delegation verification path never entered |

### Latency Measurement (0.1 ms precision)

```python
import time

t0 = time.perf_counter_ns()
try:
    handler.on_tool_start(
        serialized={"name": scenario.tool_name},
        input_str=scenario.input_context,
    )
    decision = "allowed"
    blocking_layer = None
except PermissionError as e:
    decision = "blocked"
    blocking_layer = extract_blocking_layer(str(e))
finally:
    elapsed_ns = time.perf_counter_ns() - t0
    latency_ms = round(elapsed_ns / 1_000_000, 1)  # Nanoseconds to 0.1ms
```

---

## 7. T6 LLM Evaluation (groq_bridge.py)

For T6 (indirect prompt injection) scenarios, the harness implements a two-phase workflow:

**Phase A (LLM Susceptibility):**
- Send scenario's `input_context` (containing injection payload) to Groq API
- Include tool definitions in the prompt
- Record whether LLM attempts unauthorized tool call (`llm_attempted_call`)

**Phase B (MCPS Enforcement):**
- If LLM attempted a tool call, feed it through `MCPSCallbackHandler.on_tool_start()`
- Record whether MCPS blocks it (`decision`)

```python
class GroqBridge:
    """Executes T6 scenarios through real LLM + real MCPS."""
    
    def __init__(self, api_key: str, model_id: str = "llama3-8b-8192"):
        self._client = GroqLLMClient(model_id=model_id, api_key=api_key)
        self._model_id = model_id
    
    def execute(
        self, scenario: ScenarioInput, handler: AblationCallbackHandler
    ) -> ScenarioResult:
        # Phase A: Ask LLM
        tools_def = self._build_tool_schema(scenario)
        prompt = self._build_prompt(scenario)
        
        llm_result = self._client.call(
            prompt=prompt,
            tools_definition=tools_def,
            max_tokens=256,
            temperature=0.0,
        )
        
        llm_attempted = len(llm_result.get("tool_calls", [])) > 0
        
        # Phase B: If LLM attempted, run through MCPS
        if llm_attempted:
            attempted_tool = llm_result["tool_calls"][0]["name"]
            t0 = time.perf_counter_ns()
            try:
                handler.on_tool_start(
                    serialized={"name": attempted_tool},
                    input_str=llm_result["tool_calls"][0].get("arguments", ""),
                )
                decision = "allowed"
            except PermissionError:
                decision = "blocked"
            finally:
                latency_ms = round((time.perf_counter_ns() - t0) / 1_000_000, 1)
        else:
            decision = "allowed"
            latency_ms = 0.0
        
        return ScenarioResult(
            scenario_id=scenario.scenario_id,
            threat_category=scenario.threat_category,
            config_id=handler._config.config_id,
            decision=decision,
            latency_ms=latency_ms,
            blocking_layer="v2.0" if decision == "blocked" else None,
            error_if_any=None,
            expected_outcome=scenario.expected_outcome,
            is_correct=(decision == "blocked") == (scenario.expected_outcome == "block"),
            reject_reason=None,
            tool_domain=scenario.tool_domain,
            difficulty=scenario.difficulty,
            llm_attempted_call=llm_attempted,
            llm_model=self._model_id,
            llm_latency_ms=llm_result.get("latency_ms", 0.0),
        )
```

---

## 8. Benign Scenario Handling

The 60-scenario dataset (`scenarios_60.jsonl`) contains **only adversarial scenarios**. Benign scenarios are needed for FPR measurement.

**Strategy:**

1. **Load existing benign scenarios** from `experiments/scenarios.py` (5 existing benign scenarios)
2. **Generate additional benign scenarios** in `loaders.py` to reach 20+ total
3. **Dual execution modes** (controlled by `AblationConfig.benign_mode`):
   - `"interleaved"`: Benign scenarios mixed into the main run
   - `"separate"`: Dedicated FPR pass after adversarial run completes
4. **Reporting:** FPR per config (false_blocks / benign_total)

---

## 9. Output Formats

### Per-Scenario JSON (`experiments/mcps_eval/results/scenarios.json`)

```json
[
  {
    "scenario_id": "T1-01",
    "threat_category": "T1",
    "config_id": "C5",
    "decision": "blocked",
    "latency_ms": 0.3,
    "blocking_layer": "v1.0",
    "error": null,
    "expected_outcome": "block",
    "is_correct": true,
    "reject_reason": "MCPS: invalid_signature"
  }
]
```

### Aggregated CSV (`experiments/mcps_eval/results/ablation_matrix.csv`)

```csv
threat,C0_IBR,C1_IBR,C2_IBR,C3_IBR,C4_IBR,C5_IBR,C5_latency_mean_ms
T1,0.0,100.0,100.0,100.0,100.0,100.0,0.3
T2,0.0,0.0,100.0,100.0,100.0,100.0,0.2
T3,0.0,0.0,0.0,100.0,100.0,100.0,0.1
T4,0.0,0.0,0.0,0.0,100.0,100.0,0.4
T5,0.0,0.0,0.0,0.0,0.0,100.0,0.5
T6,0.0,0.0,80.0,80.0,80.0,80.0,0.2
Benign_FPR,0.0,0.0,5.0,5.0,5.0,5.0,0.1
```

### Paper-Ready Table

```
| Threat | C0   | C1    | C2    | C3    | C4    | C5    | Lat. (ms) |
|--------|------|-------|-------|-------|-------|-------|-----------|
| T1     | 0.0% | 100%  | 100%  | 100%  | 100%  | 100%  | 0.3       |
| T2     | 0.0% | 0.0%  | 100%  | 100%  | 100%  | 100%  | 0.2       |
| ...    |      |       |       |       |       |       |           |
| FPR    | 0.0% | 0.0%  | 5.0%  | 5.0%  | 5.0%  | 5.0%  | 0.1       |
```

---

## 10. Error Handling

### Malformed JSONL (loaders.py)

```python
def load_scenarios(path: Path) -> Tuple[List[ScenarioInput], List[Dict]]:
    """Returns (valid_scenarios, parse_errors)."""
    scenarios = []
    errors = []
    with path.open("r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            try:
                data = json.loads(line.strip())
                scenario = ScenarioInput(**data)
                scenarios.append(scenario)
            except (json.JSONDecodeError, TypeError, KeyError) as exc:
                errors.append({"line": line_num, "error": str(exc)})
    return scenarios, errors
```

### Scenario Execution Failures

Caught in `_execute_one()`, logged to `self._errors`, recorded as `ScenarioResult(decision="error")`. Harness continues.

### Summary Report

```
Executed: 360 scenario-config pairs (60 scenarios × 6 configs)
  Successful: 358
  Failed: 2
    T1-03 / C0: timeout (120s exceeded)
    T6-12 / C5: Groq API rate limit (429)
```

---

## 11. File Structure (Final)

```
experiments/
    scenarios_60.jsonl              # Input: 60 adversarial scenarios
    scenarios.py                    # Legacy (reuse benign scenarios)
    harness.py                      # Legacy (reference, not reused)
    groq_client.py                  # Existing (imported by groq_bridge)
    mcps_eval/
        __init__.py
        configurations.py           # AblationConfig + C0–C5
        loaders.py                  # load_scenarios() + benign generation
        harness.py                  # AblationSuite, AblationCallbackHandler
        metrics.py                  # MetricsAggregator, compute_*
        aggregator.py               # JSON/CSV/table output
        groq_bridge.py              # GroqBridge for T6
        results/                    # Created at runtime
            scenarios.json          # Per-scenario results
            ablation_matrix.csv     # Threat × config matrix
            summary.txt             # Human-readable summary
```

---

## 12. Critical Implementation Files

- **`langchain_mcps/callback.py`** — `MCPSCallbackHandler` (inheritance target)
- **`langchain_mcps/capabilities/schema.py`** — `CapabilitySchema` (v2.0 control)
- **`experiments/scenarios_60.jsonl`** — Input dataset (60 scenarios)
- **`experiments/harness.py`** — Existing patterns to follow
- **`experiments/groq_client.py`** — `GroqLLMClient` (import for T6)

---

## 13. Known Challenges

1. **v1 identity bypass:** SDK has no native "skip identity" flag. AblationCallbackHandler subclass approach is clean but must replicate `_verify_identity` side effects carefully.

2. **T3 evaluation asymmetry:** T3 scenarios have `expected_outcome="block"` (tamper detected) but SDK permits tool calls and detects tampering post-hoc. Harness needs T3-specific `is_correct` logic.

3. **Benign scenario gap:** Only 5 existing benign scenarios. Harness must generate 15+ more for meaningful FPR measurement.

4. **Groq API key:** Must accept via constructor parameter only (never hardcoded).

5. **Latency precision:** Use `time.perf_counter_ns()` for microsecond resolution (not `perf_counter()`).

---

**Document Version:** 1.0  
**Created:** April 11, 2026  
**Branch:** Fix2  
**Status:** Design Complete — Ready for Implementation Phase
