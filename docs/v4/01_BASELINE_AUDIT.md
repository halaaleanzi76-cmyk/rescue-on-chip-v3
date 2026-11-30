# 01 — Baseline audit (before V4 modifications)

Date: 2026-11-28. Auditor: Claude (AI coding agent) working in this repository — not an external reviewer.

## Recoverable copies of the previous platform
| Item | Reference |
| --- | --- |
| Live platform (deployed on Render) | branch `main`, commit `3ccb3d3abcf8020833c09fafb1a5fde914c6441f`, tag `v3-baseline-main` |
| Previous research state (C-DeltaR + mechanism fingerprinting) | commit `2e90aeb008284a552df1fbc557c725eac82c98c1`, tag `v3-baseline-research` |
| V4 development branch | `v4/rescue-on-chip-v4` (created from `v3-baseline-research`) |
| Complete archive of the previous state | `C:\Users\huawei\Downloads\RESCUE_ON_CHIP_COMPLETE_PACKAGE.zip` (549 files, built earlier) |

Nothing on `main` was modified; the live site is unchanged; nothing was pushed or deployed.

## Components found
| Area | Components | Status before V4 |
| --- | --- | --- |
| Frontend | React 19 + Vite (`artifacts/rescue-lab`): 3D bench lab, vascular network page, results & sensitivity, runs, compare, validation, model; Arabic/English i18n; Supabase auth | functional (32 browser tests passing) |
| Backend | FastAPI (`artifacts/api-server/main.py`), PostgreSQL store, Supabase token validation, security headers | functional |
| Engines | `simulation/engine.py` (bench-1.0.2: Poiseuille hydraulics, prescribed RC switching transients, wash-out ODE, two-compartment tracer, 2x2 contrasts) | functional; switching model is prescribed (B and C share one equation) |
| Digital twin | `vascular/solver.py` + `vascular/graph.py` (mass-conserving Poiseuille resistor network, 18 segments) | functional, validated (mass residual ~1e-12) |
| Research branches | `experimental/c_deltar` (lumped hydraulic switching model, verdict INCONCLUSIVE); `research/mechanism_fingerprinting` (verdict NO-GO); `research/` compound modules (not routed) | preserved |
| Validation | `validation/suite.py` (24/24 mathematical checks, 9/10 synthetic benchmarks), `REAL_WORLD_VALIDATION_EVIDENCE/` | preserved |
| Datasets | none of DSA imaging; synthetic engine outputs only; PubMed records | — |

## Mock / placeholder / hard-coded items found
- `simulation/engine.py`: B and C switching transients use the same prescribed equation `residual = offset·e^(−wait/τ)`; the A/B/C ranking depends only on the waiting-time parameter (documented in the C-DeltaR report).
- Validation verdicts B (empirical) and C (clinical) are constants by design (`NOT_POSSIBLE`, `NOT_PERFORMED`) — correctly labelled, not fabricated.
- No hard-coded result overlays or precomputed masks existed (no imaging pipeline existed at all before V4).

## Baseline tests (run on the unmodified code)
`scripts\windows\test-all.ps1` — **0 suites failed**: unit suites (engine, visualization, vascular solver/API, research AI, auth, C-DeltaR 13/13, clinical evidence), TypeScript typecheck, Arabic coverage, mathematical verification, live API workflow, visualization API, Playwright 32/32. Elapsed 355 s. Log: `docs/v4/logs/baseline_test_all.log`.

## Baseline hardware
Intel 64 Family 6 Model 140 (8 logical CPUs), 7 GB RAM, Windows 11, Python 3.12.10, Node 26.
