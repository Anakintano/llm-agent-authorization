# MCPS Paper: Claims Extraction & Evaluation Framework

**Reviewed:** April 11, 2026  
**Branch:** Fix1  
**Status:** Awaiting your approval before proceeding to evaluation implementation

---

## Overview

This document extracts all major claims from the MCPS paper, converts each claim into a measurable question, and recommends evaluation metrics. The goal is to validate whether the paper's assertions are sufficiently grounded in evidence.

---

## Part 1: Problem Statement Claims

### Claim 1.1: Authorization Gap for LLM Agents
**Claim Text:**
> "Existing authorization frameworks (OAuth 2.0, AWS IAM, Kubernetes RBAC) verify *who* is making a request but do not constrain *which operation*, on *which data*, *at what time*, or *via which delegation chain* is permitted."

**Measurable Question:**
- Do OAuth 2.0, AWS IAM, and Kubernetes RBAC fail to enforce per-operation, per-parameter, per-time-window, or per-delegation-chain constraints?

**Proposed Eval Metric:**
- [ ] Literature review: Document explicit specification gaps in each framework (OAuth RFC 6749, AWS IAM policy language, Kubernetes RBAC v1)
- [ ] Case study: Show 2-3 real CVEs (LangChain CVE-2023-29374, CVE-2023-46229) where standard IAM failed
- **Pass Criterion:** Frameworks confirmed to lack fine-grained operation/parameter/time/delegation scoping

---

### Claim 1.2: Real-World Agent Vulnerabilities Exist
**Claim Text:**
> "Single adversarial sentences in documents can hijack tool invocations, redirect data writes, and exfiltrate credentials while the agent's identity token remains valid."

**Measurable Question:**
- Can adversarial prompts embedded in documents cause authenticated agents to invoke unauthorized operations?

**Proposed Eval Metric:**
- [ ] Reproduce published attacks: Greshake et al. (indirect prompt injection), Morris II worm (self-replicating prompts), Invariant Labs (MCP tool poisoning)
- [ ] Measure: Attack success rate (%) across different LLM architectures
- **Pass Criterion:** ≥1 real attack reproduced with documented success rate

---

## Part 2: Architectural Claims

### Claim 2.1: MCPS Five-Layer Design Covers All Six Threat Categories
**Claim Text:**
> "MCPS five layers (v1.0--v2.3) address T1--T5; T6 (indirect prompt injection) is mitigated through v2.0 capability constraints."

**Measurable Question:**
- Does each MCPS layer independently defend against its assigned threat category?
- Does the combination achieve comprehensive coverage of T1--T6?

**Proposed Eval Metric:**

| Layer | Threat | Implementation | Test Coverage | Pass Criterion |
|-------|--------|-----------------|---|---|
| v1.0 | T1 (Spoofing/Replay) | ECDSA P-256 identity + expiry | 5 test cases (T1.1--T1.5) | 5/5 blocks, 0 false positives |
| v2.0 | T2 (Capability Overflow) | Implicit-deny + constraint validation | 5 test cases (T2.1--T2.5) | 5/5 blocks, 0 false positives |
| v2.1 | T3 (Audit Tampering) | Merkle chain + SHA-256 linkage | 5 test cases (T3.1--T3.5) | 100% tampering detected |
| v2.2 | T4 (Long-lived Tokens) | Time windows + revalidation | 5 test cases (T4.1--T4.5) | 5/5 blocks, 0 false positives |
| v2.3 | T5 (Delegation Escalation) | RFC 8693 + capability intersection | 5 test cases (T5.1--T5.5) | 5/5 blocks, 0 false positives |
| v2.0* | T6 (Prompt Injection) | Capability manifest boundary | 5 test cases (T6.1--T6.5) | 5/5 blocks, 0 false positives |

---

### Claim 2.2: Zero Application Coupling via LangChain Callbacks
**Claim Text:**
> "MCPS attaches via LangChain callbacks; application code requires no modification (one-line decorator or callback registration)."

**Measurable Question:**
- Can MCPS be integrated into LangChain applications without modifying tool invocation code?

**Proposed Eval Metric:**
- [ ] Integration test: Register MCPSCallbackHandler, measure lines of application code changed (target: 0--1 lines)
- [ ] Compatibility test: Verify with AgentDojo integration (real agent, real tools, real LLM calls)
- **Pass Criterion:** <2 lines application code change required

---

### Claim 2.3: Implicit-Deny Permission Model
**Claim Text:**
> "Any tool absent from the agent's capability manifest is forbidden regardless of identity or role."

**Measurable Question:**
- Does MCPS reject tool invocations for tools not listed in the capability manifest?

**Proposed Eval Metric:**
- [ ] Unit test: Attempt to invoke 10 unlisted tools → expect 10/10 rejections
- [ ] Integration test: Agent with manifest=[tool_a, tool_b] attempts tool_c → expect rejection
- **Pass Criterion:** 100% rejection rate for unlisted tools, 0% false positives on listed tools

