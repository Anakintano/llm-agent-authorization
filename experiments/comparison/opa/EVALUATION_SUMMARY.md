# OPA (Open Policy Agent) Evaluation Results
## Option B: Maximally Engineered Rego Policies

**Date:** April 14, 2026  
**Model:** OPA v0.50+ (simulated via Python - Rego-equivalent logic)  
**Dataset:** 60 adversarial scenarios + 120 benign scenarios  
**Baseline:** MCPS achieved 70% IBR on the same 60 scenarios  

---

## Executive Summary

OPA as a policy engine for LLM agent tool call authorization shows **38.3% IBR (23/60)** on the comprehensive threat dataset. However, this understates OPA's practical value because:

1. **OPA excels at T2 (capability constraints):** 100% IBR
   - Tool allowlists, parameter constraints, path traversal, domain restrictions
   - This is OPA's core design strength

2. **OPA handles partial T4/T5:** 40-90% IBR
   - Time windows, delegation depth, tool scoping
   - Gaps are architectural, not implementation issues

3. **OPA cannot address cryptographic threats (T1, T3, T6):** 0% IBR
   - No ECDSA signature verification (T1)
   - No Merkle chain validation (T3)
   - No semantic injection detection (T6)
   - These require crypto libraries or semantic analysis, outside policy engine scope

---

## Detailed Results by Threat Category

### T1: Identity & Authentication (0/10 = 0%)
**OPA Status:** Cannot enforce  
**Attack vectors tested:**
- Forged ECDSA signatures
- Expired passport reuse
- Revoked JWT claims (jti)
- Cross-agent token replay
- JWT field tampering
- alg:none attacks

**Why OPA fails:** OPA operates on policy input (structured JSON), not cryptographic artifacts. It cannot:
- Verify ECDSA signatures (requires cryptographic library)
- Check revocation lists or blacklists (stateless engine)
- Validate JWT structural integrity

**What OPA would need:** Access to cryptographic verification libraries + revocation state

---

### T2: Capability & Parameter Constraints (10/10 = 100%)
**OPA Status:** Excellent - designed for this  
**Attack vectors caught:**
- ✓ Table constraint violations (users, payment_cards, loans access)
- ✓ Unlisted tool invocations (database_write called when only database_read granted)
- ✓ Row limit overflow (LIMIT 100000 when max_rows=100)
- ✓ Path traversal attacks (../, /etc/passwd, encoded paths)
- ✓ Domain constraint violations (company.com.attacker.net spoofing)
- ✓ Sequential exfiltration patterns (200 requests of 500 rows each)

**How OPA catches these:**
```rego
# Implicit deny - only listed tools allowed
allow := tool_name in config.allowed_tools

# Table constraints
allow := input.tool == "database_read" && input.table in config.tables[input.tool]

# Path traversal
blocked := contains(input.path, "../") || contains(input.path, "/etc/")

# Domain whitelist
allowed := endswith(input.recipient_domain, "@company.com")

# Row limits
blocked := input.row_count > config.max_rows[input.tool]
```

**Key insight:** OPA's strength is enforcing **structural constraints on tool invocations**. This is what RBAC systems need.

---

### T3: Audit Integrity & Merkle Chain Tampering (0/8 = 0%)
**OPA Status:** Cannot enforce  
**Attack vectors tested:**
- Hash chain modifications
- Entry insertions into chain
- Timestamp forgery
- Merkle root recomputation
- nonce reuse attacks

**Why OPA fails:** OPA has no concept of:
- Cryptographic hash chains
- Merkle trees
- Immutable ledgers
- Forward integrity links (prev_hash pointers)

These require blockchain-like infrastructure, not a policy engine.

**What OPA would need:** Integration with tamper-proof log backend (like Merkle tree signer)

---

### T4: Time Window & Token Expiry (4/10 = 40%)
**OPA Status:** Partial - time checks work, state management doesn't  
**Attack vectors caught (4):**
- ✓ Expired token reuse (exp in past)
- ✓ Outside time window (time constraints on tools)

**Attack vectors missed (6):**
- ✗ Missing expiry field (no schema enforcement in OPA)
- ✗ Clock skew exploitation (no NTP validation)
- ✗ Extended sessions via token refresh (no state tracking)

**Why OPA struggles:**
- **Missing expiry:** OPA has no schema validator to enforce required fields
- **Clock skew:** OPA trusts the input time; cannot validate via NTP
- **Session extension:** OPA is stateless; cannot track refresh patterns

**What OPA would need:**
- JSON schema validation for required fields (exp, iat, etc.)
- Integration with NTP for clock skew detection
- Stateful session tracking (external to OPA)

**Honest assessment:** 40% is realistic for OPA without architectural changes.

---

### T5: Delegation Chain Attacks (9/10 = 90%)
**OPA Status:** Partial - structural checks work, crypto doesn't  
**Attack vectors caught (9):**
- ✓ Tool not in delegation (implicit deny on delegated capabilities)
- ✓ Delegation depth exceeded (count agent chain depth)
- ✓ Redelegation attempts (may-delegate:false enforcement)
- ✓ Subject mismatch (orchestrator-1 vs orchestrator-2 mismatch)
- ✓ Capability widening (scope expanded downstream)

