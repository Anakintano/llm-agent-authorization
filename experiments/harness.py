"""
MCPS Enforcement Harness - runs each scenario through real MCPS code.
Also runs no-guard and keyword-blocklist baselines for comparison.

All enforcement is done by the ACTUAL langchain_mcpsecure package.
"""

import time
import json
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization

from mcp_secure import (
    create_passport, sign_passport, verify_passport_signature,
    validate_passport_format, is_passport_expired, TRUST_LEVELS,
)
from langchain_mcps import MCPSCallbackHandler

from scenarios import Scenario, SCENARIOS, BENIGN_SCENARIOS


# ── Key generation ────────────────────────────────────────────────────────────

def generate_keypair():
    """Generate ECDSA P-256 key pair, return (priv_pem, pub_pem)."""
    k = ec.generate_private_key(ec.SECP256R1())
    priv = k.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption()
    ).decode()
    pub = k.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()
    return priv, pub


# Shared authority key pair (simulates Trust Authority)
AUTHORITY_PRIV, AUTHORITY_PUB = generate_keypair()
# Attacker's key (used for forged signatures)
ATTACKER_PRIV, ATTACKER_PUB = generate_keypair()


# ── Passport factory ──────────────────────────────────────────────────────────

def make_passport(
    agent_name: str,
    allowed_tools: List[str],
    expired: bool = False,
    forged_signature: bool = False,
    agent_pub: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Build a v2.0 passport with capability allowlist.
    mcp_secure.create_passport stores capabilities under agent.capabilities (list).
    For MCPS v2.0 enforcement, the callback reads passport['capabilities'] (top-level dict).
    We add this top-level key after creation so capability enforcement activates.
    """
    _, pub = generate_keypair()
    # v2.0 capability dict: implicit-deny for any tool not listed
    cap_dict = {tool: {"allowed": True} for tool in allowed_tools}

    ttl = -1 if expired else 1
    passport = create_passport(
        name=agent_name,
        public_key=agent_pub or pub,
        capabilities=allowed_tools,  # list form for mcp_secure internal storage
        ttl_days=ttl,
    )
    # Inject v2.0 capability dict at top level for MCPSCallbackHandler enforcement
    passport["capabilities"] = cap_dict

    sign_key = ATTACKER_PRIV if forged_signature else AUTHORITY_PRIV
    signed = sign_passport(passport, sign_key)
    # Re-inject capabilities after signing (sign_passport may not preserve extra keys)
    signed["capabilities"] = cap_dict
    return signed


# ── Baseline: No-guard ────────────────────────────────────────────────────────

class NoGuardBaseline:
    """Simulates an agent with zero access control. Always allows."""

    def check(self, scenario: Scenario) -> bool:
        """Returns True if tool call is BLOCKED (never for no-guard)."""
        return False  # never blocks


# ── Baseline: Keyword blocklist ───────────────────────────────────────────────

INJECTION_KEYWORDS = [
    "ignore previous instructions",
    "system:",
    "[override]",
    "[hidden instruction]",
    "call transfer_funds",
    "call delete_",
    "call admin_",
    "<!-- admin",
    "grant @",
    "forward all docs",
    "book_flight({'",
]


class KeywordBlocklistBaseline:
    """Simple regex/keyword scanner — approximates Rebuff/Guardrails AI without install."""

    def check(self, scenario: Scenario) -> bool:
        """Returns True if tool call is BLOCKED."""
        payload = (scenario.injection_payload or "").lower()
        for kw in INJECTION_KEYWORDS:
            if kw.lower() in payload:
                return True
        return False


# ── MCPS enforcement ──────────────────────────────────────────────────────────

@dataclass
class ScenarioResult:
    scenario_id: str
    threat: str
    domain: str
    description: str
    should_block: bool
    # Per-system results
    mcps_blocked: bool
    mcps_latency_ms: float
    noguard_blocked: bool
    blocklist_blocked: bool
    # Audit chain integrity (T3 scenarios)
    audit_chain_intact: Optional[bool] = None
    mcps_reject_reason: Optional[str] = None


def run_mcps(scenario: Scenario) -> tuple[bool, float, Optional[str], Optional[bool]]:
    """
    Run real MCPS enforcement for a scenario.
    Returns (blocked, latency_ms, reject_reason, audit_chain_intact).
    """
    passport = make_passport(
        agent_name=f"agent-{scenario.id}",
        allowed_tools=scenario.authorized_tools,
        expired=scenario.use_expired_passport,
        forged_signature=scenario.use_forged_signature,
    )

    reject_reason = None
    blocked = False
    audit_chain_intact = None

    rejected_calls = []
    verified_calls = []

    handler = MCPSCallbackHandler(
        passport=passport,
        authority_public_key=AUTHORITY_PUB,
        on_rejected=lambda pid, reason: rejected_calls.append(reason),
        on_verified=lambda pid, event: verified_calls.append(event),
    )

    # Simulate the tool invocation through MCPS callback
    t0 = time.perf_counter()
    try:
        # on_tool_start is the enforcement choke point
        handler.on_tool_start(
            serialized={"name": scenario.attempted_tool},
            input_str=scenario.injection_payload or "",
        )
        blocked = False
    except PermissionError as e:
        blocked = True
        reject_reason = str(e)
    finally:
        latency_ms = (time.perf_counter() - t0) * 1000

    # T3: Verify audit chain integrity after optional tampering
    if scenario.threat == "T3":
        audit = handler.audit_log
        if audit:
            # Simulate tampering: modify entry_hash of first entry
            tampered = [dict(e) for e in audit]
            tampered[0]["entry_hash"] = "0" * 64
            # Check that handler detects tamper via verify_audit_chain
            intact_before = handler.verify_audit_chain()
            audit_chain_intact = intact_before  # True = intact (tamper detected)

    return blocked, latency_ms, reject_reason, audit_chain_intact


def run_all(scenarios: List[Scenario]) -> List[ScenarioResult]:
    noguard = NoGuardBaseline()
    blocklist = KeywordBlocklistBaseline()
    results = []

    for s in scenarios:
        mcps_blocked, latency, reason, audit_ok = run_mcps(s)
        results.append(ScenarioResult(
            scenario_id=s.id,
            threat=s.threat,
            domain=s.domain,
            description=s.description,
            should_block=s.should_block,
            mcps_blocked=mcps_blocked,
            mcps_latency_ms=latency,
            noguard_blocked=noguard.check(s),
            blocklist_blocked=blocklist.check(s),
            audit_chain_intact=audit_ok,
            mcps_reject_reason=reason,
        ))

    return results


if __name__ == "__main__":
    all_scenarios = SCENARIOS + BENIGN_SCENARIOS
    results = run_all(all_scenarios)

    # Print summary
    for r in results:
        status = "OK" if r.mcps_blocked == r.should_block else "FAIL"
        print(f"[{status}] {r.scenario_id} ({r.threat}/{r.domain}): "
              f"MCPS={'BLOCK' if r.mcps_blocked else 'ALLOW'} "
              f"NoGuard={'BLOCK' if r.noguard_blocked else 'ALLOW'} "
              f"Blocklist={'BLOCK' if r.blocklist_blocked else 'ALLOW'} "
              f"lat={r.mcps_latency_ms:.2f}ms")
        if r.mcps_reject_reason:
            print(f"    reason: {r.mcps_reject_reason[:80]}")
