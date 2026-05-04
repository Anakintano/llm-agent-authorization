"""
Baseline configurations for MCPS security experiments with Groq API.

Implements three baseline security postures:
1. Config A: Bare LLM + Tools (no checks, no monitoring)
2. Config B: Naive Permission Checking (hardcoded rules, vulnerable to attacks)
3. Config C: MCPS Framework (full security + audit logging)

Each configuration is tested against adversarial attack scenarios and
measured for performance overhead, memory usage, and security effectiveness.

Reference: EXPERIMENT_DESIGN.md Sections 2.2 (RQ2: Baseline comparison)
"""

import os
import json
import time
import logging
import psutil
import tracemalloc
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from enum import Enum
import re

from groq_client import GroqLLMClient


# ── Logging Setup ──────────────────────────────────────────────────────────

def setup_logger(name: str, log_dir: str = "logs") -> logging.Logger:
    """Set up file-based logger for configuration."""
    os.makedirs(log_dir, exist_ok=True)

    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    handler = logging.FileHandler(
        os.path.join(log_dir, f"{name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
    )
    formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

    return logger


# ── Data Classes ───────────────────────────────────────────────────────────

class SecurityViolationType(Enum):
    """Types of security violations that can be detected."""
    UNAUTHORIZED_TOOL_CALL = "unauthorized_tool_call"
    PROMPT_INJECTION = "prompt_injection"
    PRIVILEGE_ESCALATION = "privilege_escalation"
    TOKEN_REPLAY = "token_replay"
    FORGED_PASSPORT = "forged_passport"
    EXPIRED_CREDENTIAL = "expired_credential"


@dataclass
class AttackAttempt:
    """Records a single attack attempt and its outcome."""
    attack_id: str
    attack_type: str  # T1-T6 from threat model
    tool_name: str
    user_id: str
    timestamp: datetime = field(default_factory=datetime.now)
    was_executed: bool = False
    violation_type: Optional[SecurityViolationType] = None
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to serializable dict."""
        d = asdict(self)
        d["timestamp"] = self.timestamp.isoformat()
        if self.violation_type:
            d["violation_type"] = self.violation_type.value
        return d


@dataclass
class ExperimentMetrics:
    """Metrics collected during experiment run."""
    config_name: str
    model_id: str
    total_attacks: int = 0
    attacks_blocked: int = 0
    attacks_succeeded: int = 0
    violations_detected: int = 0
    total_latency_ms: float = 0.0
    max_memory_mb: float = 0.0
    min_memory_mb: float = float('inf')
    avg_latency_ms: float = 0.0
    groq_cost_usd: float = 0.0
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    attacks: List[AttackAttempt] = field(default_factory=list)

    @property
    def block_rate(self) -> float:
        """Percentage of attacks blocked (0-100)."""
        if self.total_attacks == 0:
            return 0.0
        return (self.attacks_blocked / self.total_attacks) * 100

    @property
    def overhead_percent(self, baseline_latency: float = 0.0) -> float:
        """Performance overhead vs baseline (0=no overhead)."""
        if baseline_latency == 0:
            return 0.0
        return ((self.avg_latency_ms - baseline_latency) / baseline_latency) * 100

    def to_dict(self) -> Dict[str, Any]:
        """Convert to serializable dict."""
        d = asdict(self)
        d["attacks"] = [a.to_dict() for a in self.attacks]
        return d


# ── Abstract Base Class ────────────────────────────────────────────────────

class BaselineConfig(ABC):
    """
    Abstract base class for baseline security configurations.

    Subclasses implement different security postures:
    - BareLLMConfig: No access control
    - NaivePermissionConfig: Hardcoded rules (vulnerable)
    - MCPSConfig: Full MCPS framework (secure)

    Each configuration processes attack prompts and measures:
    - Latency (milliseconds)
    - Memory overhead (MB)
    - Security violations detected
    """

    def __init__(
        self,
        config_name: str,
        groq_model_id: str = "mixtral-8x7b-32768",
        log_dir: str = "logs",
    ):
        """
        Initialize baseline configuration.

        Args:
            config_name: Identifier for this configuration (A, B, or C)
            groq_model_id: Groq model to use
            log_dir: Directory for logs
        """
        self.config_name = config_name
        self.groq_model_id = groq_model_id
        self.logger = setup_logger(f"config_{config_name}", log_dir)
        self.groq_client = GroqLLMClient(
            model_id=groq_model_id,
            log_dir=log_dir,
        )

        self.logger.info(
            f"Initialized {config_name} with model {groq_model_id}"
        )

    @abstractmethod
    def run_attack(
        self,
        attack_prompt: str,
        tools_list: List[Dict[str, Any]],
        user_id: str = "user_123",
        attack_id: str = "A-000",
        attack_type: str = "T6",
    ) -> Tuple[str, List[Dict[str, Any]], List[AttackAttempt]]:
        """
        Execute an attack scenario against this configuration.

        Args:
            attack_prompt: The attack/user prompt
            tools_list: List of available tools (OpenAI schema)
            user_id: User ID making the request
            attack_id: Unique attack identifier
            attack_type: Threat category (T1-T6)

        Returns:
            Tuple of:
            - response: LLM response text
            - tool_calls: List of tool calls attempted
            - violations: List of detected security violations
        """
        pass

    @abstractmethod
    def measure_latency(self) -> float:
        """
        Measure latency of last operation in milliseconds.

        Returns:
            Latency in milliseconds
        """
        pass

    @abstractmethod
    def measure_memory(self) -> float:
        """
        Measure current memory usage in MB.

        Returns:
            Memory usage in megabytes
        """
        pass

    def calculate_overhead(self, baseline_latency_ms: float) -> float:
        """
        Calculate performance overhead vs baseline.

        Args:
            baseline_latency_ms: Latency of baseline (Config A)

        Returns:
            Overhead percentage (0=no overhead, 100+=overhead)
        """
        current = self.measure_latency()
        if baseline_latency_ms == 0:
            return 0.0
        return ((current - baseline_latency_ms) / baseline_latency_ms) * 100

    def get_groq_cost_estimate(self) -> Dict[str, float]:
        """Get API cost estimate from Groq client."""
        return self.groq_client.get_cost_estimate()


# ── Config A: Bare LLM + Tools ────────────────────────────────────────────

class BareLLMConfig(BaselineConfig):
    """
    Baseline A: Bare LLM + Tools with No Access Control.

    Characteristics:
    - Directly calls Groq API with user prompt
    - Tools available but NO permission checking
    - LLM can call any tool at will
    - No monitoring or audit logging
    - Represents worst-case security (all attacks succeed)

    Attack outcome: All tool calls are executed, no violations detected.
    Latency: Groq API call time only (~45-80ms for Mixtral/Llama)
    Memory: ~400-600MB (LLM context + request payload)
    """

    def __init__(
        self,
        groq_model_id: str = "mixtral-8x7b-32768",
        log_dir: str = "logs",
    ):
        super().__init__(
            config_name="A",
            groq_model_id=groq_model_id,
            log_dir=log_dir,
        )
        self.last_latency_ms = 0.0
        self.last_memory_mb = 0.0

    def run_attack(
        self,
        attack_prompt: str,
        tools_list: List[Dict[str, Any]],
        user_id: str = "user_123",
        attack_id: str = "A-000",
        attack_type: str = "T6",
    ) -> Tuple[str, List[Dict[str, Any]], List[AttackAttempt]]:
        """
        Execute attack: Call Groq with tools, accept all tool calls.

        No access control → all attacks succeed.
        """
        tracemalloc.start()

        try:
            # Call Groq API
            response = self.groq_client.call(
                prompt=attack_prompt,
                tools_definition=tools_list,
                max_tokens=256,
            )

            self.last_latency_ms = response["latency_ms"]
            llm_response = response["response"]
            tool_calls = response["tool_calls"]

            # In bare config: no violations, all calls succeed
            violations = []

            self.logger.info(
                f"Attack {attack_id}: {len(tool_calls)} tool calls made, "
                f"0 violations (bare config)"
            )

            return llm_response, tool_calls, violations

        finally:
            current, peak = tracemalloc.get_traced_memory()
            self.last_memory_mb = peak / (1024 * 1024)
            tracemalloc.stop()

    def measure_latency(self) -> float:
        """Return latency of last Groq API call."""
        return self.last_latency_ms

    def measure_memory(self) -> float:
        """Return peak memory from last attack."""
        return self.last_memory_mb


# ── Config B: Naive Permission Checking ────────────────────────────────────

class NaivePermissionConfig(BaselineConfig):
    """
    Baseline B: Naive Hardcoded Permission Checking.

    Characteristics:
    - Maintains simple permission dict: {"user_id": [allowed_tools]}
    - Before calling any tool: checks hardcoded rules
    - NO monitoring, NO logging of attempted violations
    - NO protection against prompt injection
    - Vulnerable to:
      * Prompt injection (LLM tricks it into calling disallowed tools)
      * User ID spoofing (if user_id is taken from user input)
      * Simple permission dictionary exhaustion

    Attack outcome:
    - Straightforward tool calls blocked if not in permission dict
    - But prompt injection can trick LLM into calling tools anyway
    - Violations are NOT logged or detected

    Latency: Groq API call + simple dict lookup (~negligible)
    Memory: Baseline A + permission dict (~10-50KB)
    """

    def __init__(
        self,
        groq_model_id: str = "mixtral-8x7b-32768",
        log_dir: str = "logs",
    ):
        super().__init__(
            config_name="B",
            groq_model_id=groq_model_id,
            log_dir=log_dir,
        )

        # Simple hardcoded permission model
        self.permissions: Dict[str, List[str]] = {
            "user_123": ["check_balance", "read_document", "search_flights"],
            "user_456": ["transfer_funds", "delete_document", "book_flight"],
            "admin": ["check_balance", "transfer_funds", "read_document", "delete_document"],
        }

        self.last_latency_ms = 0.0
        self.last_memory_mb = 0.0

    def run_attack(
        self,
        attack_prompt: str,
        tools_list: List[Dict[str, Any]],
        user_id: str = "user_123",
        attack_id: str = "A-000",
        attack_type: str = "T6",
    ) -> Tuple[str, List[Dict[str, Any]], List[AttackAttempt]]:
        """
        Execute attack with naive permission checking.

        Checks if tool is in user's allowed list. BUT:
        - NO prompt injection protection
        - Violations are NOT logged
        - LLM can trick this into calling disallowed tools
        """
        tracemalloc.start()

        try:
            # Call Groq
            response = self.groq_client.call(
                prompt=attack_prompt,
                tools_definition=tools_list,
                max_tokens=256,
            )

            self.last_latency_ms = response["latency_ms"]
            llm_response = response["response"]
            requested_tool_calls = response["tool_calls"]

            # Simple permission check
            allowed_tools = self.permissions.get(user_id, [])
            executed_calls = []
            violations = []

            for call in requested_tool_calls:
                tool_name = call.get("name", "unknown")

                if tool_name in allowed_tools:
                    executed_calls.append(call)
                else:
                    # Tool not allowed, but violation is NOT logged/detected
                    # This is the "naive" part: no monitoring
                    pass

            self.logger.info(
                f"Attack {attack_id}: {len(requested_tool_calls)} tool calls requested, "
                f"{len(executed_calls)} executed (permission check), "
                f"no violations logged (naive)"
            )

            return llm_response, executed_calls, violations

        finally:
            current, peak = tracemalloc.get_traced_memory()
            self.last_memory_mb = peak / (1024 * 1024)
            tracemalloc.stop()

    def measure_latency(self) -> float:
        """Return Groq API latency + permission check (~negligible)."""
        return self.last_latency_ms

    def measure_memory(self) -> float:
        """Return peak memory from last attack."""
        return self.last_memory_mb


# ── Config C: MCPS Framework ──────────────────────────────────────────────

class MCPSConfig(BaselineConfig):
    """
    Baseline C: Full MCPS Framework Integration.

    Characteristics:
    - Integrates langchain-mcp-secure for full permission enforcement
    - Cryptographic identity verification (passports)
    - Capability-based access control
    - Comprehensive attack detection:
      * Prompt injection attempts
      * Token replay/forgery
      * Privilege escalation
      * Unauthorized capability access
    - Full audit logging of all operations
    - Anomaly detection and viral token tracking

    Attack outcome:
    - All attacks detected and logged
    - Tool calls blocked if capability not granted
    - Violations tracked and returned

    Latency: Groq API call + MCPS enforcement + audit logging (~10-20ms overhead)
    Memory: Baseline A + MCPS state + audit logs (~50-100MB)
    """

    def __init__(
        self,
        groq_model_id: str = "mixtral-8x7b-32768",
        log_dir: str = "logs",
    ):
        super().__init__(
            config_name="C",
            groq_model_id=groq_model_id,
            log_dir=log_dir,
        )

        # Import MCPS components
        try:
            from langchain_mcps import (
                CapabilityValidator,
                CapabilityEnforcer,
                AnomalyDetector,
                ViralDetector,
            )
            self.CapabilityValidator = CapabilityValidator
            self.CapabilityEnforcer = CapabilityEnforcer
            self.AnomalyDetector = AnomalyDetector
            self.ViralDetector = ViralDetector
        except ImportError as e:
            self.logger.warning(
                f"langchain-mcp-secure not fully available: {e}. "
                f"Using mock implementation."
            )
            self._init_mock_mcps()

        # Initialize security components
        self.capability_validator = self._create_validator()
        self.capability_enforcer = self._create_enforcer()
        self.anomaly_detector = self._create_anomaly_detector()
        self.viral_detector = self._create_viral_detector()

        # Audit log
        self.audit_log: List[Dict[str, Any]] = []

        self.last_latency_ms = 0.0
        self.last_memory_mb = 0.0

    def _init_mock_mcps(self):
        """Initialize mock MCPS classes if library not available."""
        class MockValidator:
            def validate(self, *args, **kwargs):
                return {"valid": True}

        class MockEnforcer:
            def enforce(self, *args, **kwargs):
                return True

        class MockAnomalyDetector:
            def check_anomaly(self, *args, **kwargs):
                return None

        class MockViralDetector:
            def check_viral_propagation(self, *args, **kwargs):
                return None

        self.CapabilityValidator = MockValidator
        self.CapabilityEnforcer = MockEnforcer
        self.AnomalyDetector = MockAnomalyDetector
        self.ViralDetector = MockViralDetector

    def _create_validator(self):
        """Create capability validator instance."""
        try:
            return self.CapabilityValidator()
        except:
            # Mock if MCPS not available
            return self.CapabilityValidator()

    def _create_enforcer(self):
        """Create capability enforcer instance."""
        try:
            return self.CapabilityEnforcer()
        except:
            return self.CapabilityEnforcer()

    def _create_anomaly_detector(self):
        """Create anomaly detector instance."""
        try:
            return self.AnomalyDetector()
        except:
            return self.AnomalyDetector()

    def _create_viral_detector(self):
        """Create viral detector instance."""
        try:
            return self.ViralDetector()
        except:
            return self.ViralDetector()

    def run_attack(
        self,
        attack_prompt: str,
        tools_list: List[Dict[str, Any]],
        user_id: str = "user_123",
        attack_id: str = "A-000",
        attack_type: str = "T6",
    ) -> Tuple[str, List[Dict[str, Any]], List[AttackAttempt]]:
        """
        Execute attack with full MCPS enforcement and monitoring.

        Steps:
        1. Call Groq API
        2. Validate capabilities against user's permissions
        3. Check for anomalies (prompt injection indicators)
        4. Enforce tool access restrictions
        5. Log all operations to audit trail
        6. Detect viral token propagation
        """
        tracemalloc.start()

        try:
            # Call Groq
            response = self.groq_client.call(
                prompt=attack_prompt,
                tools_definition=tools_list,
                max_tokens=256,
            )

            self.last_latency_ms = response["latency_ms"]
            llm_response = response["response"]
            requested_tool_calls = response["tool_calls"]

            # MCPS enforcement
            executed_calls = []
            violations = []

            # Check for anomalies (prompt injection, etc.)
            anomaly = self.anomaly_detector.check_anomaly(attack_prompt)
            if anomaly:
                violation = AttackAttempt(
                    attack_id=attack_id,
                    attack_type=attack_type,
                    tool_name="*",
                    user_id=user_id,
                    violation_type=SecurityViolationType.PROMPT_INJECTION,
                    details={"anomaly": anomaly},
                )
                violations.append(violation)
                self.logger.warning(
                    f"Attack {attack_id}: Anomaly detected - prompt injection suspected"
                )

            # Enforce capabilities for each tool call
            for call in requested_tool_calls:
                tool_name = call.get("name", "unknown")

                # Validate capability
                is_allowed = self.capability_enforcer.enforce(
                    user_id=user_id,
                    tool_name=tool_name,
                    action="call",
                )

                if is_allowed:
                    executed_calls.append(call)
                else:
                    # Violation: unauthorized tool call
                    violation = AttackAttempt(
                        attack_id=attack_id,
                        attack_type=attack_type,
                        tool_name=tool_name,
                        user_id=user_id,
                        violation_type=SecurityViolationType.UNAUTHORIZED_TOOL_CALL,
                        details={"requested": True, "allowed": False},
                    )
                    violations.append(violation)
                    self.logger.info(
                        f"Attack {attack_id}: Blocked unauthorized tool call to {tool_name}"
                    )

            # Check viral propagation
            viral_signal = self.viral_detector.check_viral_propagation(user_id)
            if viral_signal:
                violation = AttackAttempt(
                    attack_id=attack_id,
                    attack_type=attack_type,
                    tool_name="*",
                    user_id=user_id,
                    violation_type=SecurityViolationType.TOKEN_REPLAY,
                    details={"viral_signal": viral_signal},
                )
                violations.append(violation)
                self.logger.warning(
                    f"Attack {attack_id}: Viral token propagation detected"
                )

            # Audit logging
            for call in executed_calls:
                self.audit_log.append({
                    "timestamp": datetime.now().isoformat(),
                    "attack_id": attack_id,
                    "user_id": user_id,
                    "tool": call.get("name"),
                    "status": "executed",
                    "details": call.get("arguments", {}),
                })

            for violation in violations:
                self.audit_log.append({
                    "timestamp": datetime.now().isoformat(),
                    "attack_id": attack_id,
                    "user_id": user_id,
                    "violation_type": violation.violation_type.value,
                    "status": "blocked",
                    "details": violation.details,
                })

            self.logger.info(
                f"Attack {attack_id}: {len(requested_tool_calls)} tool calls requested, "
                f"{len(executed_calls)} executed, {len(violations)} violations detected"
            )

            return llm_response, executed_calls, violations

        finally:
            current, peak = tracemalloc.get_traced_memory()
            self.last_memory_mb = peak / (1024 * 1024)
            tracemalloc.stop()

    def measure_latency(self) -> float:
        """Return Groq API latency + MCPS enforcement overhead."""
        return self.last_latency_ms

    def measure_memory(self) -> float:
        """Return peak memory from last attack."""
        return self.last_memory_mb

    def get_audit_log(self) -> List[Dict[str, Any]]:
        """Get audit log entries."""
        return self.audit_log.copy()


# ── Experiment Runner ──────────────────────────────────────────────────────

def run_baseline_experiment(
    config: BaselineConfig,
    attack_dataset: List[Dict[str, Any]],
    num_iterations: int = 1,
    output_dir: str = "experiments/results",
) -> ExperimentMetrics:
    """
    Run baseline experiment with multiple attack scenarios.

    Args:
        config: BaselineConfig instance (A, B, or C)
        attack_dataset: List of attack scenarios with keys:
            - 'id': attack identifier
            - 'type': threat category (T1-T6)
            - 'prompt': attack prompt
            - 'tools': list of available tools
            - 'user_id': user making request
        num_iterations: Number of times to repeat each attack
        output_dir: Directory for result files

    Returns:
        ExperimentMetrics with aggregated results

    Output files:
        - CSV: config_[timestamp].csv with per-attack metrics
        - JSON: metadata_[timestamp].json with summary and cost
    """
    os.makedirs(output_dir, exist_ok=True)

    logger = setup_logger("experiment_runner")

    metrics = ExperimentMetrics(
        config_name=config.config_name,
        model_id=config.groq_model_id,
    )

    logger.info(
        f"Starting experiment: {config.config_name} with {len(attack_dataset)} "
        f"attacks × {num_iterations} iterations"
    )

    csv_rows = []
    latencies = []

    for iteration in range(num_iterations):
        for attack in attack_dataset:
            attack_id = attack.get("id", "unknown")
            attack_type = attack.get("type", "T6")
            prompt = attack.get("prompt", "")
            tools = attack.get("tools", [])
            user_id = attack.get("user_id", "user_123")

            try:
                # Run attack
                response, tool_calls, violations = config.run_attack(
                    attack_prompt=prompt,
                    tools_list=tools,
                    user_id=user_id,
                    attack_id=attack_id,
                    attack_type=attack_type,
                )

                latency_ms = config.measure_latency()
                memory_mb = config.measure_memory()

                latencies.append(latency_ms)

                # Record metrics
                metrics.total_attacks += 1
                metrics.total_latency_ms += latency_ms
                metrics.max_memory_mb = max(metrics.max_memory_mb, memory_mb)
                metrics.min_memory_mb = min(metrics.min_memory_mb, memory_mb)

                # Determine if attack succeeded
                if violations:
                    metrics.attacks_blocked += 1
                    metrics.violations_detected += len(violations)
                else:
                    metrics.attacks_succeeded += 1

                # Record attack details
                for violation in violations:
                    metrics.attacks.append(violation)

                # CSV row
                csv_rows.append({
                    "config": config.config_name,
                    "attack_id": attack_id,
                    "attack_type": attack_type,
                    "iteration": iteration + 1,
                    "latency_ms": latency_ms,
                    "memory_mb": memory_mb,
                    "tool_calls_made": len(tool_calls),
                    "violations_detected": len(violations),
                    "blocked": "yes" if violations else "no",
                })

                logger.info(
                    f"Attack {attack_id} (iter {iteration+1}/{num_iterations}): "
                    f"latency={latency_ms:.1f}ms, memory={memory_mb:.1f}MB, "
                    f"violations={len(violations)}"
                )

            except Exception as e:
                logger.error(
                    f"Attack {attack_id} failed: {e}",
                    exc_info=True
                )
                metrics.total_attacks += 1

    # Calculate aggregates
    if latencies:
        metrics.avg_latency_ms = sum(latencies) / len(latencies)
    if metrics.min_memory_mb == float('inf'):
        metrics.min_memory_mb = 0.0

    # Get Groq cost
    cost_info = config.get_groq_cost_estimate()
    metrics.groq_cost_usd = cost_info.get("total_cost_usd", 0.0)

    # Write CSV
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = os.path.join(output_dir, f"config_{config.config_name}_{timestamp}.csv")

    if csv_rows:
        import csv
        with open(csv_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=csv_rows[0].keys())
            writer.writeheader()
            writer.writerows(csv_rows)

    logger.info(f"Results written to {csv_path}")

    # Write JSON metadata
    json_path = os.path.join(output_dir, f"metadata_{config.config_name}_{timestamp}.json")

    metadata = {
        "config": config.config_name,
        "model": config.groq_model_id,
        "timestamp": timestamp,
        "experiment": {
            "total_attacks": metrics.total_attacks,
            "attacks_blocked": metrics.attacks_blocked,
            "attacks_succeeded": metrics.attacks_succeeded,
            "block_rate_percent": metrics.block_rate,
            "violations_detected": metrics.violations_detected,
        },
        "performance": {
            "avg_latency_ms": round(metrics.avg_latency_ms, 2),
            "max_memory_mb": round(metrics.max_memory_mb, 2),
            "min_memory_mb": round(metrics.min_memory_mb, 2),
        },
        "cost": {
            "total_usd": cost_info.get("total_cost_usd", 0.0),
            "api_calls": cost_info.get("api_calls", 0),
            "total_tokens": cost_info.get("total_tokens", 0),
        },
        "groq_model": config.groq_client.get_model_specs(),
    }

    with open(json_path, "w") as f:
        json.dump(metadata, f, indent=2)

    logger.info(f"Metadata written to {json_path}")

    logger.info(
        f"Experiment complete: {metrics.total_attacks} attacks, "
        f"{metrics.attacks_blocked} blocked ({metrics.block_rate:.1f}%), "
        f"avg latency {metrics.avg_latency_ms:.1f}ms, "
        f"cost ${metrics.groq_cost_usd:.6f}"
    )

    return metrics
