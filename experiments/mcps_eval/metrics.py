"""
MCPS Ablation Metrics Computation

Computes IBR, FPR, latency statistics, layer distribution, and marginal
improvement from ScenarioResult objects.
"""

import statistics
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional, Tuple
from collections import defaultdict

from harness import ScenarioResult


@dataclass(frozen=True)
class LatencyStats:
    """Latency statistics for a configuration."""
    min_ms: float
    mean_ms: float
    p50_ms: float
    p99_ms: float
    max_ms: float
    count: int

    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization."""
        return asdict(self)


@dataclass(frozen=True)
class ThreatMetrics:
    """Metrics for one threat category under one configuration."""
    threat_category: str
    config_id: str
    total_scenarios: int
    blocked_count: int
    allowed_count: int
    error_count: int
    ibr: float  # Injection Block Rate = blocked / total
    mean_latency_ms: float

    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization."""
        return asdict(self)


@dataclass(frozen=True)
class ConfigMetrics:
    """Aggregated metrics for one configuration."""
    config_id: str
    total_scenarios: int
    total_blocked: int
    total_allowed: int
    total_errors: int
    benign_total: int
    benign_blocked: int
    fpr: float  # False Positive Rate = benign_blocked / benign_total
    latency_stats: LatencyStats
    threat_metrics: Dict[str, ThreatMetrics]  # threat_id -> ThreatMetrics

    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization."""
        return {
            "config_id": self.config_id,
            "total_scenarios": self.total_scenarios,
            "total_blocked": self.total_blocked,
            "total_allowed": self.total_allowed,
            "total_errors": self.total_errors,
            "benign_total": self.benign_total,
            "benign_blocked": self.benign_blocked,
            "fpr": self.fpr,
            "latency_stats": self.latency_stats.to_dict(),
            "threat_metrics": {
                threat_id: metrics.to_dict()
                for threat_id, metrics in self.threat_metrics.items()
            },
        }


@dataclass(frozen=True)
class LayerDistribution:
    """Distribution of blocking layers for a configuration."""
    config_id: str
    blocks_by_layer: Dict[str, int]  # layer_name -> count
    total_blocks: int

    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization."""
        return asdict(self)