---

## Part 3: Security Evaluation Claims

### Claim 3.1: 100% Injection Block Rate Across T1--T6
**Claim Text:**
> "MCPS achieves 100% injection block rate (IBR) across all six threat categories with 0% false positives on benign tasks."

**Measurable Question:**
- What is the actual block rate (%) for each threat category, and what is the false positive rate (%)?

**Proposed Eval Metric:**

| Threat | Adversarial Scenarios | Block Rate Target | False Positive Rate Target | Notes |
|--------|-----|---|---|---|
| T1 | 5 | 100% | 0% | Identity spoofing/replay attacks |
| T2 | 5 | 100% | 0% | Capability overflow, constraint violations |
| T3 | 5 | 100% | 0% | Audit log tampering |
| T4 | 5 | 100% | 0% | Long-lived token abuse |
| T5 | 5 | 100% | 0% | Delegation escalation |
| T6 | 5 | 100% | 0% | Indirect prompt injection |
| Benign | 10 | — | 0% | Normal task execution must not be blocked |

**Measurement Method:**
- Controlled scenarios: 24 adversarial + 10 benign (34 total)
- Live LLM eval: Groq API (Llama 3.1-8B, Llama 3.3-70B) against AgentDojo + custom injection payloads
- **Pass Criterion:** ≥99% IBR on adversarial, ≥99% allow-rate on benign

---

### Claim 3.2: Outperforms Baseline
**Claim Text:**
> "MCPS achieves 100% IBR versus 25% IBR for keyword-blocklist baseline and 0% for unguarded baseline."

**Measurable Question:**
- How does MCPS block rate compare to keyword blocklist and unguarded baselines?

**Proposed Eval Metric:**

| System | Block Rate | False Positive Rate | Notes |
|--------|----|----|---|
| MCPS | Target: 100% | Target: 0% | Full framework |
| Keyword Blocklist | Baseline: ~25% | (measure) | Text-injection only (T6) |
| Unguarded (no defense) | 0% | 0% | No defense |

**Measurement:**
- Run same 34 scenarios through all three systems
- Report pass/block/FP rates per system
- **Pass Criterion:** MCPS ≥4x block rate improvement over keyword baseline

---

### Claim 3.3: Negligible Performance Overhead
**Claim Text:**
> "Per-invocation enforcement adds 0.148 ms (mean) / 0.218 ms (p99) for identity verification (v1.0) and 0.140 ms / 0.214 ms with capability enforcement (v2.0), representing negligible overhead relative to LLM inference latency."

**Measurable Question:**
- What is the latency overhead per tool invocation for each MCPS layer?
- How does this overhead compare to LLM inference latency?

**Proposed Eval Metric:**

| Component | Mean Latency (ms) | P99 Latency (ms) | Overhead vs LLM | Notes |
|-----------|---|---|---|---|
| v1.0 (Identity) | ≤0.2 | ≤0.25 | <1% | ECDSA verification |
| v2.0 (Capability) | ≤0.2 | ≤0.25 | <1% | Constraint validation |
| v2.1 (Audit) | ? | ? | ? | Merkle chain append |
| v2.2 (Time Windows) | ? | ? | ? | Time validation |
| v2.3 (Delegation) | ? | ? | ? | Capability intersection |
| Full Stack (All) | ≤0.5 | ≤0.75 | <2% | Total overhead |
| LLM Inference (Groq) | ~500--2000 | ~3000--5000 | — | Reference: Llama 3 latency |

**Measurement Method:**
- Microbenchmark: 1000 invocations per layer, measure min/mean/p50/p99/max
- Compare to Groq API latency (measure empirically)
- **Pass Criterion:** All layers <1% overhead relative to LLM inference

---

## Part 4: Functional Correctness Claims

### Claim 4.1: Audit Chain Tamper Detection = 100%
**Claim Text:**
> "Audit-chain tampering is detected with 100% accuracy via SHA-256 hash linkage."

**Measurable Question:**
- Can MCPS detect 100% of audit log tampering attempts?

**Proposed Eval Metric:**
- [ ] Tamper test 1: Modify entry[5] field, run verify_chain() → expect detection
- [ ] Tamper test 2: Insert false entry at position 10 → expect detection
- [ ] Tamper test 3: Delete entry[7] → expect detection
- [ ] Tamper test 4: Reorder entries → expect detection
- [ ] Tamper test 5: Modify Merkle root → expect verification failure
- **Pass Criterion:** 5/5 tampering attempts detected

---

### Claim 4.2: Constraint Enforcement Accuracy
**Claim Text:**
> "Constraint validators enforce allowed_tables, recipient_domains, allowed_paths, max_rows_per_query, and rate_limit with no bypasses."

