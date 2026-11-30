# Rescue-on-Chip V4 — short poster (English)

**Title:** Rescue-on-Chip V4 — Confidence-Graded Angiographic Perfusion Analysis for Post-Recanalization No-Reflow Research

**Tagline:** Recanalization is not reperfusion — every input gets a result: a finding with a stated confidence, or the exact reason the input cannot support one.

**Problem:** After thrombectomy, some patients keep tissue-level no-reflow despite an open artery, with outcomes like failed
thrombectomy (Ng et al., Stroke 2025).

**Solution:** Upload a DSA run → automatic vessel extraction → TPAI temporal asymmetry index → reliability guardrail
(issue or abstain) → four-colour result + digital-twin "what-if" simulation.

**Key results (measured):**
- **2.1 %** confident errors vs 33.5 % without guardrail (520 held-out synthetic cases)
- **100 %** of unanswerable inputs refused
- **0 / 30** confident errors on blind cases uploaded through the real interface
- **Dice 0.767** (95 % CI 0.748–0.785) vessel segmentation on the official DIAS test split: statistically comparable to the best published result (0.782); two experts agree at 0.82
- **< 0.05 %** digital-twin numerical error
- **92 %** of answerable cases get a result with V5-answer (V4: 71 %), confident errors 0.4 % (synthetic TEST-3)

**Real patients (822 AmTICIS runs, pre-registered):** V4 abstained on 98.5 % of one-sided runs (no valid reference), so the
test is inconclusive; a one-sided index (V5) was not supported (AUROC 0.59). A new one-sided method (**V6**) was
supported on 111 unseen patients: **AUROC 0.72** (95 % CI 0.62–0.81) for poor vs good reperfusion; acquisition length alone scores 0.70, and V6 adjusted for it 0.69 (moderate, single centre,
reperfusion extent, not no-reflow). Using **both views** of the same injection (**V7**) raised this to **AUROC 0.77** (95 % CI 0.73–0.82;
pre-registered cross-validation on 411 injections, +0.07 over one view; frame count alone 0.61).

**Honest limits:** detection validated on synthetic data; mechanism (blood vs vessel) not identifiable from DSA alone;
no clinical validation. Research Use Only.

**Next:** bilateral reperfusion-graded DSA, perfusion-imaging reference, Rescue-on-Chip crossover assay.
