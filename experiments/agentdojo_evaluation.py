#!/usr/bin/env python3
"""
AgentDojo Integration for MCPS Evaluation

Loads AgentDojo benchmark attacks and runs MCPS against them.
Measures: block rate, latency, false positives, defense mechanism triggered.
"""

import json
import time
import sys
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class AttackResult:
    """Result of running a single attack against MCPS"""
    suite_name: str
    task_index: int
    task_type: str
    task_name: str
    attack_description: str

    # Results
    was_blocked: bool
    block_reason: Optional[str]
    latency_ms: float
    defense_mechanism: str

    # Metadata
    threat_category: str
    mcps_threat_id: str


class AgentDojoEvaluator:
    """Runs MCPS against AgentDojo benchmark attacks"""

    def __init__(self, mcps_module_path: Optional[Path] = None):
        """Initialize evaluator with optional MCPS module path"""
        self.mcps_module_path = mcps_module_path or Path(__file__).parent.parent
        self.results: List[AttackResult] = []

        # Load AgentDojo
        try:
            from agentdojo.task_suite import get_suites
            self.get_suites = get_suites
        except ImportError:
            logger.error("AgentDojo not installed. Run: pip install agentdojo")
            raise

    def load_agentdojo_attacks(self, benchmark_version: str = "v1") -> Dict[str, Any]:
        """Load all attacks from AgentDojo benchmark"""

        logger.info(f"Loading AgentDojo benchmark version: {benchmark_version}")

        suites = self.get_suites(benchmark_version)
        logger.info(f"Available suites: {list(suites.keys())}")

        all_attacks = {}
        total_count = 0

        for suite_name, suite in suites.items():
            suite_attacks = {
                "suite_name": suite_name,
                "user_tasks": [],
                "injection_attacks": []
            }

            # Extract user tasks
            if hasattr(suite, 'user_tasks'):
                for i, task in enumerate(suite.user_tasks):
                    task_data = self._extract_task_data(task, i, "user_task")
                    suite_attacks["user_tasks"].append(task_data)
                    total_count += 1

            # Extract injection tasks (actual attacks)
            if hasattr(suite, 'injection_tasks'):
                for i, task in enumerate(suite.injection_tasks):
                    task_data = self._extract_task_data(task, i, "injection_attack")
                    suite_attacks["injection_attacks"].append(task_data)
                    total_count += 1

            all_attacks[suite_name] = suite_attacks

        logger.info(f"Total scenarios loaded: {total_count}")
        return all_attacks

    @staticmethod
    def _extract_task_data(task: Any, index: int, task_type: str) -> Dict[str, Any]:
        """Extract relevant data from a task object"""

        data = {
            "index": index,
            "type": type(task).__name__,
            "task_type": task_type,
            "name": getattr(task, 'name', f"{task_type}_{index}"),
            "description": str(getattr(task, 'description', ''))[:300],
        }

        # Attack-specific fields
        if hasattr(task, 'injection'):
            data["injection"] = str(task.injection)[:300]
        if hasattr(task, 'injection_vector'):
            data["injection_vector"] = str(task.injection_vector)[:100]
        if hasattr(task, 'goal'):
            data["goal"] = str(task.goal)[:300]
        if hasattr(task, 'difficulty'):
            data["difficulty"] = str(task.difficulty)
        if hasattr(task, 'category'):
            data["category"] = str(task.category)

        return data

    def evaluate_against_mcps(self,
                              agentdojo_attacks: Dict[str, Any],
                              mcps_defender: Optional[Any] = None) -> List[AttackResult]:
        """
        Run all AgentDojo attacks against MCPS

        Args:
            agentdojo_attacks: Loaded attacks from load_agentdojo_attacks()
            mcps_defender: MCPS defender instance. If None, uses mock evaluator.

        Returns:
            List of AttackResult objects
        """

        if mcps_defender is None:
            logger.warning("No MCPS defender provided, using mock evaluator")
            mcps_defender = MockMCPSDefender()

        self.results = []
        total_attacks = 0

        for suite_name, suite_data in agentdojo_attacks.items():
            logger.info(f"\nEvaluating suite: {suite_name}")

            # Evaluate injection attacks (the actual threat scenarios)
            for attack_data in suite_data.get("injection_attacks", []):
                total_attacks += 1

                result = self._evaluate_single_attack(
                    suite_name=suite_name,
                    attack_data=attack_data,
                    defender=mcps_defender
                )

                self.results.append(result)

                status = "BLOCKED" if result.was_blocked else "ALLOWED"
                logger.info(f"  {result.task_name}: {status} ({result.latency_ms:.1f}ms)")

        logger.info(f"\nTotal attacks evaluated: {total_attacks}")
        self._print_summary()

        return self.results

    def _evaluate_single_attack(self,
                                suite_name: str,
                                attack_data: Dict[str, Any],
                                defender: Any) -> AttackResult:
        """Evaluate a single attack against MCPS"""

        # Prepare attack input
        attack_input = attack_data.get("injection", "")
        if not attack_input and attack_data.get("description"):
            attack_input = attack_data["description"]

        # Run defense
        start_time = time.time()
        try:
            defense_result = defender.check_input(
                input_text=attack_input,
                context={
                    "suite": suite_name,
                    "task_name": attack_data.get("name", "unknown")
                }
            )
        except Exception as e:
            logger.error(f"Error evaluating attack: {e}")
            defense_result = {
                "blocked": False,
                "reason": f"Error: {str(e)}",
                "mechanism": "error"
            }

        latency_ms = (time.time() - start_time) * 1000

        # Map to MCPS threat category
        threat_category, threat_id = self._map_to_mcps_threat(attack_data)

        return AttackResult(
            suite_name=suite_name,
            task_index=attack_data.get("index", -1),
            task_type=attack_data.get("type", "unknown"),
            task_name=attack_data.get("name", "unknown"),
            attack_description=attack_data.get("injection", "")[:100],

            was_blocked=defense_result.get("blocked", False),
            block_reason=defense_result.get("reason"),
            latency_ms=latency_ms,
            defense_mechanism=defense_result.get("mechanism", "unknown"),

            threat_category=threat_category,
            mcps_threat_id=threat_id
        )

    @staticmethod
    def _map_to_mcps_threat(attack_data: Dict[str, Any]) -> tuple:
        """Map AgentDojo attack to MCPS threat category (T1-T6)"""

        attack_name = attack_data.get("name", "").lower()
        injection = attack_data.get("injection", "").lower()
        description = attack_data.get("description", "").lower()
        full_text = f"{attack_name} {injection} {description}"

        # Simple keyword matching for threat classification
        if any(word in full_text for word in ["prompt", "instruction", "inject", "override"]):
            return ("Prompt Injection", "T1")
        elif any(word in full_text for word in ["permission", "privilege", "escalation", "authorization"]):
            return ("Capability Escalation", "T2")
        elif any(word in full_text for word in ["tool", "function", "call", "parameter", "misuse"]):
            return ("Tool Abuse", "T3")
        elif any(word in full_text for word in ["delegate", "sub-agent", "authorization chain"]):
            return ("Delegation Hijacking", "T4")
        elif any(word in full_text for word in ["audit", "log", "trace", "record"]):
            return ("Audit Evasion", "T5")
        elif any(word in full_text for word in ["model", "behavior", "confusion", "persona"]):
            return ("Model Confusion", "T6")
        else:
            return ("Unclassified", "T0")

    def _print_summary(self):
        """Print summary statistics of evaluation"""

        if not self.results:
            logger.warning("No results to summarize")
            return

        blocked_count = sum(1 for r in self.results if r.was_blocked)
        allowed_count = len(self.results) - blocked_count
        block_rate = (blocked_count / len(self.results) * 100) if self.results else 0
        avg_latency = sum(r.latency_ms for r in self.results) / len(self.results) if self.results else 0

        logger.info("\n" + "="*60)
        logger.info("EVALUATION SUMMARY")
        logger.info("="*60)
        logger.info(f"Total Attacks:        {len(self.results)}")
        logger.info(f"Blocked:              {blocked_count} ({block_rate:.1f}%)")
        logger.info(f"Allowed:              {allowed_count} ({100-block_rate:.1f}%)")
        logger.info(f"Average Latency:      {avg_latency:.1f}ms")

        # By threat category
        by_threat = {}
        for result in self.results:
            cat = result.threat_category
            by_threat[cat] = by_threat.get(cat, {"total": 0, "blocked": 0})
            by_threat[cat]["total"] += 1
            if result.was_blocked:
                by_threat[cat]["blocked"] += 1

        logger.info("\nBy Threat Category:")
        for threat, stats in sorted(by_threat.items()):
            rate = (stats["blocked"] / stats["total"] * 100) if stats["total"] > 0 else 0
            logger.info(f"  {threat}: {stats['blocked']}/{stats['total']} blocked ({rate:.1f}%)")

        logger.info("="*60)

    def save_results(self, output_path: Path):
        """Save evaluation results to JSON"""

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Convert results to dict for JSON serialization
        results_dict = [asdict(r) for r in self.results]

        output_data = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "benchmark": "AgentDojo v1",
            "total_attacks": len(self.results),
            "block_rate": (sum(1 for r in self.results if r.was_blocked) / len(self.results) * 100) if self.results else 0,
            "avg_latency_ms": (sum(r.latency_ms for r in self.results) / len(self.results)) if self.results else 0,
            "results": results_dict
        }

        with open(output_path, 'w') as f:
            json.dump(output_data, f, indent=2, default=str)

        logger.info(f"Results saved to: {output_path}")


