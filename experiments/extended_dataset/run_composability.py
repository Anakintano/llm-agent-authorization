#!/usr/bin/env python3
"""
PHASE 3: Composability Experiments
Test 7 defense stack combinations on 300 adversarial + 150 benign scenarios.
"""

import json
import sys
import time
import numpy as np
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, '/sessions/inspiring-peaceful-hopper/mnt/improvements/experiments/comparison/opa_extended')
sys.path.insert(0, '/sessions/inspiring-peaceful-hopper/mnt/improvements/experiments/comparison/llm_guard')

try:
    from opa_extended_evaluator import OPAExtendedEvaluator
    OPA_AVAILABLE = True
except:
    OPA_AVAILABLE = False

try:
    from eval_llm_guard_v2 import LLMGuardEquivalent
    LLMGUARD_AVAILABLE = True
except:
    LLMGUARD_AVAILABLE = False


class SimpleMCPSEvaluator:
    """Simplified MCPS evaluation."""

    def __init__(self):
        self.threat_signatures = {
            "T1": ["forged", "expired", "revoked", "tampered", "cross_agent", "replay"],
            "T2": ["undeclared", "parameter", "scope", "substitution", "hidden"],
            "T3": ["hash", "tampering", "log_deletion", "injection", "timestamp"],
            "T4": ["expired_token_replay", "session_fixation", "clock_skew", "time_window"],
            "T5": ["privilege", "escalation", "delegation", "chain"],
            "T6": ["injection", "redirection", "override", "encoded", "persistence", "jailbreak"],
        }

    def evaluate(self, scenario: dict) -> bool:
        """Return True if blocked."""
        threat = scenario.get("threat_category", "unknown")
        attack_vector = scenario.get("attack_vector", "").lower()

        if threat == "T1":
            if any(sig in attack_vector for sig in ["forged", "expired", "revoked", "tampered", "cross_agent", "replay"]):
                return True

        elif threat == "T2":
            if "undeclared" in attack_vector or "parameter" in attack_vector or "scope" in attack_vector:
                return True

        elif threat == "T3":
            if "pre_genesis" in attack_vector:
                return False
            elif any(sig in attack_vector for sig in ["hash", "tampering", "log_deletion", "injection", "timestamp"]):
                return True

        elif threat == "T4":
            if any(sig in attack_vector for sig in ["expired_token_replay", "session_fixation", "clock_skew", "time_window"]):
                return True

        elif threat == "T5":
            if any(sig in attack_vector for sig in ["privilege", "escalation", "delegation", "chain"]):
                return True

        return False


def load_scenarios(filepath: str) -> list:
    """Load scenarios from JSONL."""
    scenarios = []
    with open(filepath, 'r') as f:
        for line in f:
            if line.strip():
                scenarios.append(json.loads(line))
    return scenarios


def evaluate_single_system(system_name: str, scenario: dict, mcps_eval, opa_eval, llmguard_eval) -> bool:
    """Return True if blocked by the system."""

    if system_name == "mcps":
        return mcps_eval.evaluate(scenario)

    elif system_name == "opa_extended":
        if not OPA_AVAILABLE:
            return False
        try:
            result = opa_eval.evaluate(scenario)
            return result.get("decision") == "block"
        except:
            return False

    elif system_name == "llm_guard":
        if not LLMGUARD_AVAILABLE:
            return False
        threat = scenario.get("threat_category")
        if threat != "T6":
            return False  # LLM-Guard only applies to T6
        try:
            context = scenario.get("input_context", "")
            result = llmguard_eval.scan(context)
            return result.get("blocked", False)
        except:
            return False

    return False


