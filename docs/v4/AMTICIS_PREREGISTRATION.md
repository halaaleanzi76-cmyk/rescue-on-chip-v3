# AmTICIS real-data study — pre-registered plan (written and committed BEFORE any AmTICIS image or label was analysed)

Date: 2026-11-28. Configuration under test: **v4-frozen-3** (SHA-256 `cf5dea4c2a4922affe51c561d3b77410a39fb43f4dca626a2824c05ef34455ac`),
unchanged. No parameter, weight or threshold will be tuned on AmTICIS.

## Data
AmTICIS (Zenodo record 17790966; Xu W et al., *Med Image Anal* 2025, doi:10.1016/j.media.2025.103508), CC BY-NC-ND 4.0,
downloaded with the user's approval. Used for non-commercial research analysis only; no modified copy of the data is shared.
Labels: expert mTICI reperfusion grades (as provided). mTICI grades the **extent of reperfusion** of the treated territory; it is
**not** a no-reflow reference standard. Results will be reported as a real-image plausibility study, not clinical validation.

## Known risk stated in advance
Post-thrombectomy runs are usually unilateral injections; the contralateral hemisphere may not opacify, so V4's
reference-territory check is expected to refuse many runs. Refusal is the designed behaviour and will be reported as such.

## Primary questions and decision rules
1. **Guardrail behaviour on real runs**: proportion issued vs abstained, with reasons. No pass/fail rule (descriptive).
2. **Plausibility of TPAI**: among runs where V4 issues a result, does TPAI separate poor reperfusion (mTICI 0–2a) from good
   reperfusion (mTICI ≥ 2b)?
   - SUPPORTED: AUROC ≥ 0.70 and 95 % bootstrap CI lower bound > 0.50, with ≥ 30 issued runs containing ≥ 10 of each group.
   - NOT SUPPORTED: AUROC CI includes 0.50 with ≥ 30 issued runs (≥ 10 per group).
   - INCONCLUSIVE: fewer than 30 issued runs or fewer than 10 per group.
3. **Comparison**: the same analysis for Δarrival and ΔTTP on the same issued runs (TPAI is not expected to beat them).
4. **Segmentation**: no masks are expected in AmTICIS; if none, segmentation is not evaluated here.

## Analysis rules
- One analysis run with the frozen configuration; all runs reported (no exclusion except unreadable files, counted).
- If view/sequence metadata require assumptions (frame rate, subtraction), they are fixed in the loader before outputs are
  inspected and documented here as amendments with a timestamp.
- Patient-level grouping is used for bootstrap if patient identifiers exist; otherwise run-level, stated as a limitation.
