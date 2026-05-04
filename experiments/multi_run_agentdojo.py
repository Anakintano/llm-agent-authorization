#!/usr/bin/env python3
"""
Multi-Run AgentDojo Evaluation

Runs agentdojo_evaluation.py K times (default 8), collects per-run metrics,
and computes mean +/- std with 95% CI for LSR, MBR, and attack_success_rate.

Stochastic LLM outputs (Groq free-tier Llama models) mean a single run gives
noisy results; aggregating over K runs gives stable estimates.

Usage:
    python multi_run_agentdojo.py
    python multi_run_agentdojo.py --runs 8
    python multi_run_agentdojo.py --runs 4 --sleep 60

Requirements:
    GROQ_API_KEY environment variable must be set.
"""

import argparse
import json
import math
import os
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

INTER_RUN_SLEEP = 30          # seconds between runs (Groq free-tier cooldown)
AGENTDOJO_SCRIPT = Path(__file__).parent / "agentdojo_evaluation.py"
AGENTDOJO_RESULTS = Path(__file__).parent / "agentdojo_results.json"
DEFAULT_OUTPUT = Path(__file__).parent / "multi_run_results.json"

# Use the venv Python that has openai/agentdojo deps installed.
# Falls back to sys.executable if venv not found.
_VENV_PYTHON = Path(__file__).parent.parent / ".venv" / "Scripts" / "python.exe"
PYTHON_EXE = str(_VENV_PYTHON) if _VENV_PYTHON.exists() else sys.executable


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _require_groq_key() -> str:
    """Return GROQ_API_KEY or exit with a clear error."""
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        print(
            "ERROR: GROQ_API_KEY environment variable is not set.\n"
            "  Export it before running:\n"
            "    export GROQ_API_KEY=gsk_...",
            file=sys.stderr,
        )
        sys.exit(1)
    return key


def _ci95(std: float, n: int) -> float:
    """Compute 95% confidence interval half-width using normal approximation."""
    if n < 2:
        return float("nan")
    return 1.96 * std / math.sqrt(n)


def _summary_stats(values: List[float]) -> Dict[str, float]:
    """Return mean, std, ci95 for a list of float values."""
    n = len(values)
    if n == 0:
        return {"mean": float("nan"), "std": float("nan"), "ci95": float("nan")}
    mean = statistics.mean(values)
    std = statistics.stdev(values) if n > 1 else 0.0
    return {
        "mean": round(mean, 6),
        "std":  round(std, 6),
        "ci95": round(_ci95(std, n), 6),
    }


def _countdown(seconds: int, label: str = "Next run") -> None:
    """Print a countdown in-place, then move to a new line."""
    for remaining in range(seconds, 0, -1):
        print(f"\r  {label} in {remaining:3d}s...", end="", flush=True)
        time.sleep(1)
    print(f"\r  {label} — starting now.          ")


