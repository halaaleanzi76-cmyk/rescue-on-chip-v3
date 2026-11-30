# 03 — Rescue-on-Chip V4 architecture

Research Use Only. Software-only prototype.

```
Browser (React) — V4 dashboard  ──JSON (base64 file)──►  FastAPI /api/v4/*
   viewer · result · SIMULATE TREATMENT · cases                │
                                                               ▼
                         v4/io_seq.py   DICOM (uncompressed) / PNG-JPG sequence / NPZ → frames + times + metadata
                                                               │
                         v4/vision.py   ENGINE 1  registration → subtraction → denoise → enhancement →
                                        hybrid vessel segmentation (Frangi features + ExtraTrees trained on DIAS) →
                                        territories → temporal curves → time-to-peak colour map → previews
                                                               │
                         v4/tpai.py     ENGINE 2  features (AT, TTP, WIS, AUC, MTT, WO) → TPAI in [0,1] → reference validity
                                                               │
                         v4/guardrail.py ENGINE 3  timing · motion · SNR · passage · segmentation · reference · OOD → reliability 0–100, issue/abstain
                                                               │
                         v4/analyze.py   decision: GREEN / GRAY (abstain or mechanism indeterminate) / RED / YELLOW (only with independent non-DSA evidence)
                                                               │
                         v4/twin.py     ENGINE 4  0D Poiseuille network (reuses vascular/solver.py): calibrate each mechanism hypothesis to the
                                        DSA-estimated relative flow → hypothetical intervention → range across hypotheses
```

| Module | File | Notes |
| --- | --- | --- |
| Input | `artifacts/api-server/v4/io_seq.py` | dependency-free DICOM reader (Implicit/Explicit VR Little Endian). Compressed or per-frame DICOM is first converted by `artifacts/api-server/dicom_compat.py` (pydicom + GDCM) in the upload endpoints |
| Engine 1 | `v4/vision.py` | classical CV + small supervised pixel classifier (`v4/models/seg_extratrees.joblib`, trained on DIAS training split, threshold from DIAS validation) |
| Engine 2 | `v4/tpai.py` | equations in `05_TPAI_MATHEMATICAL_SPECIFICATION.md` |
| Engine 3 | `v4/guardrail.py` | reliability score is not a diagnostic probability |
| Decision | `v4/analyze.py` | single `decide()` function used by API, calibration and evaluation |
| Engine 4 | `v4/twin.py` | reuses the validated platform solver |
| Frozen configuration | `v4/config.json` | weights, thresholds, OOD statistics (development data only) |
| API | `main.py` → `/api/v4/cases`, `/api/v4/cases/{id}/analyze`, `/api/v4/analyze`, `/api/v4/simulate` | no login required for the research demo |
| UI | `artifacts/rescue-lab/src/pages/v4-dashboard.tsx` | primary dashboard at `/`; previous tools under `/workspace` |
| Synthetic generator | `artifacts/api-server/v4_synth/generator.py` | independent forward model (no imports from `v4/`) |
| Evaluation | `artifacts/api-server/v4_eval/*` | calibration, test evaluation, experiments A–I |

Preserved and reused: digital-twin solver (`vascular/`), original engine and 2x2 framework (`simulation/`), validation suite, C-DeltaR and mechanism-fingerprinting research, authentication and database, the previous tools (now the Research Workspace).
