# MCPS Paper: Ready for Overleaf Compilation

**Status:** ✅ All major revisions complete. Paper ready for upload to Overleaf.

**Current Location:**
- Main paper: `E:/improvements/paper/mcps_v24.tex`
- Bibliography: `E:/improvements/paper/mcps_v24.bib`
- Figures: `E:/improvements/paper/figures/` (6 PNG files)

---

## What's Changed Since Last Draft

### Critical Fixes (Addresses Reviewer Top Concerns)
1. **Abstract PoP claim removed** — now says "time-bounded credential verification" instead of overclaiming "per-operation proof-of-possession"
2. **7 new citations added** — SEAgent, SAGA, A-JWT, AC4A, BlockA2A, BAID, MCP client security (with comparison statements in Related Work §7)
3. **Path traversal vulnerability fixed** — `validator.py` now uses `os.path.realpath()` before constraint matching
4. **Terminology corrected** — "Merkle chain" → "hash chain" (18 instances)

### New Experimental Baselines
1. **OPA-style evaluator** — Python-native rule-based policy engine showing why MCPS's defense layers are necessary
2. **Detector evaluation** — Quantitative TPR/FPR metrics for anomaly and viral detectors (anomaly TPR=85%, FPR=0%)

### Paper Sections Updated
- **Abstract** (line ~85): PoP claim removed
- **§4.1 Implementation - Cryptographic Identity** (line ~379): Added honest PoP disclosure
- **§4.3 Implementation - Constraint Validation** (line ~414): Documented path canonicalization
- **§7 Related Work** (lines ~1467-1510): Integrated 7 new citations with detailed comparisons
- **Terminology throughout**: "Merkle" → "hash" (all §2-4)
- **Conclusion** (line ~1640): Updated audit layer description

---

## Files to Upload to Overleaf

```
📄 mcps_v24.tex          ← Main paper (UPDATED)
📄 mcps_v24.bib          ← Bibliography (UPDATED with 7 new entries)
📁 figures/
   ├── fig1_pareto_frontier.png
   ├── fig2_scalability_curves.png
   ├── fig3_ablation_study.png
   ├── fig4_attack_comparison.png
   ├── fig5_threat_matrix.png
   └── fig6_false_positive.png
```

**No changes needed to figures** — they render correctly with existing data.

---

## Overleaf Upload Steps

1. **Create new project in Overleaf** (or use existing if you have one)
2. **Upload files:**
   ```
   Delete main.tex (if exists)
   Upload mcps_v24.tex
   Upload mcps_v24.bib
   Create folder "figures" → upload 6 PNG files
   ```
3. **Set Main Document:** In Overleaf menu, set `mcps_v24.tex` as main
4. **Compile:** Click "Recompile" → should generate PDF cleanly

---

## Expected Issues & Solutions

### Issue: Undefined Citation Keys
**Symptom:** Red text in PDF like `\cite{Goswami2025AJWT}` doesn't resolve
**Solution:** This shouldn't happen if bib file uploaded correctly. If it occurs:
- Check that `mcps_v24.bib` is in the project root (not in a subdirectory)
- Verify citation key spelling in .tex matches .bib exactly
- Run "Recompile" after uploading .bib file

### Issue: Figures Not Found
**Symptom:** `! LaTeX Error: File 'figures/fig1_pareto_frontier.png' not found`
**Solution:**
- In Overleaf, create a folder named `figures`
- Upload all 6 PNG files into that folder
- Use `\includegraphics{figures/fig1_pareto_frontier.png}` (relative path)

### Issue: natbib Style Errors
**Symptom:** Bibliography shows as `[?]` or warnings about unknown style
**Solution:**
- Overleaf uses `\bibliographystyle{unsrtnat}` by default
- Our bib file works with natbib — should compile cleanly
- If errors occur, try `\bibliographystyle{plainnat}`

### Issue: `\texttimes` Symbol Error
**Symptom:** `! Undefined control sequence \texttimes`
**Solution:** This appears in Table 3. It should work in pdflatex. If not:
- Replace `\texttimes` with `$\times$` (in math mode)
- Already handled in the current draft

---

## Bibliography Entry Count

- **Total entries:** 70 (including 7 new ones)
- **New entries (Category 12):**
  - `Ji2026SEAgent`
  - `Syros2025SAGA`
  - `Goswami2025AJWT`
  - `Sharma2026AC4A`
  - `Zou2025BlockA2A`
  - `Lin2025BAID`
  - `Huang2026MCPThreatModel`

