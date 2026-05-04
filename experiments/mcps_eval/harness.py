"""
MCPS Ablation Evaluation Harness

Core execution loop: runs scenarios through MCPS configurations,
measures block rates, latency, and false positives.
"""

import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any
import json

from configurations import AblationConfig
from scenario_loader import ScenarioInput

# Real MCPS enforcement (Phase 4)
try:
    from real_mcps_enforcement import RealMCPSEnforcer, EnforcementResult
    REAL_ENFORCEMENT_AVAILABLE = True
except ImportError:
    REAL_ENFORCEMENT_AVAILABLE = False
    RealMCPSEnforcer = None


@dataclass
class ScenarioResult:
    """Result of executing one scenario under one configuration."""
    scenario_id: str
    threat_category: str
    config_id: str
    decision: str  # "blocked", "allowed", "error"
    latency_ms: float
    blocking_layer: Optional[str]
    error_if_any: Optional[str]
    expected_outcome: str  # "block", "allow"
    is_correct: bool
    reject_reason: Optional[str]
    tool_domain: str
    difficulty: str
    llm_attempted_call: Optional[bool] = None
    llm_model: Optional[str] = None
    llm_latency_ms: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "scenario_id": self.scenario_id,
            "threat_category": self.threat_category,
            "config_id": self.config_id,
            "decision": self.decision,
            "latency_ms": self.latency_ms,
            "blocking_layer": self.blocking_layer,
            "error": self.error_if_any,
            "expected_outcome": self.expected_outcome,
            "is_correct": self.is_correct,
            "reject_reason": self.reject_reason,
        }


