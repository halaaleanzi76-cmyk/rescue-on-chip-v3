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

## Amendment 1 — 2026-11-28 06:27 (format inspected from local zip headers and ONE file header; no V4 output computed or viewed)
Facts observed: files are `AmTICIS/NNNN_<grade>_<view>[#before|#after]_anon.nii.gz`, float32 NIfTI, 38 frames per run on the
first NIfTI axis, 512×512 or 800×800 pixels; pixdim = 1 (no timing stored); uniform grey background with dark vessels,
i.e. already subtracted. Grades in filenames: T0, T1, T2A, T2B, (T2C), T3. Views: C (frontal/AP) and S (lateral).

Fixed before any analysis:
1. **Input mode:** `presubtracted = True` (declared, as V4 requires).
2. **Frame rate:** unknown → V4's existing built-in default for undated image sequences, **4 frames/s** (not chosen for
   AmTICIS). Limitation: Δarrival/ΔTTP rankings are invariant to this scale; TPAI and the timing guardrail are not.
3. **Primary analysis = view C only** (V4's left/right territory comparison is only meaningful on a frontal view).
   View S runs are processed too and reported separately as descriptive (expected to be inappropriate input).
4. **Binary label:** poor = T0, T1, T2A; good = T2B, T2C, T3.
5. **No exclusion** (all runs in the zip, both train/val split members; V4 was never trained on AmTICIS).
6. **Bootstrap:** no patient identifiers; consecutive #before/#after runs are treated as one cluster; otherwise run-level.
7. **Axis order:** frames = NIfTI axis 1 (time), images oriented as stored (no flip); same for every run.

## Amendment 2 — 2026-11-28 06:28 (orientation; still no V4 output computed)
Inspection of the darkest-over-time image of the first three C-view runs showed the stored arrays are rotated 90°
(carotid entering from the right edge). Item 7 is replaced: each frame is **transposed** (array[:, :, t].T), which gives the
standard frontal orientation (inflow at the bottom) for all three. One fixed rule for every run; no per-run adjustment.
The same images confirm the risk stated in advance: unilateral injections with one hemisphere opacified only.

## Amendment 3 — 2026-11-28 15:19 (execution note; no analysis rule changed)
After 80 of 822 runs the analysis process was stopped and resumed (the script skips completed runs) on a faster
`v4/vision.py` (thread parallelism). Configuration unchanged (same SHA). The new code was verified to give bit-identical
extraction and decision outputs on 36 inputs (`evidence/speedup2_verification.json`); the only arithmetic change is that
forest probabilities are summed in fixed tree order (equal to sklearn single-thread), a difference of at most ~1e-16
versus the threaded sum. Part-1 log: `logs/amticis_run_part1.log`.

## Amendment 4 — 2026-11-28 16:05 (analysis-time parsing; no V4 output viewed against labels yet)
The runner's filename pattern missed the phase `#middle` (8 cases × 2 views), leaving their grade empty. The analysis step
re-parses grade/view/phase from the filename with the corrected pattern, and patient clusters use the before → middle →
after rule of V5 amendment 1 (`AMTICIS_V5_PREREGISTRATION.md`). The pipeline outputs themselves are unaffected.
