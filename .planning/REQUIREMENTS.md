# MCPS Paper: v1 Requirements

Transforming the MCPS framework paper from rough draft to publication-ready manuscript for AAAI/CCS venues.

## v1 Requirements

### Paper Structure & Content
- [ ] **REQ-01**: Abstract (150-250 words) with hard numbers, domain context, problem statement, proposal, methodology, real results, impact
- [ ] **REQ-02**: Introduction (1-1.5 pages) with landscape narrative, problem flaw, MCPS proposal, 3-4 contributions, teaser figure
- [ ] **REQ-03**: Related Work (0.5-1 page) with thematic grouping (not just list), explicit positioning vs prior work
- [ ] **REQ-04**: Methodology (2-3 pages) with formal threat model, problem formulation with notation table, architecture details, mechanics
- [ ] **REQ-05**: Experimental Setup (Section 4.x) with RQs, datasets, baselines, metrics, reproducibility details, hyperparameters
- [ ] **REQ-06**: Results & Discussion with RQ-by-RQ answers, tables with standard deviations, ablation studies, case studies
- [ ] **REQ-07**: Conclusion & Limitations (0.5-1 page) acknowledging edge cases, GDPR/OWASP constraints, future work

### Threat Model & Attacks
- [ ] **REQ-08**: Formal threat model documenting attacker capabilities, attack surface, what MCPS guards against
- [ ] **REQ-09**: 4-6 concrete attack scenarios (prompt injection, capability escalation, tool abuse, information leakage) with success criteria
- [ ] **REQ-10**: Attack-to-requirement traceability (which MCPS defense prevents each attack?)
- [ ] **REQ-11**: Compliance mapping (GDPR data access, OWASP injection/privilege escalation alignment)

### Experiments & Data
- [ ] **REQ-12**: Real attack/defense demonstrations (not fabricated) showing success rates: bare system vs MCPS
- [ ] **REQ-13**: Performance overhead measurements (latency, memory, throughput) with real Groq API calls
- [ ] **REQ-14**: Scalability testing across multiple tools (2 → 10 → 30+) and LLM models
- [ ] **REQ-15**: Baseline implementations: bare LLM + tools, naive permission checking, MCPS full system
- [ ] **REQ-16**: Ablation studies removing MCPS components to show why each matters
- [ ] **REQ-17**: Case studies demonstrating MCPS preventing specific real-world misuse scenarios
- [ ] **REQ-18**: All data reproducible (hyperparameters, API keys from .env, random seeds, code provided)

### Visualizations
- [ ] **REQ-19**: System architecture diagram (teaser figure for Intro) showing MCPS vs baseline
- [ ] **REQ-20**: Attack/Defense flowchart showing attack mechanism and MCPS mitigation path
- [ ] **REQ-21**: Performance Pareto plot (latency vs accuracy/security) comparing configs
- [ ] **REQ-22**: Scalability line graphs (tools/complexity vs overhead) showing MCPS curves
- [ ] **REQ-23**: Ablation sensitivity graph showing performance drop per removed component
- [ ] **REQ-24**: All figures with complete captions containing takeaway, color-blind friendly, axis labels with units

### Formatting & Polish
- [ ] **REQ-25**: LaTeX compiles without errors or warnings
- [ ] **REQ-26**: Bibliography clean and consistent (BibTeX entries reviewed)
- [ ] **REQ-27**: Mathematical notation fully defined in notation table or inline
- [ ] **REQ-28**: No placeholder text ("TODO", "TBD", "will fill in", etc.)
- [ ] **REQ-29**: Section word counts match venue guidelines
- [ ] **REQ-30**: Peer review: cross-check against paperwriting.md standards

### Reproducibility & Code
- [ ] **REQ-31**: Code for all experiments in E:/improvements/experiments/ with README
- [ ] **REQ-32**: .env file with Groq API key (not committed)
- [ ] **REQ-33**: Automated experiment runner (Python script to reproduce all results)
- [ ] **REQ-34**: Results data exported as CSV/JSON for figure generation

### Submission Readiness
- [ ] **REQ-35**: Paper PDF generated and validated against venue template (AAAI or CCS)
- [ ] **REQ-36**: Supplementary materials (code, data) packaged for submission
- [ ] **REQ-37**: Submitted to at least one venue by target deadline (AAAI or CCS June 2026)

## v2 Requirements

- [ ] Multi-venue submissions (IEEE S&P, other venues)
- [ ] Formal cryptographic proofs or security theorem statements
- [ ] Production deployment case study
- [ ] Extended experiments (larger LLM models, more attack vectors)

## Out of Scope

- Custom LLM training or fine-tuning
- Non-English language submission
- Formal cryptographic proofs (beyond architectural security arguments)
- Full bug bounty program or production hardening

## Traceability

| Req ID | Phase | Status |
|--------|-------|--------|
| REQ-01 to REQ-07 | 6: Paper Writing | Pending |
| REQ-08 to REQ-11 | 2: Threat Model Design | Pending |
| REQ-12 to REQ-18 | 4: Experiments | Pending |
| REQ-19 to REQ-24 | 5: Visualizations | Pending |
| REQ-25 to REQ-30 | 7: Polish | Pending |
| REQ-31 to REQ-34 | 4: Experiments | Pending |
| REQ-35 to REQ-37 | 7: Polish | Pending |

---
*Last updated: 2026-04-03 after initialization*