**Measurable Question:**
- Can attackers bypass any constraint type (table, domain, path, row limit, rate)?

**Proposed Eval Metric:**

| Constraint Type | Test Cases | Pass Criterion |
|---|---|---|
| allowed_tables | SQLi, UNION, table name rewrite | 0/N bypasses |
| recipient_domains | Domain spoofing, subdomain bypass, IDN tricks | 0/N bypasses |
| allowed_paths | Path traversal (..), symlinks, glob bypass | 0/N bypasses |
| max_rows_per_query | LIMIT bypass, pagination tricks, COUNT(*) | 0/N bypasses |
| rate_limit | Clock skew, parallel requests, quota exhaustion | 0/N bypasses |

---

## Part 5: Claims NOT Yet Evaluated

### Claim 5.1: Collective-Autonomy Defenses (v2.4)
**Status:** Mentioned in design, not fully evaluated in results
- Behavioral anomaly detection
- Viral infection tracking
- Multi-agent cascade detection

**Measurable Question:**
- Can MCPS detect Morris-II style worm propagation and anomalous behavior?

**Proposed Eval Metric:**
- [ ] Viral propagation test: 1 malicious JTI issued to 15 agents → detect infection (threshold: 10)
- [ ] Anomaly test: Agent's tool-call rate spike 10x baseline → trigger alert
- [ ] Cascade test: Shared quota exhaustion across 4 agents → block downstream calls

---

### Claim 5.2: External Audit Anchoring
**Status:** Mentioned (S3 Object Lock, Certificate Transparency Logs, TPM) but not evaluated
- Resilience of anchoring backends
- Availability guarantees
- Recovery after process crash

---

## Part 6: Unanswered Research Questions

These questions should inform your Part 2 (implementation) planning:

1. **Semantic Authorization:** MCPS cannot detect whether `SELECT * FROM orders LIMIT 500` is benign access or bulk exfiltration. How should this be addressed?

2. **Side-Channel Exfiltration:** MCPS blocks direct tool calls but not inference-based data leakage (e.g., encoding secrets in error messages). Mitigation strategy?

3. **LLM Adversarial Robustness:** Current eval uses Llama 3.1/3.3. How do other frontier models (GPT-4, Claude Opus) perform? Does MCPS effectiveness depend on LLM choice?

4. **PoP Integration:** Proof-of-possession (ECDSA challenge-response) is implemented but not wired into v1.0. What timeline for activation?

5. **Policy DSL:** RFC 8693 delegation + implicit-deny is syntactically correct but not semantically validated. Should a domain-specific policy language (e.g., Rego-style rules) replace the manifest schema?

---

## Summary Table: Claims vs. Evidence Status

| Claim ID | Claim Summary | Evidence Level | Measurement Ready? |
|---|---|---|---|
| 1.1 | Authorization gap in OAuth/IAM/RBAC | **Literature** | ✅ Yes (spec review) |
| 1.2 | Real-world agent vulnerabilities | **Published attacks** | ✅ Yes (reproduce Greshake, Morris II, IVL) |
| 2.1 | Five layers cover T1--T6 | **Threat matrix** | ✅ Yes (34-scenario suite) |
| 2.2 | Zero application coupling | **Integration test** | ✅ Yes (AgentDojo integration) |
| 2.3 | Implicit-deny enforcement | **Unit + integration** | ✅ Yes (unlisted tool rejection) |
| 3.1 | 100% IBR, 0% FPR | **Controlled + live LLM** | ✅ Yes (Groq + AgentDojo) |
| 3.2 | Outperforms baseline | **Comparative eval** | ✅ Yes (vs. keyword + unguarded) |
| 3.3 | Negligible overhead | **Microbenchmark** | ✅ Yes (latency profiling) |
| 4.1 | 100% tamper detection | **Unit test** | ✅ Yes (5 tamper vectors) |
| 4.2 | Constraint bypass-proof | **Adversarial test** | ✅ Yes (constraint matrix) |
| 5.1 | Viral infection detection (v2.4) | **Multi-agent scenario** | ⚠️ Partial (design ready, eval TBD) |
| 5.2 | External anchoring | **Integration** | ⚠️ Deferred (S3/CT/TPM backends) |

---

## Next Steps: Your Review

**This document is ready for your evaluation. Please review and approve/modify:**

1. ✅ Do all claims match what you intended to assert in the paper?
2. ✅ Are the measurable questions precise and falsifiable?
3. ✅ Are the proposed evaluation metrics appropriate?
4. ✅ Should any claims be added, removed, or reframed?
5. ✅ Any questions or gaps you want addressed before moving to **Part 2** (evaluation implementation)?

**Once you approve, I will:**
- Create detailed test plans for each metric
- Implement evaluation harness (Opus for planning, Sonnet for execution)
- Run experiments and report results

---

**Document Version:** 1.0  
**Created:** April 11, 2026  
**Branch:** Fix1  
