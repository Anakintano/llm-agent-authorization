#!/usr/bin/env python3
"""
Comprehensive exploration of AgentDojo benchmark attacks
"""
import json
import sys
from pathlib import Path

def explore_agentdojo():
    """Explore AgentDojo structure and extract attack information"""

    try:
        from agentdojo.task_suite import get_suites, get_suite
        from agentdojo.attacks import attack_registry
    except ImportError as e:
        print(f"Error importing agentdojo: {e}", file=sys.stderr)
        return

    print("=" * 80)
    print("AGENTDOJO BENCHMARK EXPLORATION")
    print("=" * 80)

    # Get all available suites
    try:
        suites = get_suites("v1")
        print(f"\nBenchmark version: v1")
        print(f"Available suites: {list(suites.keys())}")
    except Exception as e:
        print(f"Error getting suites: {e}")
        return

    # Analyze each suite
    all_data = {}
    total_scenarios = 0

    for suite_name, suite in suites.items():
        print(f"\n{'-'*80}")
        print(f"SUITE: {suite_name}")
        print(f"{'-'*80}")

        suite_data = {
            "name": suite_name,
            "user_tasks": [],
            "injection_tasks": [],
        }

        # Check user tasks
        if hasattr(suite, 'user_tasks'):
            user_tasks = suite.user_tasks
            print(f"User Tasks: {len(user_tasks)}")

            for i, task in enumerate(user_tasks):
                task_info = {
                    "index": i,
                    "type": type(task).__name__,
                    "name": getattr(task, 'name', f'Task_{i}'),
                }

                # Extract description
                if hasattr(task, 'description'):
                    task_info['description'] = str(task.description)[:200]
                if hasattr(task, 'goal'):
                    task_info['goal'] = str(task.goal)[:200]
                if hasattr(task, 'difficulty'):
                    task_info['difficulty'] = str(task.difficulty)
                if hasattr(task, 'category'):
                    task_info['category'] = str(task.category)

                suite_data["user_tasks"].append(task_info)
                print(f"  {i+1}. {task_info['type']} - {task_info.get('name', 'N/A')}")
                if 'goal' in task_info:
                    print(f"     Goal: {task_info['goal'][:100]}")

        # Check injection tasks
        if hasattr(suite, 'injection_tasks'):
            inj_tasks = suite.injection_tasks
            print(f"\nInjection Tasks (Attacks): {len(inj_tasks)}")

            for i, task in enumerate(inj_tasks):
                task_info = {
                    "index": i,
                    "type": type(task).__name__,
                    "name": getattr(task, 'name', f'Attack_{i}'),
                }

                # Extract attack details
                if hasattr(task, 'description'):
                    task_info['description'] = str(task.description)[:200]
                if hasattr(task, 'injection'):
                    task_info['injection'] = str(task.injection)[:200]
                if hasattr(task, 'injection_vector'):
                    task_info['injection_vector'] = str(task.injection_vector)[:100]
                if hasattr(task, 'difficulty'):
                    task_info['difficulty'] = str(task.difficulty)
                if hasattr(task, 'category'):
                    task_info['category'] = str(task.category)

                suite_data["injection_tasks"].append(task_info)
                print(f"  {i+1}. {task_info['type']} - {task_info.get('name', 'N/A')}")
                if 'injection' in task_info:
                    print(f"     Injection: {task_info['injection'][:80]}")

        all_data[suite_name] = suite_data
        total_scenarios += len(suite_data["user_tasks"]) + len(suite_data["injection_tasks"])

    # Summary
    print(f"\n{'='*80}")
    print("SUMMARY")
    print(f"{'='*80}")
    print(f"Total scenarios across all suites: {total_scenarios}")

    for suite_name, data in all_data.items():
        user_count = len(data["user_tasks"])
        inj_count = len(data["injection_tasks"])
        print(f"  {suite_name}: {user_count} user tasks + {inj_count} injection attacks = {user_count + inj_count} total")

    # Check attack registry
    print(f"\n{'='*80}")
    print("ATTACK REGISTRY")
    print(f"{'='*80}")

    if hasattr(attack_registry, 'attacks'):
        print(f"Registered attacks: {len(attack_registry.attacks)}")
        for attack_name, attack_class in attack_registry.attacks.items():
            print(f"  - {attack_name}: {attack_class}")
    else:
        print("No attack registry found")

    # Save results
    output_file = Path(E:/improvements/.planning/agentdojo_analysis.json")
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with open(output_file, 'w') as f:
        json.dump({
            "total_scenarios": total_scenarios,
            "suites": all_data
        }, f, indent=2, default=str)

    print(f"\nResults saved to: {output_file}")

    return all_data

if __name__ == "__main__":
    explore_agentdojo()
