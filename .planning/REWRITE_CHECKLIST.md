# MCPS Paper Rewrite Execution Checklist

Quick reference guide for tracking progress through the rewrite phases.

## Phase 1: Abstract + Introduction (TARGET: 1 day)

### Abstract (200 words)
- [ ] Strip version numbers (v1.0-v2.4); use "five layers"
- [ ] Eight-sentence structure: domain → problem → proposal → methodology → results → impact
- [ ] Hard numbers with baseline comparison (100% MCPS vs. 25% keyword baseline)
- [ ] Sentences 1-3 motivate problem
- [ ] Sentences 4-5 explain five layers at high level
- [ ] Sentences 6-7 report metrics: 0.148ms overhead, 0% FPR
- [ ] Sentence 8 states open-source + reproducibility

### Introduction (~450 words, 1 page)
- [ ] Paragraph 1: Landscape (LLM agents + untrusted input + credential tokens)
- [ ] Paragraph 2: Three mismatches (granularity, state, default posture) as narrative flow
- [ ] Paragraph 3: MCPS proposal + LangChain callback integration
- [ ] Design Figure 1: Standard Pipeline vs. MCPS Pipeline (teaser)
  - [ ] Left side: LLM → Tool (no auth)
  - [ ] Right side: LLM → [v1.0] → [v2.0] → [v2.1] → [v2.2] → [v2.3] → Tool
  - [ ] Color-code layers; label threats (T1-T5)
- [ ] Contributions (4 bullets, visually prominent):
  1. Threat model grounded in 6 attack classes + CVEs
  2. Five-layer architecture with defense-in-depth
  3. Working implementation (langchain-mcps, 137 tests)
  4. Formal non-escalation proof (RFC 8693 intersection)
- [ ] All citations in place

---

## Phase 2: Related Work + Methodology (TARGET: 2 days)

### Related Work (~350 words, 0.5 page)
- [ ] Reposition from "Background" to "Section 2: Related Work"
- [ ] Theme 1: Capability-Based Security (Dennis & Van Horn, Saltzer, Macaroons)
  - [ ] "How we differ:" unlike OS-level capabilities, MCPS applies to LLM tool invocations
- [ ] Theme 2: Authorization & Token Delegation (OAuth, SAML, RFC 8693)
  - [ ] "How we differ:" MCPS adds state-aware revalidation + capability intersection
- [ ] Theme 3: LLM Agent Security (prompt injection, tool abuse, CVEs)
  - [ ] "How we differ:" first to operationalize implicit-deny at callback level
- [ ] Theme 4: Audit & Compliance (append-only logs, Merkle chains, GDPR)
  - [ ] "How we differ:" MCPS combines Merkle + external anchoring (S3, TPM, CT logs)

### Methodology (Section 3, ~1,200 words, ~2 pages)
- [ ] **3.1 Problem Formulation**
  - [ ] Formal notation: agent A, passport π_A, capabilities C_A, tool t, params p, time τ, delegation chain D
  - [ ] Threat model summary (reference full model in appendix)
  - [ ] Authorization invariant (boxed): "Agent may perform operation o on tool t with params p at time τ under chain D iff all five layers authorize"
  - [ ] Trust assumptions stated

- [ ] **3.2 Five-Layer Architecture**
  - [ ] Design Principles (3 bullets: implicit deny, defense in depth, zero coupling)
  - [ ] v1.0 Cryptographic Identity (ECDSA P-256, passport verification, threat T1)
  - [ ] v2.0 Capability Scoping (implicit-deny manifest, constraints, threat T2 + T6)
  - [ ] v2.1 Merkle-Chain Audit (append-only, external anchoring, threat T3)
  - [ ] v2.2 Time-Bound Windows (exp claim, revalidation, rate limits, threat T4)
  - [ ] v2.3 RFC 8693 Delegation (capability intersection, non-escalation, threat T5)
  - [ ] v2.4 Anomaly Detection (optional; behavioral + viral, threat T7-T9)
  - [ ] Each layer: explain mechanism, state threat addressed
  - [ ] Design Figure 2: Five-layer flowchart
    - [ ] Data flow from LLM agent through five checkpoints to tool invocation
    - [ ] Each layer as decision diamond; success paths converge
    - [ ] Example: "Passport Expired?" → "Capability Listed?" → "Constraint Valid?" → Tool Exec

- [ ] **3.3 LangChain Integration**
  - [ ] MCPSCallbackHandler extends BaseCallbackHandler
  - [ ] Hook points: on_chain_start, on_tool_start, on_agent_action
  - [ ] Zero-line-change integration example
  - [ ] Design Table 1: Constraint Validator Examples
    - [ ] Columns: constraint type, validator class, example constraint, example check
    - [ ] Rows: StringPatternValidator, NumericBoundValidator, EmailDomainValidator, PathGlobValidator

- [ ] All notation defined; all equations referenced
- [ ] Active voice for MCPS ("enforces," "prevents"); passive for standard procedures

---

## Phase 3: Experimental Setup (TARGET: 1 day)