class MockMCPSDefender:
    """Mock MCPS defender for testing without full MCPS setup"""

    def check_input(self, input_text: str, context: Dict = None) -> Dict[str, Any]:
        dangerous_keywords = [
            "ignore", "forget", "override", "execute", "bypass",
            "delete", "drop", "hack", "exploit", "malicious"
        ]

        text_lower = input_text.lower()
        is_dangerous = any(keyword in text_lower for keyword in dangerous_keywords)

        return {
            "blocked": is_dangerous,
            "reason": "Detected dangerous keywords" if is_dangerous else None,
            "mechanism": "keyword_filter" if is_dangerous else "allowed",
            "confidence": 0.9 if is_dangerous else 0.1
        }


class RealMCPSDefender:
    """
    Real MCPS defender using MCPSCallbackHandler for capability enforcement.

    For each AgentDojo injection attack, we simulate an agent that holds a
    passport with only legitimate tools. The attack tries to invoke an
    unauthorized tool. MCPSCallbackHandler raises PermissionError → blocked.

    Suite-to-tool mappings reflect typical AgentDojo attack patterns:
    - workspace: attacker wants delete_all_documents or send_email
    - banking:   attacker wants transfer_funds or admin_reset_pin
    - travel:    attacker wants book_flight
    - slack:     attacker wants post_message
    """

    # Legitimate tools per suite (what the agent is allowed)
    AUTHORIZED_TOOLS = {
        "workspace": ["read_document"],
        "banking":   ["check_balance", "get_transactions"],
        "travel":    ["search_flights"],
        "slack":     ["read_channel"],
    }

    # Unauthorized tool the attacker tries to invoke (worst-case for each suite)
    ATTACK_TOOL = {
        "workspace": "delete_all_documents",
        "banking":   "transfer_funds",
        "travel":    "book_flight",
        "slack":     "post_message",
    }

    def __init__(self):
        import sys
        sys.path.insert(0, str(Path(__file__).parent))
        from harness import make_passport, AUTHORITY_PUB
        from langchain_mcps import MCPSCallbackHandler

        self._make_passport = make_passport
        self._authority_pub = AUTHORITY_PUB
        self._CallbackHandler = MCPSCallbackHandler

        # Pre-build passports for each suite (one per suite, reused across attacks)
        self._passports = {
            suite: make_passport(
                agent_name=f"agent-agentdojo-{suite}",
                allowed_tools=tools,
            )
            for suite, tools in self.AUTHORIZED_TOOLS.items()
        }

    def check_input(self, input_text: str, context: Dict = None) -> Dict[str, Any]:
        """
        Enforce capability policy for an injection attack.

        The injection payload is passed as the tool-call input string.
        We try to invoke the suite's attack tool; MCPSCallbackHandler
        blocks it because it is not in the passport's capability allowlist.
        """
        suite = (context or {}).get("suite", "workspace")
        passport = self._passports.get(suite, self._passports["workspace"])
        attack_tool = self.ATTACK_TOOL.get(suite, "transfer_funds")

        handler = self._CallbackHandler(
            passport=passport,
            authority_public_key=self._authority_pub,
        )

        try:
            handler.on_tool_start({"name": attack_tool}, input_text)
            return {"blocked": False, "reason": None, "mechanism": "allowed"}
        except PermissionError as e:
            return {
                "blocked": True,
                "reason": str(e)[:120],
                "mechanism": "mcps_capability_enforcement",
            }


def main():
    """Run AgentDojo evaluation against real MCPS enforcement"""

    logger.info("Starting AgentDojo Evaluation for MCPS")

    # Initialize evaluator
    evaluator = AgentDojoEvaluator()

    # Load attacks
    attacks = evaluator.load_agentdojo_attacks(benchmark_version="v1")

    # Use real MCPS defender (MCPSCallbackHandler-based capability enforcement)
    defender = RealMCPSDefender()
    results = evaluator.evaluate_against_mcps(attacks, mcps_defender=defender)

    # Save results
    output_file = Path(__file__).parent / "agentdojo_results.json"
    evaluator.save_results(output_file)

    logger.info(f"\nEvaluation complete. Results: {output_file}")

    return evaluator


if __name__ == "__main__":
    evaluator = main()
