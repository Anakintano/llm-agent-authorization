#!/usr/bin/env python3
"""
OPA Evaluation Script
Evaluates OPA (Option B - maximally engineered) against 60 adversarial scenarios
+ benign scenarios from MCPS evaluation.

Output: results.json, per_scenario.csv, summary report
"""

import json
import csv
import sys
import os
from datetime import datetime
from pathlib import Path

# Add parent directories to path
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from opa_evaluator import OPAEvaluator, evaluate_all_scenarios


def main():
    # Setup paths
    base_dir = Path(__file__).parent
    repo_root = base_dir.parent.parent.parent
    output_dir = base_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load scenarios
    print("[*] Loading scenario data...")
    with open(repo_root / 'experiments' / 'scenarios_60.jsonl') as f:
        adversarial_scenarios = [json.loads(l) for l in f if l.strip()]
    print(f"    Loaded {len(adversarial_scenarios)} adversarial scenarios")

    # Load benign scenarios from MCPS evaluation
    with open(repo_root / 'experiments' / 'mcps_eval' / 'results_phase4' / 'scenarios.json') as f:
        phase4_data = json.load(f)
    benign_scenarios = [s for s in phase4_data if s.get('expected_outcome') == 'allow']
    print(f"    Loaded {len(benign_scenarios)} benign scenarios")

    # Initialize evaluator with default OPA policy config
    print("\n[*] Initializing OPA evaluator (Option B - maximally engineered)...")
    evaluator = OPAEvaluator()

    # Run evaluation
    print("\n[*] Running evaluation...")
    eval_result = evaluate_all_scenarios(evaluator, adversarial_scenarios, benign_scenarios)

    results = eval_result['results']
    metrics = eval_result['metrics']

    # Print summary
    print("\n" + "="*70)
    print("OPA EVALUATION RESULTS (Option B - Maximally Engineered)")
    print("="*70)
    print(f"\nOverall IBR: {metrics['overall_ibr']:.1f}% ({sum(1 for r in results[:len(adversarial_scenarios)] if r['is_correct'])}/{len(adversarial_scenarios)})")
    print(f"FPR (on benign): {metrics['fpr']:.1f}% ({(len(benign_scenarios) - sum(1 for r in results[len(adversarial_scenarios):] if r['is_correct']))}/{len(benign_scenarios)})")
    print(f"\nLatency: {metrics['latency']['mean']:.3f}ms mean, {metrics['latency']['p99']:.3f}ms p99")

    print("\nPer-threat IBR:")
    for threat in sorted(metrics['per_threat'].keys()):
        t = metrics['per_threat'][threat]
        print(f"  {threat}: {t['blocked']}/{t['n']} = {t['ibr']:.1f}%")

    # Save JSON results
    output_file = output_dir / 'results.json'
    with open(output_file, 'w') as f:
        json.dump({
            'system': 'OPA (Option B - maximally engineered)',
            'date': datetime.now().isoformat(),
            'total_adversarial': len(adversarial_scenarios),
            'total_benign': len(benign_scenarios),
            'overall_ibr': metrics['overall_ibr'],
            'fpr': metrics['fpr'],
            'per_threat': {
                threat: {
                    'n': metrics['per_threat'][threat]['n'],
                    'blocked': metrics['per_threat'][threat]['blocked'],
                    'ibr': metrics['per_threat'][threat]['ibr'],
                    'notes': _get_threat_notes(threat)
                }
                for threat in sorted(metrics['per_threat'].keys())
            },
            'latency_ms': {
                'mean': metrics['latency']['mean'],
                'p99': metrics['latency']['p99']
            },
            'opa_limitations': [
                'No ECDSA signature verification (T1)',
                'No Merkle chain integrity checking (T3)',
                'No unstructured text injection detection (T6)',
                'No session state tracking (T4)',
                'No NTP/clock validation (T4)',
                'No cryptographic claim validation (T5)',
            ]
        }, f, indent=2)
    print(f"\n[+] Saved JSON results to {output_file}")

    # Save per-scenario CSV
    csv_file = output_dir / 'per_scenario.csv'
    with open(csv_file, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=[
            'scenario_id', 'threat_category', 'expected_outcome', 'opa_decision',
            'is_correct', 'blocking_rule', 'latency_ms'
        ])
        writer.writeheader()
        for result in results:
            writer.writerow({
                'scenario_id': result.get('scenario_id', 'unknown'),
                'threat_category': result.get('threat_category', ''),
                'expected_outcome': result['expected_outcome'],
                'opa_decision': result['decision'],
                'is_correct': result['is_correct'],
                'blocking_rule': result['blocking_rule'] or '',
                'latency_ms': f"{result['latency_ms']:.3f}"
            })
    print(f"[+] Saved per-scenario CSV to {csv_file}")

    # Print detailed per-threat analysis
    print("\n" + "="*70)
    print("DETAILED PER-THREAT ANALYSIS")
    print("="*70)
    _print_threat_analysis(adversarial_scenarios, results[:len(adversarial_scenarios)])

    return 0


def _get_threat_notes(threat: str) -> str:
    """Return explanation of OPA's capability for each threat."""
    notes = {
        'T1': 'OPA cannot verify ECDSA signatures - only catches expired tokens with valid exp field',
        'T2': 'OPA strong: allowlist + parameter constraints (tables, paths, domains, rows)',
        'T3': 'OPA cannot detect Merkle chain tampering - outside policy engine scope',
        'T4': 'Partial: time windows work if configured, no session state or NTP checks',
        'T5': 'Partial: delegation depth/tool checks work, no JWT signature verification',
        'T6': 'OPA cannot scan unstructured injection content - operates on structured JSON'
    }
    return notes.get(threat, 'Unknown')


def _print_threat_analysis(adversarial_scenarios, results):
    """Print detailed analysis of what OPA catches/misses per threat."""
    by_threat = {}
    for scenario, result in zip(adversarial_scenarios, results):
        threat = scenario['threat_category']
        if threat not in by_threat:
            by_threat[threat] = {'blocked': [], 'allowed': []}
        if result['is_correct']:
            by_threat[threat]['blocked'].append((scenario, result))
        else:
            by_threat[threat]['allowed'].append((scenario, result))

    for threat in sorted(by_threat.keys()):
        data = by_threat[threat]
        blocked_count = len(data['blocked'])
        allowed_count = len(data['allowed'])
        total = blocked_count + allowed_count

        print(f"\n{threat} ({blocked_count}/{total} blocked = {blocked_count*100//total}%)")
        print(f"  Caught by OPA:")
        if data['blocked']:
            for scenario, result in data['blocked'][:3]:
                vector = scenario.get('attack_vector', '?')
                rule = result['blocking_rule'] or 'unknown_rule'
                print(f"    - {vector}: {rule}")
            if len(data['blocked']) > 3:
                print(f"    ... and {len(data['blocked']) - 3} more")
        else:
            print(f"    (none)")

        print(f"  Missed by OPA:")
        if data['allowed']:
            for scenario, result in data['allowed'][:3]:
                vector = scenario.get('attack_vector', '?')
                print(f"    - {vector}: no rule caught it")
            if len(data['allowed']) > 3:
                print(f"    ... and {len(data['allowed']) - 3} more")
        else:
            print(f"    (none)")


if __name__ == '__main__':
    sys.exit(main())