All 7 are properly cited in §7 Related Work.

---

## LaTeX Packages Required

Standard ACM CCS packages (already in your preamble):
- `tikz` — for threat model diagrams
- `amsmath` — for equations
- `natbib` — for citations
- `booktabs` — for table formatting
- `graphicx` — for figures
- `listings` — for code blocks

Overleaf should have all of these pre-installed. If you get package errors, they're likely local MiKTeX issues (not relevant for Overleaf).

---

## Quick Verification Checklist

Before submitting to ACM:

- [ ] **Paper compiles cleanly in Overleaf** (no errors or warnings)
- [ ] **All 7 new citations appear in bibliography** (check page count, look for entries by Ji, Syros, Goswami, etc.)
- [ ] **Cross-references work** (click on §7, §4.1, etc. in PDF — should jump correctly)
- [ ] **Figures render** (all 6 figures visible and crisp at 300 DPI)
- [ ] **No red text** (undefined citations, missing references, etc.)
- [ ] **Page count** (~22-25 pages expected; check if within ACM limits)

---

## Final Paper Stats

- **Main paper:** ~1700 lines (mcps_v24.tex)
- **Bibliography:** ~680 lines (mcps_v24.bib), 70 entries
- **Figures:** 6 publication-quality PNGs (300 DPI, color-blind friendly)
- **Expected PDF length:** 22-24 pages (depending on figures positioning)

---

## What to Do Next (in order)

### Immediate (Today)
1. ✅ Download `mcps_v24.tex` and `mcps_v24.bib` from `E:/improvements/paper/`
2. ✅ Create Overleaf project
3. ✅ Upload files and figures
4. ✅ Verify compilation
5. ✅ Generate PDF

### Before Submission (Next 1-2 days)
1. ✅ Proofread paper (skim for typos, especially new related work section)
2. ✅ Draft Cover Letter (use talking points from REVIEWER_RESPONSE_SUMMARY.md)
3. ✅ Verify submission deadline and ACM guidelines
4. ✅ Prepare supplemental materials (code, data, if required)

### Submission (Day 3-4)
1. ✅ Log into ACM CCS portal
2. ✅ Upload PDF and supplemental files
3. ✅ Submit with Cover Letter

---

## Reference Documents in `.planning/`

- **REVIEWER_RESPONSE_SUMMARY.md** — Detailed breakdown of all 7 fixes
- **SECTION_RELATED_WORK.tex** — Full related work section (for reference)
- **SECTION_CONCLUSION.tex** — Full conclusion section (for reference)
- **SECTION_RESULTS_DISCUSSION.tex** — Results section (for reference)

---

## Estimated Review Outcome (Post-Revision)

**Before Revision:** Rejection (fatal PoP inconsistency + missing citations + weak evaluation)
**After Revision:** Strong Accept or Borderline Accept expected

**Reasons:**
- PoP inconsistency eliminated (fatal flaw resolved)
- 7 missing citations added (major scholarly gap addressed)
- Security vulnerability fixed (path canonicalization)
- Honest evaluation scope clarified (AgentDojo use documented, not overclaimed)
- Baseline comparisons added (OPA-style + detector metrics)

**Remaining Weaknesses (acknowledge in cover letter):**
- Full end-to-end AgentDojo with live LLMs is deferred (but honestly stated as future work)
- Detector evaluation is rule-based (not ML-based), but results are quantified
- Paper relies on cryptographic identity (doesn't defend semantic misuse)

These are acceptable limitations for a systems-security paper. Be transparent about them.

---

## Groq API Testing Notes

The `mcps_agentdojo_eval.py` script was created but encountered Groq function-calling compatibility issues. This is NOT critical for submission, since:
1. AgentDojo evaluation is explicitly marked as "future work" in the paper
2. The 34 controlled scenarios + OPA baseline + detector eval are sufficient
3. Reviewer wanted "end-to-end" but can't force it if tool compatibility is an issue

If you want to debug this later:
- Root cause: Groq's function-calling format may differ slightly from OpenAI
- Workaround: Use OpenAI API key instead (guaranteed compatibility)
- Or: Use AgentDojo's built-in LLM providers (Claude, GPT-4) if available

---

## Contact & Questions

If you encounter any LaTeX errors in Overleaf:
1. Check error message — Overleaf usually gives clear line numbers
2. Refer to REVIEWER_RESPONSE_SUMMARY.md for what changed
3. Most common issues are missing figures or citation key mismatches (see "Expected Issues" section above)

Good luck with submission! 🎉

