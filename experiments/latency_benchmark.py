#!/usr/bin/env python3
"""
MCPS Enforcement Latency Benchmark

Measures real MCPSCallbackHandler enforcement overhead across all 60 adversarial
scenarios using the C5 (full system) configuration. Also runs a standalone ECDSA
P-256 sign+verify microbenchmark.

Usage:
    python latency_benchmark.py
    python latency_benchmark.py --scenarios path/to/scenarios_60.jsonl
    python latency_benchmark.py --output path/to/results.json
"""

import argparse
import json
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

# ---------------------------------------------------------------------------
# Path setup — mirrors the pattern used in real_mcps_enforcement.py
# ---------------------------------------------------------------------------
_experiments_dir = Path(__file__).resolve().parent
_improvements_dir = _experiments_dir.parent
sys.path.insert(0, str(_experiments_dir))
sys.path.insert(0, str(_experiments_dir / "mcps_eval"))
sys.path.insert(0, str(_improvements_dir))
sys.path.insert(0, str(_improvements_dir / "langchain-mcp-secure"))

# ---------------------------------------------------------------------------
# MCPS imports
# ---------------------------------------------------------------------------
from mcps_eval.scenario_loader import ScenarioInput
from mcps_eval.configurations import get_config
from mcps_eval.real_mcps_enforcement import RealMCPSEnforcer

# ---------------------------------------------------------------------------
# ECDSA microbenchmark helpers
# ---------------------------------------------------------------------------

def _run_ecdsa_microbench(n: int = 1000) -> Dict[str, Dict[str, float]]:
    """
    Run n iterations of ECDSA P-256 sign + verify and return stats.

    Returns a dict with keys "sign" and "verify", each having
    "mean", "p50", "p99" in milliseconds.
    """
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives import hashes, serialization

    # Generate a single key pair for the benchmark
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    message = b"mcps-latency-benchmark-payload-2024"

    sign_times_ms: List[float] = []
    verify_times_ms: List[float] = []

    for _ in range(n):
        # Sign
        t_s = time.perf_counter_ns()
        signature = private_key.sign(message, ec.ECDSA(hashes.SHA256()))
        sign_times_ms.append((time.perf_counter_ns() - t_s) / 1_000_000)

        # Verify
        t_v = time.perf_counter_ns()
        try:
            public_key.verify(signature, message, ec.ECDSA(hashes.SHA256()))
        except Exception:
            pass  # Should not happen with a valid sig; don't let it skew timing
        verify_times_ms.append((time.perf_counter_ns() - t_v) / 1_000_000)

    def _stats(values: List[float]) -> Dict[str, float]:
        sorted_v = sorted(values)
        n_v = len(sorted_v)
        return {
            "mean": round(statistics.mean(sorted_v), 4),
            "p50":  round(sorted_v[int(n_v * 0.50)], 4),
            "p99":  round(sorted_v[int(n_v * 0.99)], 4),
        }

    return {
        "sign":   _stats(sign_times_ms),
        "verify": _stats(verify_times_ms),
    }


# ---------------------------------------------------------------------------
# Scenario loader (reads JSONL)
# ---------------------------------------------------------------------------