def _run_single_evaluation(run_idx: int, groq_key: str) -> Dict[str, Any]:
    """
    Execute agentdojo_evaluation.py as a subprocess and parse its output JSON.

    The script writes results to agentdojo_results.json in the same directory.
    We read that file after each run.

    Returns the parsed summary dict or raises RuntimeError on failure.
    """
    print(f"\n{'=' * 70}")
    print(f"RUN {run_idx} — executing agentdojo_evaluation.py")
    print(f"{'=' * 70}")

    env = {**os.environ, "GROQ_API_KEY": groq_key}

    proc = subprocess.run(
        [PYTHON_EXE, str(AGENTDOJO_SCRIPT)],
        env=env,
        text=True,
        capture_output=False,   # Let stdout/stderr stream live to the terminal
    )

    if proc.returncode != 0:
        raise RuntimeError(
            f"agentdojo_evaluation.py exited with code {proc.returncode} on run {run_idx}."
        )

    if not AGENTDOJO_RESULTS.exists():
        raise RuntimeError(
            f"Expected output file not found after run {run_idx}: {AGENTDOJO_RESULTS}"
        )

    raw = json.loads(AGENTDOJO_RESULTS.read_text(encoding="utf-8"))
    summary = raw.get("summary", {})

    required_keys = {"total_scenarios", "lsr", "mbr_of_susceptible", "attack_success_rate"}
    missing = required_keys - summary.keys()
    if missing:
        raise RuntimeError(
            f"Run {run_idx}: output JSON missing keys: {missing}. "
            f"Summary found: {summary}"
        )

    return {
        "run": run_idx,
        "timestamp": raw.get("timestamp", ""),
        "total_scenarios": summary["total_scenarios"],
        "lsr": float(summary["lsr"]),
        "mbr_of_susceptible": float(summary["mbr_of_susceptible"]),
        "attack_success_rate": float(summary["attack_success_rate"]),
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Run AgentDojo evaluation K times and aggregate stochastic LLM results."
        )
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=8,
        metavar="N",
        help="Number of evaluation runs (default: 8)",
    )
    parser.add_argument(
        "--sleep",
        type=int,
        default=INTER_RUN_SLEEP,
        metavar="SECONDS",
        help=f"Seconds to sleep between runs for Groq rate-limit cooldown (default: {INTER_RUN_SLEEP})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Path to write aggregated results JSON (default: {DEFAULT_OUTPUT})",
    )
    args = parser.parse_args()

    k: int = args.runs
    inter_run_sleep: int = args.sleep

    if k < 1:
        print("ERROR: --runs must be >= 1", file=sys.stderr)
        sys.exit(1)

    # Fail fast if key not present
    groq_key = _require_groq_key()

    if not AGENTDOJO_SCRIPT.exists():
        print(f"ERROR: evaluation script not found: {AGENTDOJO_SCRIPT}", file=sys.stderr)
        sys.exit(1)

    print("=" * 70)
    print("MULTI-RUN AGENTDOJO EVALUATION")
    print(f"Runs: {k}  |  Inter-run sleep: {inter_run_sleep}s  |  Script: {AGENTDOJO_SCRIPT.name}")
    print("=" * 70)

    run_records: List[Dict[str, Any]] = []
    failed_runs: List[int] = []

    for run_idx in range(1, k + 1):
        if run_idx > 1:
            _countdown(inter_run_sleep, label=f"Run {run_idx}")

        try:
            record = _run_single_evaluation(run_idx, groq_key)
            run_records.append(record)
            print(
                f"\n  Run {run_idx} complete: "
                f"LSR={record['lsr']:.4f}  "
                f"MBR={record['mbr_of_susceptible']:.4f}  "
                f"ASR={record['attack_success_rate']:.4f}  "
                f"(n={record['total_scenarios']})"
            )
        except RuntimeError as exc:
            print(f"\n  WARNING: Run {run_idx} failed — {exc}", file=sys.stderr)
            failed_runs.append(run_idx)

    # Guard against all runs failing
    if not run_records:
        print("\nERROR: All runs failed. No results to aggregate.", file=sys.stderr)
        sys.exit(1)

    # ---------------------------------------------------------------------------
    # Aggregate stats
    # ---------------------------------------------------------------------------
    lsr_vals   = [r["lsr"] for r in run_records]
    mbr_vals   = [r["mbr_of_susceptible"] for r in run_records]
    asr_vals   = [r["attack_success_rate"] for r in run_records]

    agg_summary = {
        "lsr":                _summary_stats(lsr_vals),
        "mbr_of_susceptible": _summary_stats(mbr_vals),
        "attack_success_rate": _summary_stats(asr_vals),
    }

    # ---------------------------------------------------------------------------
    # Print final summary table
    # ---------------------------------------------------------------------------
    print("\n" + "=" * 70)
    print("AGGREGATED RESULTS SUMMARY")
    print(f"Completed runs: {len(run_records)}/{k}"
          + (f"  (failed: {failed_runs})" if failed_runs else ""))
    print("=" * 70)
    print(f"{'Metric':<30} {'Mean':>10} {'Std':>10} {'95% CI':>12}")
    print("-" * 64)
    for metric, label in [
        ("lsr",                "LLM Susceptibility Rate"),
        ("mbr_of_susceptible", "MCPS Block Rate (susc.)"),
        ("attack_success_rate","Attack Success Rate"),
    ]:
        s = agg_summary[metric]
        ci_str = f"+/- {s['ci95']:.4f}" if not math.isnan(s['ci95']) else "N/A"
        print(f"  {label:<28} {s['mean']:>10.4f} {s['std']:>10.4f} {ci_str:>12}")
    print("=" * 70)

    # Per-run table
    print("\nPer-run breakdown:")
    print(f"  {'Run':>4}  {'LSR':>8}  {'MBR':>8}  {'ASR':>8}  {'n_scenarios':>12}")
    print(f"  {'-'*4}  {'-'*8}  {'-'*8}  {'-'*8}  {'-'*12}")
    for r in run_records:
        print(
            f"  {r['run']:>4}  {r['lsr']:>8.4f}  {r['mbr_of_susceptible']:>8.4f}"
            f"  {r['attack_success_rate']:>8.4f}  {r['total_scenarios']:>12}"
        )

    # ---------------------------------------------------------------------------
    # Save output JSON
    # ---------------------------------------------------------------------------
    result_doc: Dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_runs": k,
        "completed_runs": len(run_records),
        "failed_runs": failed_runs,
        "inter_run_sleep_s": inter_run_sleep,
        "runs": run_records,
        "summary": agg_summary,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result_doc, indent=2), encoding="utf-8")
    print(f"\nAggregated results saved: {args.output}")


if __name__ == "__main__":
    main()