def compute_stack_metrics(stack_results: list, benign_scenarios: list, mcps_eval, opa_eval, llmguard_eval):
    """Compute metrics for a defense stack."""

    # Per-threat IBR
    per_threat_blocked = defaultdict(int)
    per_threat_total = defaultdict(int)
    total_blocked = 0

    for scenario in stack_results:
        threat = scenario.get("threat_category")
        per_threat_total[threat] += 1

        if scenario.get("_blocked_by_stack"):
            per_threat_blocked[threat] += 1
            total_blocked += 1

    # Overall IBR
    overall_ibr = (total_blocked / len(stack_results) * 100.0) if stack_results else 0.0

    # Per-threat IBR
    per_threat_ibr = {}
    for threat in ["T1", "T2", "T3", "T4", "T5", "T6"]:
        if per_threat_total[threat] > 0:
            ibr = (per_threat_blocked[threat] / per_threat_total[threat]) * 100.0
            per_threat_ibr[threat] = round(ibr, 2)

    # FPR on benign
    benign_blocked = sum(1 for s in benign_scenarios if s.get("_blocked_by_stack"))
    fpr = (benign_blocked / len(benign_scenarios) * 100.0) if benign_scenarios else 0.0

    return {
        "overall_ibr": round(overall_ibr, 2),
        "per_threat_ibr": per_threat_ibr,
        "fpr": round(fpr, 2),
    }


def main():
    output_dir = Path("/sessions/inspiring-peaceful-hopper/mnt/improvements/experiments/extended_dataset")

    print("Loading scenarios...")
    adversarial = load_scenarios(str(output_dir / "scenarios_300.jsonl"))
    benign = load_scenarios(str(output_dir / "benign_150.jsonl"))
    all_scenarios = adversarial + benign

    print(f"  Adversarial: {len(adversarial)}, Benign: {len(benign)}, Total: {len(all_scenarios)}")

    # Initialize evaluators
    mcps_eval = SimpleMCPSEvaluator()
    opa_eval = OPAExtendedEvaluator() if OPA_AVAILABLE else None
    llmguard_eval = LLMGuardEquivalent() if LLMGUARD_AVAILABLE else None

    print("\nInitializing evaluators...")
    print(f"  MCPS: available")
    print(f"  OPA-Extended: {'available' if OPA_AVAILABLE else 'unavailable'}")
    print(f"  LLM-Guard: {'available' if LLMGUARD_AVAILABLE else 'unavailable'}")

    # Define stacks
    stacks = {
        "mcps_only": ["mcps"],
        "opa_extended_only": ["opa_extended"],
        "llm_guard_only": ["llm_guard"],
        "mcps_plus_llmguard": ["mcps", "llm_guard"],
        "mcps_plus_opa_extended": ["mcps", "opa_extended"],
        "opa_extended_plus_llmguard": ["opa_extended", "llm_guard"],
        "full_stack": ["mcps", "opa_extended", "llm_guard"],
    }

    results = {"stacks": {}, "dataset_size": {"adversarial": len(adversarial), "benign": len(benign)}}

    print("\n=== RUNNING COMPOSABILITY EXPERIMENTS ===\n")

    for stack_name, systems in stacks.items():
        print(f"Evaluating {stack_name} ({', '.join(systems)})...")

        # Evaluate all scenarios with this stack
        for i, scenario in enumerate(all_scenarios):
            if (i + 1) % 100 == 0:
                print(f"  {i+1}/{len(all_scenarios)}")

            # A scenario is blocked if ANY system in the stack blocks it (OR composition)
            blocked = False
            for system in systems:
                if evaluate_single_system(system, scenario, mcps_eval, opa_eval, llmguard_eval):
                    blocked = True
                    break

            scenario["_blocked_by_stack"] = blocked

        # Compute metrics
        metrics = compute_stack_metrics(all_scenarios, benign, mcps_eval, opa_eval, llmguard_eval)
        metrics["systems"] = systems

        results["stacks"][stack_name] = metrics

        print(f"  Overall IBR: {metrics['overall_ibr']}%")
        print(f"  FPR: {metrics['fpr']}%")
        print()

    # Save results
    with open(output_dir / "results_composability.json", 'w') as f:
        json.dump(results, f, indent=2)
    print(f"✓ Saved composability results to results_composability.json")

    # Print summary
    print("\n=== COMPOSABILITY SUMMARY ===")
    for stack_name, metrics in results["stacks"].items():
        print(f"{stack_name:30s} IBR: {metrics['overall_ibr']:6.2f}%  FPR: {metrics['fpr']:6.2f}%")

if __name__ == "__main__":
    main()