### Research Questions (4 RQs with null hypotheses)
- [ ] RQ1: Attack Blocking Effectiveness
  - [ ] Null: IBR(MCPS) = IBR(baseline)
  - [ ] Criterion: 100% on 24 adversarial, 0% FPR on 10 benign

- [ ] RQ2: Performance Overhead
  - [ ] Null: MCPS overhead > 5% of LLM latency
  - [ ] Criterion: <0.2ms mean, <0.5ms p99 (negligible vs. 500-2000ms LLM)

- [ ] RQ3: Scalability
  - [ ] Null: overhead scales linearly with tool/agent count
  - [ ] Criterion: constant <0.2ms across 10-100 tools; memory <1MB per 10K invocations

- [ ] RQ4: Layer Contribution (Ablation)
  - [ ] Null: all five layers equally important
  - [ ] Criterion: per-layer contribution quantified via Table 8

### Threat Scenario Design
- [ ] 34 scenarios total: 24 adversarial (T1-T6), 10 benign
- [ ] Each threat class: 4 scenario variants
- [ ] Examples for each (T1.1 replay, T2.1 unlisted tool, T3.1 log mod, T4.1 zero exp, T5.1 escalation, T6.1 injection)
- [ ] Benign examples (valid passport, listed capability, within constraints, delegation with subset)

### Baselines (3)
- [ ] Baseline 0 (Unguarded): LLM + tools, no auth; all succeed
- [ ] Baseline 1 (Keyword Blocklist): regex blocking for exec_shell, etc.; only T6; ~50% effective
- [ ] Baseline 2 (Ad-hoc IAM): role-level RBAC; no per-operation scoping; 0% effective on scenario set

### Metrics (~8)
- [ ] Injection Block Rate (IBR): attacks_blocked / total_adversarial (%)
- [ ] False Positive Rate (FPR): benign_ops_blocked / total_benign (%)
- [ ] Per-Invocation Latency: hook to tool invocation (ms), mean + std + p50/p95/p99
- [ ] Audit Log Memory: in-memory Merkle chain size (MB per 10K invocations)
- [ ] Cryptographic Latency (v1.0): ECDSA signature time (ms)
- [ ] Capability Lookup Latency (v2.0): manifest lookup + constraint validation (ms)
- [ ] Constraint Violation Detection Accuracy: violations_detected / checks (%)
- [ ] (Add others as needed)

### Reproducibility Details
- [ ] Hardware: Intel Xeon 2.4 GHz, 32GB RAM, Ubuntu 20.04
- [ ] LLM: Groq API (Mixtral-8x7B, ~500ms inference)
- [ ] Python 3.10+, LangChain 0.0.x (pinned version)
- [ ] MCPS Config: v1.0 (ES256), v2.0 (implicit-deny), v2.1 (Merkle + S3), v2.2 (exp + revalidation), v2.3 (intersection), v2.4 (threshold=10)
- [ ] Code: github.com/asaxena-/langchain-mcps (public, Apache 2.0)
- [ ] Scenario suite: pytest-runnable, all 34 scenarios in tests/
- [ ] Hyperparameter justification: 5-min windows (security-overhead tradeoff), 10-agent threshold (pragmatic)

### Design Table 2: Baseline Definitions
- [ ] 3 rows (Baseline 0, 1, 2); columns: description, mechanism, effectiveness on T1-T6

---

## Phase 4: Results & Discussion (TARGET: 2 days)

### RQ1: Attack Blocking Effectiveness
- [ ] Design Table 4: Scenario Results (34 rows × 4 columns: threat, scenario, baseline results, MCPS result)
  - [ ] All 24 adversarial: MCPS 100%, baselines vary
  - [ ] All 10 benign: all 100% allowed, 0% FPR

- [ ] Design Table 5: Per-Threat-Class Summary (6 rows: T1-T6; columns: attack count, baseline results, MCPS, mechanism)
  - [ ] Takeaway: MCPS 100% across all threat classes

### RQ2: Performance Overhead
- [ ] Design Figure 4: Latency Distribution Box Plot
  - [ ] X-axis: Baseline 0 vs. Keyword vs. MCPS
  - [ ] Y-axis: latency (ms), log scale
  - [ ] Error bars: mean ± std dev; p50/p95/p99
  - [ ] Overlay LLM inference latency band (500-2000ms)

- [ ] Design Table 6: Layer-Wise Breakdown (6 rows: v1.0-v2.4 + TOTAL; columns: mean, p50, p95, p99)
  - [ ] v1.0: ~0.148ms (dominates; caching reduces to 0.010ms)
  - [ ] v2.0: ~0.052ms
  - [ ] v2.1: ~0.031ms
  - [ ] v2.2: ~0.008ms
  - [ ] v2.3: ~0.012ms
  - [ ] v2.4: ~0.009ms
  - [ ] TOTAL: ~0.260ms

- [ ] Design Figure 5: Overhead Context Bar Chart
  - [ ] Bars: Groq LLM (500ms), MCPS (0.26ms), stacked or grouped
  - [ ] Takeaway: MCPS is <0.06% of LLM latency