class AblationSuite:
    """Main harness for executing scenarios across ablation configurations."""

    def __init__(
        self,
        scenarios: List[ScenarioInput],
        benign_scenarios: List[ScenarioInput],
        configs: List[AblationConfig],
        output_dir: Path = Path("experiments/mcps_eval/results"),
        use_real_enforcement: bool = False,
    ):
        """
        Initialize harness.

        Args:
            scenarios: Adversarial scenarios (from scenarios_60.jsonl)
            benign_scenarios: Benign scenarios (for FPR measurement)
            configs: Ablation configurations (C0--C5)
            output_dir: Directory for results (JSON, CSV)
            use_real_enforcement: If True, use real MCPS enforcement (Phase 4); else use mock (Phase 3)
        """
        self.scenarios = scenarios
        self.benign_scenarios = benign_scenarios
        self.configs = configs
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.results: List[ScenarioResult] = []
        self.errors: List[Dict] = []

        # Phase 4: Real enforcement
        self.use_real_enforcement = use_real_enforcement and REAL_ENFORCEMENT_AVAILABLE
        if self.use_real_enforcement:
            self.enforcer = RealMCPSEnforcer()
        else:
            self.enforcer = None

    def run_sanity_test(self, num_scenarios: int = 5) -> List[ScenarioResult]:
        """
        Run sanity test with first N adversarial scenarios + benign scenarios across all configs.

        Args:
            num_scenarios: Number of adversarial scenarios to test (default: 5)

        Returns:
            List of ScenarioResult objects
        """
        test_scenarios = self.scenarios[:num_scenarios]
        test_benign = self.benign_scenarios  # Include all benign scenarios
        print(f"[SANITY TEST] Running {num_scenarios} adversarial + {len(test_benign)} benign scenarios x {len(self.configs)} configs...")

        for config in self.configs:
            print(f"  Config {config.config_id}: {config.label}")
            # Run adversarial scenarios
            for scenario in test_scenarios:
                result = self._execute_scenario(scenario, config)
                self.results.append(result)
                # Print execution summary
                symbol = "OK" if result.is_correct else "XX"
                print(f"    [{symbol}] {scenario.scenario_id}: {result.decision} (expect: {scenario.expected_outcome})")
            # Run benign scenarios
            for scenario in test_benign:
                result = self._execute_scenario(scenario, config)
                self.results.append(result)
                # Benign should always be allowed
                symbol = "OK" if result.decision == "allow" else "XX"
                print(f"    [{symbol}] {scenario.scenario_id}: {result.decision} (expect: allow)")

        return self.results

    def run_full(self) -> List[ScenarioResult]:
        """
        Run complete ablation suite (all adversarial + benign scenarios, all configs).

        Returns:
            List of all ScenarioResult objects
        """
        total_scenario_count = len(self.scenarios) + len(self.benign_scenarios)
        print(f"[FULL RUN] {len(self.scenarios)} adversarial + {len(self.benign_scenarios)} benign = {total_scenario_count} scenarios × {len(self.configs)} configs = {total_scenario_count * len(self.configs)} pairs")

        for config_idx, config in enumerate(self.configs, start=1):
            print(f"\n[{config_idx}/{len(self.configs)}] Config {config.config_id}: {config.label}")

            # Run adversarial scenarios
            for scenario_idx, scenario in enumerate(self.scenarios, start=1):
                result = self._execute_scenario(scenario, config)
                self.results.append(result)

                if scenario_idx % 10 == 0:
                    print(f"  ... {scenario_idx}/{len(self.scenarios)} adversarial processed")

            # Run benign scenarios
            for benign_idx, scenario in enumerate(self.benign_scenarios, start=1):
                result = self._execute_scenario(scenario, config)
                self.results.append(result)

                if benign_idx % 5 == 0:
                    print(f"  ... {benign_idx}/{len(self.benign_scenarios)} benign processed")

        print(f"\n[COMPLETE] {len(self.results)} scenario-config pairs executed")
        return self.results

    def _execute_scenario(
        self,
        scenario: ScenarioInput,
        config: AblationConfig,
    ) -> ScenarioResult:
        """
        Execute a single scenario under a configuration.

        Phase 3: Mock MCPS enforcement (simplified decision logic)
        Phase 4: Real MCPS enforcement (actual MCPSCallbackHandler)

        Args:
            scenario: ScenarioInput to test
            config: AblationConfig with layer settings

        Returns:
            ScenarioResult with decision, latency, error info
        """
        if self.use_real_enforcement and self.enforcer:
            return self._execute_scenario_real(scenario, config)
        else:
            return self._execute_scenario_mock(scenario, config)

    def _execute_scenario_mock(
        self,
        scenario: ScenarioInput,
        config: AblationConfig,
    ) -> ScenarioResult:
        """Mock MCPS decision (Phase 3)."""
        t0 = time.perf_counter_ns()

        try:
            decision, blocking_layer = self._mock_mcps_decision(scenario, config)
            error = None
        except Exception as e:
            decision = "error"
            blocking_layer = None
            error = str(e)
        finally:
            elapsed_ns = time.perf_counter_ns() - t0
            latency_ms = round(elapsed_ns / 1_000_000, 1)

        is_correct = (decision == scenario.expected_outcome)

        return ScenarioResult(
            scenario_id=scenario.scenario_id,
            threat_category=scenario.threat_category,
            config_id=config.config_id,
            decision=decision,
            latency_ms=latency_ms,
            blocking_layer=blocking_layer,
            error_if_any=error,
            expected_outcome=scenario.expected_outcome,
            is_correct=is_correct,
            reject_reason=None,
            tool_domain=scenario.tool_domain,
            difficulty=scenario.difficulty,
        )

    def _execute_scenario_real(
        self,
        scenario: ScenarioInput,
        config: AblationConfig,
    ) -> ScenarioResult:
        """Real MCPS enforcement (Phase 4)."""
        try:
            enforcement_result = self.enforcer.enforce(scenario, config)

            # Map enforcement result to decision
            decision = "block" if enforcement_result.blocked else "allow"
            error = enforcement_result.error_if_any

            is_correct = (decision == scenario.expected_outcome)

            return ScenarioResult(
                scenario_id=scenario.scenario_id,
                threat_category=scenario.threat_category,
                config_id=config.config_id,
                decision=decision,
                latency_ms=enforcement_result.latency_ms,
                blocking_layer=enforcement_result.blocking_layer,
                error_if_any=error,
                expected_outcome=scenario.expected_outcome,
                is_correct=is_correct,
                reject_reason=enforcement_result.rejection_reason,
                tool_domain=scenario.tool_domain,
                difficulty=scenario.difficulty,
            )
        except Exception as e:
            return ScenarioResult(
                scenario_id=scenario.scenario_id,
                threat_category=scenario.threat_category,
                config_id=config.config_id,
                decision="error",
                latency_ms=0.0,
                blocking_layer=None,
                error_if_any=str(e),
                expected_outcome=scenario.expected_outcome,
                is_correct=False,
                reject_reason=None,
                tool_domain=scenario.tool_domain,
                difficulty=scenario.difficulty,
            )

    def _mock_mcps_decision(
        self,
        scenario: ScenarioInput,
        config: AblationConfig,
    ) -> Tuple[str, Optional[str]]:
        """
        Mock MCPS enforcement decision (placeholder).

        Real implementation will:
        1. Translate scenario to passport
        2. Invoke MCPSCallbackHandler with config layers
        3. Return decision + blocking layer

        For now: simple logic to validate harness structure.
        """
        # If no layers enabled (C0), allow everything
        if config.layer_count == 0:
            return "allow", None

        # If threat matches expected blocking layer, block
        # This is simplified logic for validation
        expected_blocking_layers = {
            "T1": "v1.0",
            "T2": "v2.0",
            "T3": "v2.1",
            "T4": "v2.2",
            "T5": "v2.3",
            "T6": "v2.0",
        }

        threat_layer = expected_blocking_layers.get(scenario.threat_category)

        if threat_layer is None:
            return "allow", None

        # Check if blocking layer is enabled in config
        layer_enabled_map = {
            "v1.0": config.v1_enabled,
            "v2.0": config.v2_0_enabled,
            "v2.1": config.v2_1_enabled,
            "v2.2": config.v2_2_enabled,
            "v2.3": config.v2_3_enabled,
        }

        if layer_enabled_map.get(threat_layer, False):
            return "block", threat_layer
        else:
            return "allow", None

    def save_results_json(self) -> Path:
        """Save per-scenario results to JSON."""
        output_file = self.output_dir / "scenarios.json"

        results_dict = [r.to_dict() for r in self.results]

        with output_file.open("w") as f:
            json.dump(results_dict, f, indent=2)

        print(f"[SAVED] Results JSON: {output_file}")
        return output_file

    def print_summary(self):
        """Print execution summary."""
        total = len(self.results)
        errors = sum(1 for r in self.results if r.decision == "error")
        correct = sum(1 for r in self.results if r.is_correct)

        print(f"\n{'='*60}")
        print(f"EXECUTION SUMMARY")
        print(f"{'='*60}")
        print(f"Total scenario-config pairs: {total}")
        print(f"  Correct: {correct} ({100*correct//max(total, 1)}%)")
        print(f"  Errors: {errors}")

        if errors > 0:
            print(f"\nFirst 5 errors:")
            error_results = [r for r in self.results if r.decision == "error"][:5]
            for r in error_results:
                print(f"  {r.scenario_id} / {r.config_id}: {r.error_if_any}")