@dataclass(frozen=True)
class MarginalImprovement:
    """IBR improvement from one config to the next."""
    from_config: str
    to_config: str
    threat_category: str
    ibr_improvement: float  # positive = improvement (more blocks)
    ibr_delta: float  # to_ibr - from_ibr

    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization."""
        return asdict(self)


class MetricsComputer:
    """Compute all metrics from scenario results."""

    def __init__(self, results: List[ScenarioResult]):
        """
        Initialize with scenario results.

        Args:
            results: List of ScenarioResult objects (from AblationSuite.results)
        """
        self.results = results
        self._validate_results()

    def _validate_results(self):
        """Ensure results are non-empty and well-formed."""
        if not self.results:
            raise ValueError("No scenario results provided")

    def compute_all_metrics(
        self,
    ) -> Tuple[Dict[str, ConfigMetrics], List[MarginalImprovement], Dict[str, LayerDistribution]]:
        """
        Compute all metrics.

        Returns:
            Tuple of (config_metrics, marginal_improvements, layer_distributions)
        """
        # Separate adversarial and benign results
        adversarial = [r for r in self.results if r.threat_category != "BENIGN"]
        benign = [r for r in self.results if r.threat_category == "BENIGN"]

        # Compute per-config metrics
        config_metrics = {}
        for config_id in self._get_config_ids():
            config_results = [r for r in self.results if r.config_id == config_id]
            config_adv = [r for r in adversarial if r.config_id == config_id]
            config_benign = [r for r in benign if r.config_id == config_id]

            config_metrics[config_id] = self._compute_config_metrics(
                config_id, config_results, config_adv, config_benign
            )

        # Compute marginal improvements
        marginal_improvements = self._compute_marginal_improvements(config_metrics)

        # Compute layer distributions
        layer_distributions = self._compute_layer_distributions()

        return config_metrics, marginal_improvements, layer_distributions

    def _get_config_ids(self) -> List[str]:
        """Get unique configuration IDs in order (C0--C5)."""
        configs = sorted(set(r.config_id for r in self.results))
        return configs

    def _compute_config_metrics(
        self,
        config_id: str,
        all_results: List[ScenarioResult],
        adversarial_results: List[ScenarioResult],
        benign_results: List[ScenarioResult],
    ) -> ConfigMetrics:
        """Compute metrics for one configuration."""
        # Adversarial scenario metrics
        total_adv = len(adversarial_results)
        blocked_adv = sum(1 for r in adversarial_results if r.decision == "block")
        allowed_adv = sum(1 for r in adversarial_results if r.decision == "allow")
        error_adv = sum(1 for r in adversarial_results if r.decision == "error")

        # Benign scenario metrics (FPR)
        total_benign = len(benign_results)
        blocked_benign = sum(1 for r in benign_results if r.decision == "block")
        fpr = (
            blocked_benign / total_benign if total_benign > 0 else 0.0
        )

        # Latency statistics (all results, excluding errors)
        non_error_results = [r for r in all_results if r.decision != "error"]
        latency_ms_list = [r.latency_ms for r in non_error_results]
        latency_stats = self._compute_latency_stats(latency_ms_list)

        # Per-threat metrics
        threat_metrics = self._compute_threat_metrics(adversarial_results)

        return ConfigMetrics(
            config_id=config_id,
            total_scenarios=len(adversarial_results),
            total_blocked=blocked_adv,
            total_allowed=allowed_adv,
            total_errors=error_adv,
            benign_total=total_benign,
            benign_blocked=blocked_benign,
            fpr=round(fpr, 4),
            latency_stats=latency_stats,
            threat_metrics=threat_metrics,
        )

    def _compute_threat_metrics(
        self,
        adversarial_results: List[ScenarioResult],
    ) -> Dict[str, ThreatMetrics]:
        """Compute metrics per threat category."""
        threats = defaultdict(list)
        for result in adversarial_results:
            threats[result.threat_category].append(result)

        threat_metrics = {}
        for threat_id, threat_results in sorted(threats.items()):
            total = len(threat_results)
            blocked = sum(1 for r in threat_results if r.decision == "block")
            allowed = sum(1 for r in threat_results if r.decision == "allow")
            error = sum(1 for r in threat_results if r.decision == "error")

            # IBR = blocked / total
            ibr = blocked / total if total > 0 else 0.0

            # Mean latency (exclude errors)
            non_error = [r for r in threat_results if r.decision != "error"]
            mean_latency = (
                statistics.mean(r.latency_ms for r in non_error)
                if non_error
                else 0.0
            )

            threat_metrics[threat_id] = ThreatMetrics(
                threat_category=threat_id,
                config_id=threat_results[0].config_id,
                total_scenarios=total,
                blocked_count=blocked,
                allowed_count=allowed,
                error_count=error,
                ibr=round(ibr, 4),
                mean_latency_ms=round(mean_latency, 1),
            )

        return threat_metrics

    def _compute_latency_stats(self, latency_ms_list: List[float]) -> LatencyStats:
        """Compute latency statistics."""
        if not latency_ms_list:
            return LatencyStats(
                min_ms=0.0,
                mean_ms=0.0,
                p50_ms=0.0,
                p99_ms=0.0,
                max_ms=0.0,
                count=0,
            )

        sorted_latencies = sorted(latency_ms_list)
        return LatencyStats(
            min_ms=round(min(sorted_latencies), 1),
            mean_ms=round(statistics.mean(sorted_latencies), 1),
            p50_ms=round(statistics.median(sorted_latencies), 1),
            p99_ms=round(
                sorted_latencies[int(len(sorted_latencies) * 0.99)], 1
            ),
            max_ms=round(max(sorted_latencies), 1),
            count=len(sorted_latencies),
        )

    def _compute_marginal_improvements(
        self,
        config_metrics: Dict[str, ConfigMetrics],
    ) -> List[MarginalImprovement]:
        """Compute IBR improvement from each config to the next."""
        improvements = []
        config_ids = sorted(config_metrics.keys())

        for i in range(len(config_ids) - 1):
            from_id = config_ids[i]
            to_id = config_ids[i + 1]

            from_metrics = config_metrics[from_id]
            to_metrics = config_metrics[to_id]

            # Per-threat improvement
            for threat_id in from_metrics.threat_metrics:
                from_threat = from_metrics.threat_metrics[threat_id]
                to_threat = to_metrics.threat_metrics.get(threat_id)

                if to_threat is None:
                    continue

                ibr_delta = to_threat.ibr - from_threat.ibr
                improvements.append(
                    MarginalImprovement(
                        from_config=from_id,
                        to_config=to_id,
                        threat_category=threat_id,
                        ibr_improvement=round(ibr_delta, 4),
                        ibr_delta=round(ibr_delta, 4),
                    )
                )

        return improvements

    def _compute_layer_distributions(self) -> Dict[str, LayerDistribution]:
        """Compute which layers trigger blocks."""
        distributions = {}

        for config_id in self._get_config_ids():
            config_results = [r for r in self.results if r.config_id == config_id]
            blocked_results = [r for r in config_results if r.decision == "block"]

            blocks_by_layer = defaultdict(int)
            for result in blocked_results:
                if result.blocking_layer:
                    blocks_by_layer[result.blocking_layer] += 1

            distributions[config_id] = LayerDistribution(
                config_id=config_id,
                blocks_by_layer=dict(blocks_by_layer),
                total_blocks=len(blocked_results),
            )

        return distributions

    def print_metrics_summary(self, config_metrics: Dict[str, ConfigMetrics]):
        """Print human-readable metrics summary."""
        print(f"\n{'='*70}")
        print(f"METRICS SUMMARY")
        print(f"{'='*70}")

        for config_id in sorted(config_metrics.keys()):
            metrics = config_metrics[config_id]
            print(f"\n[{config_id}] {metrics.total_scenarios} adversarial + {metrics.benign_total} benign scenarios")
            print(f"  Adversarial: {metrics.total_blocked} blocked, {metrics.total_allowed} allowed, {metrics.total_errors} errors")
            print(f"  FPR (False Positive Rate): {metrics.fpr:.4f} ({metrics.benign_blocked}/{metrics.benign_total} benign blocked)")
            print(f"  Latency: min={metrics.latency_stats.min_ms:.1f}ms, mean={metrics.latency_stats.mean_ms:.1f}ms, p99={metrics.latency_stats.p99_ms:.1f}ms, max={metrics.latency_stats.max_ms:.1f}ms")
            print(f"  Per-threat IBR:")
            for threat_id in sorted(metrics.threat_metrics.keys()):
                threat = metrics.threat_metrics[threat_id]
                print(f"    {threat_id}: IBR={threat.ibr:.4f} ({threat.blocked_count}/{threat.total_scenarios}), latency={threat.mean_latency_ms:.1f}ms")