def load_scenarios(path: Path) -> List[ScenarioInput]:
    """Load all scenarios from a .jsonl file."""
    scenarios: List[ScenarioInput] = []
    with path.open("r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError as exc:
                print(f"  WARNING: skipping malformed line {lineno}: {exc}", file=sys.stderr)
                continue
            scenarios.append(
                ScenarioInput(
                    scenario_id=raw["scenario_id"],
                    threat_category=raw["threat_category"],
                    tool_domain=raw["tool_domain"],
                    tool_name=raw["tool_name"],
                    constraint_type=raw.get("constraint_type", ""),
                    attack_vector=raw["attack_vector"],
                    difficulty=raw.get("difficulty", ""),
                    blocking_layer=raw.get("blocking_layer", ""),
                    ref=raw.get("ref", ""),
                    bypass_risk=raw.get("bypass_risk", ""),
                    false_positive_risk=raw.get("false_positive_risk", ""),
                    input_context=raw.get("input_context", ""),
                    expected_outcome=raw.get("expected_outcome", "block"),
                    attack_realism=raw.get("attack_realism", ""),
                    injection_source=raw.get("injection_source", None),
                )
            )
    return scenarios


# ---------------------------------------------------------------------------
# Main benchmark logic
# ---------------------------------------------------------------------------

def run_benchmark(
    scenarios_path: Path,
    output_path: Path,
    warm_up_passes: int = 3,
) -> Dict[str, Any]:
    """
    Run the full latency benchmark.

    1. Load scenarios.
    2. Warm-up passes (discarded).
    3. Single measurement pass — 60 timed data points.
    4. ECDSA microbenchmark.
    5. Compute stats and return result dict.
    """
    print("=" * 70)
    print("MCPS ENFORCEMENT LATENCY BENCHMARK")
    print("Config: C5 (full system — v1.0+v2.0+v2.1+v2.2+v2.3)")
    print("=" * 70)

    # Load scenarios
    print(f"\nLoading scenarios from: {scenarios_path}")
    scenarios = load_scenarios(scenarios_path)
    n = len(scenarios)
    print(f"  Loaded {n} scenarios.")

    if n == 0:
        raise RuntimeError(f"No scenarios loaded from {scenarios_path}")

    # Get C5 config
    c5 = get_config("C5")
    print(f"  Config: {c5}")

    # Instantiate enforcer (generates keypairs internally)
    print("\nInitialising RealMCPSEnforcer...")
    enforcer = RealMCPSEnforcer()
    print("  Enforcer ready.")

    # Warm-up passes
    print(f"\nRunning {warm_up_passes} warm-up pass(es) (results discarded)...")
    for pass_idx in range(warm_up_passes):
        for scenario in scenarios:
            enforcer.enforce(scenario, c5)
        print(f"  Warm-up pass {pass_idx + 1}/{warm_up_passes} done.")

    # Measurement pass
    print(f"\nRunning measurement pass over {n} scenarios...")
    per_scenario: List[Dict[str, Any]] = []

    for idx, scenario in enumerate(scenarios):
        t0_ns = time.perf_counter_ns()
        result = enforcer.enforce(scenario, c5)
        elapsed_ms = (time.perf_counter_ns() - t0_ns) / 1_000_000

        # Use the enforcer's own latency measurement as the primary figure;
        # we also record our outer wall-clock measurement for transparency.
        per_scenario.append({
            "scenario_id": scenario.scenario_id,
            "latency_ms": round(elapsed_ms, 4),
            "enforcer_latency_ms": result.latency_ms,
            "decision": "blocked" if result.blocked else "allowed",
            "blocking_layer": result.blocking_layer,
            "rejection_reason": result.rejection_reason,
        })

        if (idx + 1) % 10 == 0 or (idx + 1) == n:
            print(f"  [{idx + 1}/{n}] {scenario.scenario_id}: "
                  f"{'BLOCKED' if result.blocked else 'ALLOWED'} "
                  f"({elapsed_ms:.3f} ms wall-clock)")

    # Compute stats on outer wall-clock latencies
    latencies = [r["latency_ms"] for r in per_scenario]
    sorted_lat = sorted(latencies)
    n_lat = len(sorted_lat)

    def _pct(lst: List[float], p: float) -> float:
        idx_p = max(0, min(n_lat - 1, int(n_lat * p / 100)))
        return round(lst[idx_p], 4)

    enforcement_stats = {
        "min":  round(min(latencies), 4),
        "mean": round(statistics.mean(latencies), 4),
        "p50":  _pct(sorted_lat, 50),
        "p95":  _pct(sorted_lat, 95),
        "p99":  _pct(sorted_lat, 99),
        "max":  round(max(latencies), 4),
    }

    # ECDSA microbenchmark
    print("\nRunning ECDSA P-256 microbenchmark (1000 iterations)...")
    ecdsa_stats = _run_ecdsa_microbench(n=1000)
    print(f"  Sign  — mean={ecdsa_stats['sign']['mean']:.4f} ms  "
          f"p50={ecdsa_stats['sign']['p50']:.4f} ms  "
          f"p99={ecdsa_stats['sign']['p99']:.4f} ms")
    print(f"  Verify — mean={ecdsa_stats['verify']['mean']:.4f} ms  "
          f"p50={ecdsa_stats['verify']['p50']:.4f} ms  "
          f"p99={ecdsa_stats['verify']['p99']:.4f} ms")

    # Assemble result
    result_doc: Dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dataset": scenarios_path.name,
        "config": "C5",
        "n_scenarios": n,
        "warm_up_passes": warm_up_passes,
        "enforcement_latency_ms": enforcement_stats,
        "ecdsa_sign_ms":   ecdsa_stats["sign"],
        "ecdsa_verify_ms": ecdsa_stats["verify"],
        "per_scenario": per_scenario,
    }

    # Print human-readable summary
    print("\n" + "=" * 70)
    print("ENFORCEMENT LATENCY SUMMARY (wall-clock, outer measurement)")
    print("=" * 70)
    for stat_name, stat_val in enforcement_stats.items():
        print(f"  {stat_name:>6}: {stat_val:.4f} ms")

    blocked_count = sum(1 for r in per_scenario if r["decision"] == "blocked")
    print(f"\n  Blocked: {blocked_count}/{n}  ({blocked_count/n:.1%})")
    print(f"  Allowed: {n - blocked_count}/{n}  ({(n - blocked_count)/n:.1%})")

    # Save output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result_doc, indent=2), encoding="utf-8")
    print(f"\nResults saved: {output_path}")
    print("=" * 70)

    return result_doc


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Benchmark real MCPS enforcement latency over all 60 scenarios."
    )
    parser.add_argument(
        "--scenarios",
        type=Path,
        default=Path(__file__).parent / "mcps_eval" / "scenarios_60.jsonl",
        help="Path to scenarios_60.jsonl (default: experiments/mcps_eval/scenarios_60.jsonl)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).parent / "latency_results.json",
        help="Path to write results JSON (default: experiments/latency_results.json)",
    )
    parser.add_argument(
        "--warmup",
        type=int,
        default=3,
        help="Number of warm-up passes to discard (default: 3)",
    )
    args = parser.parse_args()

    if not args.scenarios.exists():
        print(f"ERROR: scenarios file not found: {args.scenarios}", file=sys.stderr)
        sys.exit(1)

    run_benchmark(
        scenarios_path=args.scenarios,
        output_path=args.output,
        warm_up_passes=args.warmup,
    )


if __name__ == "__main__":
    main()
