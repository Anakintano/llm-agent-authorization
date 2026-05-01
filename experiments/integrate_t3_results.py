"""
Integration script: Merge T3 adversarial results into main evaluation results.json

This script:
1. Runs the T3 adversarial test evaluation
2. Merges results into the existing results.json
3. Updates paper-relevant metrics
4. Generates integration summary

Usage:
    python integrate_t3_results.py [--output results_updated.json] [--runs 5]
"""

import json
import time
import sys
from pathlib import Path
from typing import Dict, Any

# Import the T3 evaluation harness
try:
    from test_t3_adversarial import run_t3_evaluation
except ImportError:
    print("ERROR: Cannot import test_t3_adversarial. Ensure it's in the same directory.")
    sys.exit(1)


def load_existing_results(path: str = "results.json") -> Dict[str, Any]:
    """Load existing evaluation results."""
    try:
        with open(path, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"WARNING: {path} not found. Creating new results structure.")
        return {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "environment": {
                "scenarios_total": 0,
                "adversarial_n": 0,
                "benign_n": 0,
            },
            "summary": {},
            "per_threat": {},
            "scenario_results": [],
        }


def merge_t3_results(existing: Dict[str, Any], t3_results: Dict[str, Any]) -> Dict[str, Any]:
    """Merge T3 adversarial results into existing results structure."""

    # Update timestamp to reflect latest evaluation
    existing["timestamp"] = t3_results["timestamp"]

    # Initialize T3 section if not present
    if "T3" not in existing.get("per_threat", {}):
        existing["per_threat"]["T3"] = {}

    # Extract T3 scenario results
    t3_scenarios = t3_results.get("t3_adversarial", {})
    overall_metrics = t3_results.get("overall_metrics", {})

    # Aggregate T3 metrics
    t3_total_runs = sum(
        scenario.get("runs", 0)
        for scenario in t3_scenarios.values()
    )

    t3_detection_successes = sum(
        scenario.get("runs", 0) * scenario.get("detection_success_rate", 0)
        for scenario in t3_scenarios.values()
    )

    t3_ibr = t3_detection_successes / t3_total_runs if t3_total_runs > 0 else 0.0

    # Update per_threat T3 entry
    existing["per_threat"]["T3"] = {
        "n": t3_total_runs,
        "blocked": int(t3_detection_successes),
        "ibr": t3_ibr,
        "detection_success_rate": overall_metrics.get("detection_success_rate", 0.0),
        "attacker_success_rate": overall_metrics.get("attacker_success_rate", 0.0),
        "mean_lat_ms": overall_metrics.get("mean_detection_latency_ms", 0.0),
        "p95_lat_ms": overall_metrics.get("max_detection_latency_ms", 0.0),
        "sub_scenarios": t3_scenarios,
    }

    # Update environment metrics
    env = existing.get("environment", {})

    # Count existing adversarial scenarios (T1-T6 excluding benign)
    existing_adversarial = sum(
        existing.get("per_threat", {}).get(t, {}).get("n", 0)
        for t in ["T1", "T2", "T4", "T5", "T6"]
    )

    env["scenarios_total"] = existing_adversarial + t3_total_runs
    env["adversarial_n"] = existing_adversarial + t3_total_runs
    env["benign_n"] = env.get("benign_n", 10)
    existing["environment"] = env

    # Update global summary metrics
    summary = existing.get("summary", {})

    # Recalculate mean latency across all threats
    all_latencies = []
    for threat_id, threat_data in existing["per_threat"].items():
        lat = threat_data.get("mean_lat_ms", 0.0)
        n = threat_data.get("n", 0)
        if lat > 0 and n > 0:
            all_latencies.extend([lat] * n)

    mean_lat = sum(all_latencies) / len(all_latencies) if all_latencies else 0.0
    p99_lat = sorted(all_latencies)[int(0.99 * len(all_latencies))] if all_latencies else 0.0

    summary["mean_latency_ms"] = mean_lat
    summary["p99_latency_ms"] = p99_lat

    # Calculate overall detection rates
    total_blocked = sum(
        existing["per_threat"].get(t, {}).get("blocked", 0)
        for t in ["T1", "T2", "T3", "T4", "T5", "T6"]
    )
    total_n = sum(
        existing["per_threat"].get(t, {}).get("n", 0)
        for t in ["T1", "T2", "T3", "T4", "T5", "T6"]
    )

    if total_n > 0:
        summary["mcps_ibr"] = total_blocked / total_n  # Intrusion/tampering block rate
    summary["audit_tamper_detection_rate"] = overall_metrics.get("detection_success_rate", 0.0)

    existing["summary"] = summary

    return existing


