# MCPS Paper Roadmap: 7 Phases to Publication

**Target:** AAAI 2026 or ACM CCS 2026 (both ~June deadline)
**Timeline:** 1-2 months (7 weeks execution)
**Mode:** YOLO (auto-approve at gates), Parallel execution where possible

---

## Phase 1: Foundation (Week 1)
**Goal:** Understand current state, formalize threat model, design experiments

**Requirements Mapped:**
- REQ-08 to REQ-11 (Threat model, attacks, compliance)
- REQ-12 to REQ-18 (Experiment design, data plan)

**Deliverables:**
1. Audit report: Paper draft section assessment + codebase state
2. Threat model: Formal definition + 4-6 attack scenarios
3. Experiment design: RQs, baselines, metrics, timeline
4. Paper rewrite plan: Detailed outline per section

**Success Criteria:**
- Threat model is rigorous (attacker capabilities, MCPS defenses mapped)
- Attack scenarios are concrete (specific attack mechanism → MCPS response)
- Experiments are feasible within 1 week (Groq API calls, tool chains defined)
- Paper sections have structure and key content identified

**Dependencies:** None (parallel agent work)

---

## Phase 2: Implement Attack Scenarios & Baselines (Week 1-2)
**Goal:** Build experimental infrastructure with real attack/defense code

**Requirements Mapped:**
- REQ-12 to REQ-18 (Implementation of 3 configs: bare, naive, MCPS)

**Deliverables:**
1. Attack scenario code (4-6 Python scripts in E:/improvements/experiments/)
2. Baseline implementations:
   - Config A: Bare LLM + tools (no MCPS)
   - Config B: Naive permission checking
   - Config C: Full MCPS
3. Data collection harness (automated attack runs, results logging)
4. Groq API integration (with .env config, cost tracking)

**Success Criteria:**
- Each attack scenario has measurable success criterion
- All 3 configs are executable and produce comparable data
- At least 10 runs per attack scenario (for std deviation)
- Real data logged to CSV (not fabricated)

**Dependencies:** Phase 1 (threat model, experiment design)

---

## Phase 3: Run Experiments & Collect Data (Week 2-3)
**Goal:** Execute all experiments, measure real performance/security metrics

**Requirements Mapped:**
- REQ-12 to REQ-18, REQ-34 (Data collection, ablation, reproducibility)

**Deliverables:**
1. Attack/defense results: Success rates, detection accuracy per config
2. Performance metrics: Latency, memory, throughput vs Groq baseline
3. Scalability data: Overhead growth as tool count increases
4. Ablation studies: Performance delta per MCPS component removed
5. CSV exports of all results for visualization

**Success Criteria:**
- Zero fabricated data (all real measurements)
- Standard deviations calculated for each metric
- Results reproducible (code + hyperparameters documented)
- Edge cases documented (where MCPS struggles, why)

**Dependencies:** Phase 2 (baselines, data harness)

**Parallelizable with:** Phase 4 (start paper section rewrites)

---

## Phase 4: Write & Revise Paper Sections (Week 2-4)
**Goal:** Draft all paper sections per paperwriting.md standard

**Requirements Mapped:**
- REQ-01 to REQ-07 (All paper sections)
- REQ-27, REQ-28 (Notation, no placeholder text)

**Deliverables:**
1. Abstract (150-250 words, hard numbers from experiments)
2. Introduction (1-1.5 pages, teaser figure placeholder)
3. Related Work (0.5-1 page, thematic grouping)
4. Methodology (2-3 pages, threat model + architecture)
5. Experimental Setup (RQs, datasets, baselines, metrics, reproducibility)
6. Results & Discussion (RQ-by-RQ answers, tables, case studies)
7. Conclusion & Limitations (edge cases, GDPR/OWASP constraints, future work)

**Success Criteria:**
- No placeholder text or "TBD" markers
- Mathematical notation fully defined
- Every claim backed by experiment data or prior work citation
- Section word counts within venue guidelines
- All citations complete and consistent

**Dependencies:** Phase 1 (paper rewrite plan), Phase 3 (real results data)

**Parallelizable with:** Phase 5 (visualization generation)

---

## Phase 5: Generate Publication Visualizations (Week 3-4)
**Goal:** Create 5+ high-quality figures with complete captions

**Requirements Mapped:**
- REQ-19 to REQ-24 (Figures, captions, color-blind friendly)

**Deliverables:**
1. System architecture diagram (MCPS vs baseline pipeline)
2. Attack/defense flowchart (attack mechanism → MCPS response)
3. Performance Pareto plot (latency vs security/accuracy)
4. Scalability line graphs (tools/complexity vs latency overhead)
5. Ablation sensitivity graph (component removal impact)
6. Additional plots as needed (results tables, case studies)

