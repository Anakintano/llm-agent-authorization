"""
Test metrics.py module with sanity test results.
"""

from pathlib import Path
from configurations import list_configs
from scenario_loader import load_all_scenarios
from harness import AblationSuite, ScenarioResult
from metrics import MetricsComputer


def test_metrics_with_sanity_results():
    """Test metrics computation with 5 scenarios across all configs."""
    print("[TEST] Metrics computation with sanity results (5 scenarios x 6 configs)")

    # Load scenarios
    scenarios_path = Path("experiments/scenarios_60.jsonl")
    adversarial, benign = load_all_scenarios(scenarios_path)

    print(f"  Loaded {len(adversarial)} adversarial + {len(benign)} benign scenarios")

    # Get configs
    configs = list_configs()
    print(f"  Loaded {len(configs)} configurations (C0--C5)")

    # Run sanity test harness
    harness = AblationSuite(
        scenarios=adversarial,
        benign_scenarios=benign,
        configs=configs,
        output_dir=Path("experiments/mcps_eval/results"),
    )

    results = harness.run_sanity_test(num_scenarios=5)
    print(f"  Executed {len(results)} scenario-config pairs")

    # Compute metrics
    computer = MetricsComputer(results)
    config_metrics, marginal_improvements, layer_distributions = computer.compute_all_metrics()

    print(f"  Computed metrics for {len(config_metrics)} configurations")

    # Print summary
    computer.print_metrics_summary(config_metrics)

    # Print marginal improvements
    if marginal_improvements:
        print(f"\n{'='*70}")
        print(f"MARGINAL IMPROVEMENTS")
        print(f"{'='*70}")
        for improvement in marginal_improvements[:10]:  # First 10
            print(f"  {improvement.from_config} > {improvement.to_config} / {improvement.threat_category}: IBR delta = {improvement.ibr_delta:+.4f}")

    # Print layer distributions
    print(f"\n{'='*70}")
    print(f"LAYER DISTRIBUTIONS")
    print(f"{'='*70}")
    for config_id in sorted(layer_distributions.keys()):
        dist = layer_distributions[config_id]
        if dist.total_blocks > 0:
            print(f"  {config_id}: {dist.total_blocks} blocks")
            for layer, count in sorted(dist.blocks_by_layer.items()):
                print(f"    {layer}: {count}")
        else:
            print(f"  {config_id}: no blocks (baseline or inactive layers)")

    print(f"\n[PASS] Metrics computation successful")
    return config_metrics, marginal_improvements, layer_distributions


if __name__ == "__main__":
    test_metrics_with_sanity_results()
