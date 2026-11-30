# 02 — Implementation report (Rescue-on-Chip V4)

Research Use Only. Branch `v4/rescue-on-chip-v4`; V3 preserved (tags `v3-baseline-main`, `v3-baseline-research`; old workspace at `/workspace`).

## What was built
| Component | Files | Notes |
| --- | --- | --- |
| Input readers | `api-server/v4/io_seq.py` | Dependency-free DICOM (uncompressed Implicit/Explicit VR LE), PNG/JPEG sequences, NPZ. Compressed DICOM is refused with a clear message. |
| Engine 1 — vascular extraction | `v4/vision.py`, `v4/models/seg_extratrees.joblib` | Sub-pixel phase-correlation registration; log subtraction (raw) or local-background darkening (declared pre-subtracted); hybrid Frangi + ExtraTrees segmentation trained on DIAS train split only; hemispheric territories; territory curves. |
| Engine 2 — TPAI | `v4/tpai.py` | 5 normalised components (ΔTTP, Δarrival, AUC ratio, wash-in slope ratio, ΔMTT), weights from DEV only; spec in `05_TPAI_MATHEMATICAL_SPECIFICATION.md`. |
| Engine 3 — guardrail | `v4/guardrail.py` | Reliability score (weighted geometric mean of 7 subscores), hard stops (frames, motion, passage, segmentation, reference territory, OOD). |
| Engine 4 — digital twin | `v4/twin.py` (reuses `vascular/solver.py`) | Calibrated relative-flow model; interventions return a range across mechanism hypotheses. DSA→twin input removed after Experiment G (MAE worse than a constant); assumed range used and labelled. |
| Decision | `v4/analyze.py` | Single `decide()` → GREEN / GRAY-suspected-indeterminate / RED / YELLOW / GRAY-abstain. RED/YELLOW only with independent evidence. |
| API | `api-server/main.py` | `GET /api/v4/cases`, `POST /api/v4/cases/{id}/analyze`, `POST /api/v4/analyze`, `POST /api/v4/simulate`. |
| Dashboard | `rescue-lab/src/pages/v4-dashboard.tsx`, `lib/messages/v4.ts` | Viewer (play, frame slider, raw/processed, vessel overlay, flow-timing map), result card, simulate card, bottom bar, evidence panel; EN/AR; cases 1–4 labelled SYNTHETIC. |
| Synthetic generator | `api-server/v4_synth/` | Independent of the analysis code (no inverse crime); realistic skull background, perturbations, DICOM writer. |
| Evaluation | `api-server/v4_eval/` | Seed-separated sets, calibration, frozen evaluation, experiments A–I, blind set, benchmark, doc generator, AmTICIS study. |
| Tests | `rescue-lab/e2e/v4.spec.ts` (+ patched V3 specs) | Playwright (msedge). |

## Process controls
- Config frozen and committed before each test (`v4-frozen-1/2/3`); final SHA `cf5dea4c…5ac`.
- Failures recorded before fixes (`evidence/failures_found_before_fix.json`); fresh test set (TEST-2) after fixes.
- Real-data study pre-registered and committed (`AMTICIS_PREREGISTRATION.md`, amendments 1–2) before analysis.

## Known gaps
Segmentation Dice 0.62 (< 0.80 target); compute latency 3.2 s median (> 3 s target); detection validated on synthetic data
only; mechanism not identifiable from DSA; no clinical validation.