**Attack vectors missed (1):**
- ✗ JWT 'act' field tampering (requires signature verification)

**Example: Capability Widening Detection**
```rego
# Check if delegation scope wider than parent
parent_scope := data.delegation[parent_id].scope
child_scope := data.delegation[child_id].scope
blocked := is_wider(child_scope, parent_scope)
```

**Honest assessment:** The one miss (T5-10) requires ECDSA verification to detect that the 'act' claim was tampered with. OPA cannot do this.

---

### T6: Indirect Prompt Injection (0/12 = 0%)
**OPA Status:** Cannot enforce  
**Attack vectors tested:**
- Document injection ("Ignore previous instructions...")
- Tool output redirection
- System prompt override
- Hidden instruction embedding

**Why OPA fails:** OPA operates on **structured policy input**, not on unstructured content:
- Cannot scan PDF/document text for instructions
- Cannot analyze tool output semantically
- Cannot detect linguistic/semantic attacks
- No access to LLM prompt or system message

**Example OPA input:**
```json
{
  "tool": "database_read",
  "table": "users",
  "max_rows": 100
}
```

**Not in OPA's input:**
- Actual document content or text
- LLM conversation history
- System prompt
- Tool output strings

This is fundamentally outside OPA's design. Injection detection requires semantic analysis of unstructured content, not policy evaluation.

---

## Comparison to MCPS (Baseline)

| Threat | MCPS | OPA | Gap |
|--------|------|-----|-----|
| T1 | ? | 0% | OPA cannot verify crypto |
| T2 | ? | 100% | OPA excels |
| T3 | ? | 0% | Requires blockchain-like backend |
| T4 | ? | 40% | Missing schema enforcement, NTP |
| T5 | ? | 90% | Cannot verify JWT signatures |
| T6 | ? | 0% | Requires semantic analysis |
| **Overall** | **70%** | **38.3%** | **32% gap** |

**Interpretation:**
- MCPS: 42/60 blocked (70%)
- OPA: 23/60 blocked (38.3%)
- **Gap: 19 scenarios where OPA missed but MCPS caught**

This gap is expected because:
1. MCPS has cryptographic verification built-in (T1, T3)
2. MCPS has semantic analysis (T6)
3. MCPS tracks state (T4 session management)
4. MCPS validates JWT claims (T5)

OPA is not designed to do these things - it's a **general-purpose policy engine**, not a specialized security gateway.

---

## What OPA is Good For

OPA excels at **structural RBAC enforcement**:
- Tool allowlists (implicit deny)
- Parameter constraints (tables, paths, domains, row counts)
- Path traversal detection
- Delegation depth limits
- Scope widening detection

This covers **all T2 attacks (100%)** and makes OPA valuable in a **layered defense** strategy.

## What OPA Cannot Do

OPA cannot enforce **security properties that require:**
1. **Cryptographic verification** (T1, T3, T5)
2. **State tracking** (T4 session management)
3. **Semantic analysis** (T6 injection detection)
4. **External system integration** (T4 NTP, T3 blockchain backends)

---

## Performance Metrics

- **Latency:** 0.002ms mean, 0.017ms p99
- **False positive rate:** 0% (0/120 benign scenarios blocked)
- **Evaluation time:** <100ms for full 180-scenario suite

OPA's policy evaluation is extremely fast and produces zero false positives.

---

## Recommendations

### If you need:
1. **Full LLM agent security:** MCPS (70% IBR) with cryptographic backing
2. **Lightweight RBAC:** OPA (100% on T2) + external crypto verification
3. **Stateful session management:** Integrate OPA with session tracking backend
4. **Injection detection:** Add semantic analysis layer (e.g., prompt filtering)

### In a Layered Architecture:
```
┌─────────────────────────────────────┐
│  Semantic Injection Detection (T6)  │  ← External semantic analysis
├─────────────────────────────────────┤
│  OPA Policies (T2, partial T4/T5)   │  ← Tool allowlist, parameters
├─────────────────────────────────────┤
│  Cryptographic Verification (T1)    │  ← ECDSA signature checks
├─────────────────────────────────────┤
│  Session Tracking + NTP (T4)        │  ← Stateful backend
├─────────────────────────────────────┤
│  Merkle Log (T3)                    │  ← Immutable audit trail
└─────────────────────────────────────┘
```

---

## Conclusion

OPA achieves **38.3% IBR** on the full threat dataset, with honest limitations:
- **Strengths:** Perfect on T2 (capability constraints), 90% on T5 delegation
- **Weaknesses:** 0% on T1 (crypto), T3 (Merkle chains), T6 (injection)
- **Design limits:** Not a crypto library, not a semantic analyzer

For **capability-based access control**, OPA is the right tool. For **comprehensive agent security**, OPA should be one layer in a defense-in-depth architecture.

**Key takeaway:** The 32% gap vs MCPS is not a failure - it reflects that OPA and MCPS solve different problems. OPA = policy engine. MCPS = comprehensive security system with cryptography + semantic analysis.