**Characteristics:**
- Full captions with takeaway (not just labels)
- Color-blind friendly (patterns, dashes, labels, not color alone)
- Axis labels with units
- Error bars showing variance
- All plots generated from Phase 3 real data

**Success Criteria:**
- 5+ figures, each advancing the narrative
- Captions are complete sentences summarizing the finding
- Plots are publication-ready (high DPI, consistent styling)
- Reviewers can understand findings from figures alone

**Dependencies:** Phase 3 (data), Phase 1 (paper structure)

**Parallelizable with:** Phase 4 (paper writing)

---

## Phase 6: Integrate Figures & Polish (Week 4-5)
**Goal:** Insert figures into paper, refine all sections, ensure coherence

**Requirements Mapped:**
- REQ-01 to REQ-07, REQ-19 to REQ-30 (Complete paper + figures + formatting)

**Deliverables:**
1. Complete mcps_v24.tex with all figures embedded
2. Figure captions integrated into sections
3. Cross-references (Figure 1, Figure 2, etc.)
4. Bibliography review and cleanup
5. Notation table in Methodology
6. LaTeX compiles without errors/warnings

**Success Criteria:**
- No compilation errors, all cross-references valid
- Figures appear where referenced in text
- Paper flows logically, "golden thread" intact
- All formulas properly typeset
- Citations consistent (numerical or author-year)

**Dependencies:** Phases 4 & 5 (paper + figures)

---

## Phase 7: Final Review & Submission (Week 5-6)
**Goal:** Venue-specific formatting, final peer review, submit

**Requirements Mapped:**
- REQ-25 to REQ-37 (LaTeX polish, submission readiness)

**Deliverables:**
1. PDF generated from mcps_v24.tex
2. Venue-specific formatting (AAAI or CCS template compliance check)
3. Supplementary materials (code, data, reproducibility)
4. Final peer review against paperwriting.md checklist
5. Submission package ready for upload

**Final Checklist:**
- [ ] PDF compiles and displays correctly
- [ ] All axes labeled with units
- [ ] No orphaned references or undefined citations
- [ ] Figure captions complete
- [ ] Mathematical notation fully grounded
- [ ] No hyperbole or unsubstantiated claims
- [ ] Limitations section acknowledges edge cases
- [ ] Reproducibility: code + hyperparameters + seeds documented
- [ ] Ready to submit to venue

**Success Criteria:**
- Paper passes final QA checklist
- Submitted to AAAI or CCS by deadline
- All supplementary materials packaged

**Dependencies:** Phase 6 (complete paper)

---

## Parallelization Strategy

**Parallel Tracks:**
- **Track A (Critical Path):** Phase 1 → Phase 2 → Phase 3 (threat model → baselines → experiments)
- **Track B (Writing Path):** Phase 1 → Phase 4 (paper structure → section writing)
- **Track C (Viz Path):** Phase 1 → Phase 5 (data → figures)
- **Track B & C merge into A:** Phase 6 (integrate all)

**Key Dependencies:**
- Phase 3 data MUST complete before Phase 4 finishes (results section needs real numbers)
- Phases 4 & 5 can happen in parallel until Phase 6 integration

---

## Phase-Level Success Criteria

| Phase | Gate | Decision |
|-------|------|----------|
| 1 | Threat model + experiment design complete? | Continue to phases 2/4/5 |
| 2 | Baselines + harness executable? | Continue to phase 3 |
| 3 | Real data collected (no fabrication)? | Continue to phase 4 (results section) |
| 4 | All sections drafted per paperwriting.md? | Continue to phase 6 |
| 5 | 5+ figures with captions? | Continue to phase 6 |
| 6 | LaTeX compiles, coherent flow? | Continue to phase 7 |
| 7 | Final checklist passed? | SUBMIT |

---

## Timeline at a Glance

```
Week 1: Phase 1 (Foundation)
Week 1-2: Phases 2 (Baselines) | Phase 4 starts (Writing)
Week 2-3: Phase 3 (Experiments) | Phase 4 continues | Phase 5 (Visualizations)
Week 3-4: Phase 3 finishes | Phase 4 finishes | Phase 5 finishes
Week 4-5: Phase 6 (Integration & Polish)
Week 5-6: Phase 7 (Final Review & Submission)
Week 6-7: BUFFER / Alternative venue submission
```

---
*Last updated: 2026-04-03 after initialization*