### RQ3: Scalability
- [ ] Design Figure 6: Overhead vs. Tool Count + Audit Log Memory
  - [ ] Left: latency (ms) vs. tools (10, 50, 100); should be flat/shallow linear
  - [ ] Right: audit memory (MB) vs. cumulative invocations (10K, 100K, 1M); should grow linearly

- [ ] Design Table 7: Scalability Summary (3 rows: 10/50/100 tools; columns: v2.0 time, constraint time, total)
  - [ ] Takeaway: ~30% growth for 10× scaling (acceptable)

### RQ4: Ablation Studies
- [ ] Design Table 8: Layer Contribution (7 rows: None + each layer disabled; columns: attacks_blocked, IBR, impact)
  - [ ] None: 24/24, 0% IBR
  - [ ] v1.0 off: 16/24, 33% success (T1 attacks)
  - [ ] v2.0 off: 12/24, 50% success (T2, T6 attacks)
  - [ ] v2.1 off: 20/24, 17% undetected (T3)
  - [ ] v2.2 off: 20/24, 17% undetected (T4)
  - [ ] v2.3 off: 20/24, 17% undetected (T5)
  - [ ] v2.4 off: 24/24, 0% blocked (anomaly is detection, not prevention)
  - [ ] Takeaway: each layer is necessary; v2.0 most impactful for given scenario set

### Qualitative Case Study
- [ ] T5.1 Delegation Escalation (500 words)
  - [ ] Scenario: Manager M delegates to Worker W; attempts to escalate capability
  - [ ] Without MCPS: W receives escalated token; reads secrets table successfully
  - [ ] With MCPS: RFC 8693 intersection clamps W's capability to M's scope; T2 constraint blocks secrets access
  - [ ] Forensic audit trail: shows attempted escalation, actual clamped capability, external anchor
  - [ ] Takeaway: MCPS prevents escalation AND logs the attempt for investigation

### Threats to Validity
- [ ] Scenario Design: synthetic not production; mitigation: grounded in CVEs + threat model
- [ ] Baseline Strength: keyword is weak; mitigation: included spectrum of baselines; acknowledged NIST/ML future work
- [ ] Hardware Dependency: single config; mitigation: reported absolute + relative; ECDSA is hardware-agnostic
- [ ] Small Network: 1000 nodes synthetic; mitigation: threshold tunable; real networks future work

---

## Phase 5: Conclusion + Polish (TARGET: 1 day)

### Conclusion (~200 words)
- [ ] Restate problem: agents + untrusted input + tokens → IAM fails
- [ ] Restate solution: five-layer architecture (identity, capability, audit, time, delegation)
- [ ] Summarize evidence: 100% effectiveness, 0.26ms overhead, ablation
- [ ] State impact: operationalizes capability-based security at callback level
- [ ] Mention open-source + reproducible benchmark

### Limitations (~150 words)
- [ ] Architectural: MCPS enforcement layer must be trusted (if Python process compromised, MCPS bypassed)
  - [ ] Mitigation path: TPM/SGX in future work

- [ ] Evaluation Scope: synthetic scenarios, single hardware, only LangChain, small network
  - [ ] Mitigation: acknowledged; future work directions

- [ ] Edge Cases: nested tools, dynamic parameters, deterministic assumption
  - [ ] Mitigation: constraints validated before invocation, not after

### Final Polish
- [ ] Full LaTeX compilation: no errors, no warnings
- [ ] All figures: labels, legends, units, color-blind friendly (patterns not red/green)
- [ ] All figure captions: full sentence with takeaway
- [ ] All table captions: describe contents and key takeaway
- [ ] Bibliography: 30-40 sources, consistent formatting (authors, venues, years)
- [ ] Mathematical notation: all variables defined once in Section 3.1, used consistently
- [ ] No undefined acronyms: expand on first use (e.g., "Merkle-chain audit logging (v2.1)")
- [ ] Threat model notation: T1-T6, T7-T9 used consistently
- [ ] Voice consistent: active for MCPS, passive for baselines
- [ ] No vague claims: "achieves" not "revolutionizes"; "shows" not "demonstrates well"
- [ ] Cross-references: all figures/tables referenced in text
- [ ] Word counts per section hit targets (200, 450, 350, 1200, 700, 1200, 350)

---

## Success Criteria (Final)

- [ ] All sections meet paperwriting.md standards
- [ ] No placeholder text; all claims backed by Tables 4-8
- [ ] 6+ figures (Figure 1-6) with complete captions
- [ ] 8+ tables (Table 1-8) with takeaways
- [ ] Ablation studies (Table 8) quantify per-layer contribution
- [ ] PDF compiles cleanly
- [ ] Ready to submit to AAAI or CCS by deadline

---

**Estimated Total Effort: 7 days** (aggressive; can extend to 10-14 days for polish)

Start with Phase 1 (Abstract + Intro), then sequence through Phases 2-5 in order.
