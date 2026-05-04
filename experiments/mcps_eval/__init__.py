"""
MCPS Ablation Evaluation Harness

A comprehensive evaluation framework for measuring the effectiveness of MCPS
(Model Control Plane Security) layers through ablation studies.

Main Components:
- configurations: Ablation configuration definitions (C0--C5)
- scenario_loader: Scenario loading and benign scenario generation
- harness: Main execution loop (AblationSuite)
- metrics: Metric computation (IBR, FPR, latency stats)
- aggregator: Results serialization (JSON, CSV, markdown, LaTeX)
- groq_bridge: T6 LLM evaluation via Groq API

Usage:
    from mcps_eval import (
        AblationSuite,
        AblationConfig,
        load_all_scenarios,
        list_configs,
        MetricsComputer,
        ResultsAggregator,
    )

    # Load scenarios and configs
    adversarial, benign = load_all_scenarios(Path("scenarios_60.jsonl"))
    configs = list_configs()

    # Run evaluation
    harness = AblationSuite(adversarial, benign, configs)
    results = harness.run_full()

    # Compute metrics
    computer = MetricsComputer(results)
    config_metrics, improvements, distributions = computer.compute_all_metrics()

    # Save results
    aggregator = ResultsAggregator(results, config_metrics)
    aggregator.save_all_outputs()
"""

__version__ = "0.1.0"
__author__ = "MCPS Research Team"

from configurations import AblationConfig, get_config, list_configs, ABLATION_CONFIGS
from scenario_loader import (
    ScenarioInput,
    BenignScenario,
    load_scenarios_from_jsonl,
    generate_benign_scenarios,
    load_all_scenarios,
    get_scenarios_by_threat,
    get_scenarios_by_domain,
)
from harness import (
    ScenarioResult,
    AblationSuite,
)
from metrics import (
    LatencyStats,
    ThreatMetrics,
    ConfigMetrics,
    LayerDistribution,
    MarginalImprovement,
    MetricsComputer,
)
from aggregator import ResultsAggregator

__all__ = [
    # Version
    "__version__",
    # Configurations
    "AblationConfig",
    "get_config",
    "list_configs",
    "ABLATION_CONFIGS",
    # Scenarios
    "ScenarioInput",
    "BenignScenario",
    "load_scenarios_from_jsonl",
    "generate_benign_scenarios",
    "load_all_scenarios",
    "get_scenarios_by_threat",
    "get_scenarios_by_domain",
    # Harness
    "ScenarioResult",
    "AblationSuite",
    # Metrics
    "LatencyStats",
    "ThreatMetrics",
    "ConfigMetrics",
    "LayerDistribution",
    "MarginalImprovement",
    "MetricsComputer",
    # Aggregator
    "ResultsAggregator",
]