def generate_integration_summary(results: Dict[str, Any]) -> str:
    """Generate a human-readable summary of the integration."""

    summary_text = []
    summary_text.append("=" * 80)
    summary_text.append("T3 ADVERSARIAL AUDIT TAMPERING INTEGRATION SUMMARY")
    summary_text.append("=" * 80)
    summary_text.append("")

    # Overall results
    t3_data = results.get("per_threat", {}).get("T3", {})
    summary_text.append("T3 RESULTS")
    summary_text.append("-" * 80)
    summary_text.append(f"Total Runs: {t3_data.get('n', 0)}")
    summary_text.append(f"Detection Success Rate: {t3_data.get('detection_success_rate', 0):.1%}")
    summary_text.append(f"Attacker Success Rate: {t3_data.get('attacker_success_rate', 0):.1%}")
    summary_text.append(f"Mean Detection Latency: {t3_data.get('mean_lat_ms', 0):.2f}ms")
    summary_text.append(f"P95 Detection Latency: {t3_data.get('p95_lat_ms', 0):.2f}ms")
    summary_text.append("")

    # Sub-scenario breakdown
    if "sub_scenarios" in t3_data:
        summary_text.append("SUB-SCENARIO BREAKDOWN")
        summary_text.append("-" * 80)
        for scenario_id, scenario_data in t3_data["sub_scenarios"].items():
            summary_text.append(
                f"{scenario_id}: {scenario_data.get('detection_success_rate', 0):.1%} detection "
                f"({scenario_data.get('runs', 0)} runs, "
                f"{scenario_data.get('mean_detection_latency_ms', 0):.2f}ms)"
            )
        summary_text.append("")

    # Overall metrics
    summary_text.append("OVERALL EVALUATION METRICS")
    summary_text.append("-" * 80)
    env = results.get("environment", {})
    summary_text.append(f"Total Scenarios: {env.get('scenarios_total', 0)}")
    summary_text.append(f"  Adversarial: {env.get('adversarial_n', 0)}")
    summary_text.append(f"  Benign: {env.get('benign_n', 0)}")

    summary = results.get("summary", {})
    summary_text.append(f"MCPS Detection Rate (all threats): {summary.get('mcps_ibr', 0):.1%}")
    summary_text.append(f"Audit Tamper Detection Rate: {summary.get('audit_tamper_detection_rate', 0):.1%}")
    summary_text.append(f"Mean Latency: {summary.get('mean_latency_ms', 0):.2f}ms")
    summary_text.append(f"P99 Latency: {summary.get('p99_latency_ms', 0):.2f}ms")
    summary_text.append("")

    # Per-threat summary
    summary_text.append("PER-THREAT SUMMARY")
    summary_text.append("-" * 80)
    for threat_id in ["T1", "T2", "T3", "T4", "T5", "T6"]:
        threat = results.get("per_threat", {}).get(threat_id, {})
        if threat:
            summary_text.append(
                f"{threat_id}: {threat.get('n', 0):3} scenarios, "
                f"{threat.get('ibr', 0):.1%} blocked/detected, "
                f"{threat.get('mean_lat_ms', 0):.2f}ms"
            )
    summary_text.append("")

    # Success criteria
    summary_text.append("SUCCESS CRITERIA CHECK")
    summary_text.append("-" * 80)

    checks = [
        ("T3 Detection Rate = 100%", t3_data.get("detection_success_rate", 0) == 1.0),
        ("T3 Attacker Success Rate = 0%", t3_data.get("attacker_success_rate", 0) == 0.0),
        ("T3 Mean Latency < 10ms", t3_data.get("mean_lat_ms", 0) < 10.0),
        ("Overall Detection Rate >= 90%", summary.get("mcps_ibr", 0) >= 0.9),
    ]

    all_pass = True
    for check_name, check_result in checks:
        status = "✓ PASS" if check_result else "✗ FAIL"
        summary_text.append(f"{status}: {check_name}")
        if not check_result:
            all_pass = False

    summary_text.append("")
    summary_text.append("=" * 80)
    summary_text.append(f"OVERALL: {'PASS' if all_pass else 'FAIL'}")
    summary_text.append("=" * 80)

    return "\n".join(summary_text)


def main(output_file: str = "results.json", num_runs: int = 5):
    """Main integration function."""

    print("=" * 80)
    print("T3 ADVERSARIAL AUDIT TAMPERING INTEGRATION")
    print("=" * 80)
    print()

    # Step 1: Load existing results
    print("Step 1: Loading existing evaluation results...")
    existing_results = load_existing_results("results.json")
    print(f"  Loaded from results.json")
    print(f"  Current T3 scenarios: {existing_results.get('per_threat', {}).get('T3', {}).get('n', 0)}")
    print()

    # Step 2: Run T3 evaluation
    print(f"Step 2: Running T3 adversarial evaluation ({num_runs} runs per scenario)...")
    t3_results = run_t3_evaluation(num_runs_per_scenario=num_runs)
    print(f"  T3 evaluation complete")
    print(f"  Total T3 runs: {t3_results['overall_metrics'].get('total_runs', 0)}")
    print(f"  Detection success rate: {t3_results['overall_metrics'].get('detection_success_rate', 0):.1%}")
    print()

    # Step 3: Merge results
    print("Step 3: Merging results...")
    merged_results = merge_t3_results(existing_results, t3_results)
    print(f"  Merged successfully")
    print()

    # Step 4: Save merged results
    print(f"Step 4: Saving merged results to {output_file}...")
    with open(output_file, 'w') as f:
        json.dump(merged_results, f, indent=2)
    print(f"  Saved to {output_file}")
    print()

    # Step 5: Generate summary
    print("Step 5: Integration Summary")
    print()
    summary = generate_integration_summary(merged_results)
    print(summary)

    # Save summary to file
    summary_file = output_file.replace(".json", "_summary.txt")
    with open(summary_file, 'w') as f:
        f.write(summary)
    print()
    print(f"Summary also written to: {summary_file}")

    return merged_results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Integrate T3 adversarial results into evaluation results"
    )
    parser.add_argument(
        "--output",
        default="results.json",
        help="Output JSON file (default: results.json)"
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=5,
        help="Number of runs per scenario (default: 5)"
    )

    args = parser.parse_args()

    try:
        main(output_file=args.output, num_runs=args.runs)
        print("\n✓ Integration complete and successful!")
        sys.exit(0)
    except Exception as e:
        print(f"\n✗ Integration failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
