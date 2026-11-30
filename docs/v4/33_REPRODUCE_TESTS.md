# 33 — Reproducing every test and experiment

Research Use Only. Windows, from the repository root, branch `v4/rescue-on-chip-v4`. Python = `.venv\Scripts\python.exe`.
All V4 evaluation commands run from `artifacts\api-server`. Machine used: 8 cores, 7.8 GB RAM (3 workers to avoid out-of-memory).

## 0. Full regression suite (V3 + V4)
```
powershell -ExecutionPolicy Bypass -File scripts\windows\test-all.ps1
```
Expected: `0 suite(s) failed` (last run: 37 browser tests passed, 4 on-demand capture specs skipped — `docs/v4/logs/v4_test_all.log`).

V4 interface only (platform running via `.\start.ps1`):
```
cd artifacts\rescue-lab
npx playwright test e2e/v4.spec.ts --project=desktop
```

## 1. Confirm the frozen configuration
```
certutil -hashfile artifacts\api-server\v4\config.json SHA256
```
Must print `cf5dea4c2a4922affe51c561d3b77410a39fb43f4dca626a2824c05ef34455ac` (v4-frozen-3).

## 2. Data
- DIAS (CC BY 4.0) → `C:\Users\huawei\Downloads\rescue-on-chip-data\DIAS` (md5 of archive `2277289b947e0ff79f557c481768f622`). See `04_DATASET_PROVENANCE.md`.
- AmTICIS (CC BY-NC-ND 4.0, Zenodo 17790966) → `...\rescue-on-chip-data\AmTICIS_download\AmTICIS.zip` (md5 `34b7ac6ae212da752ce3a2f3704ea12e`). Not redistributed.
- Synthetic sets are regenerated deterministically from seeds (DEV 10000+, DEVHARD 20000+, TEST 50000+, TEST2 60000+, BLIND 90000+).

## 3. Experiments (`cd artifacts\api-server`)
| Experiment | Command | Output (`docs/v4/evidence/`) |
| --- | --- | --- |
| Segmentation model training (DIAS train split only) | `python -m v4_eval.train_seg` | `v4/models/seg_extratrees.joblib`, `logs/train_seg.json` |
| A Segmentation on real DIAS test | `python -m v4_eval.exp_segmentation` | `exp_A_segmentation.json`, `segmentation_examples/` |
| B TPAI controlled curves | `python -m v4_eval.exp_tpai_curves` | `exp_B_tpai_curves.json` |
| Synthetic sets (stage 1, cached) | `python -m v4_eval.synth_sets dev` (then `devhard`, `test2`) | `cache/*.json` |
| Calibration (DEV + DEVHARD only) | `python -m v4_eval.calibrate` | `calibration.json` → frozen into `v4/config.json` |
| C/F/G Frozen evaluation (once) | `python -m v4_eval.evaluate test2` | `test2_*_FINAL.*`, `10/11/12_*.csv`, figures |
| D Mechanism identifiability | `python -m v4_eval.exp_identifiability` | `exp_D_identifiability.json` |
| E Digital-twin numerics | `python -m v4_eval.exp_twin` | `exp_E_twin.json` |
| H Latency | `python -m v4_eval.benchmark` | `13_BENCHMARK_RESULTS.json` |
| I Blind set (generate) | `python -m v4_eval.make_blind` | `blind_inputs/` |
| I Blind set (through the real UI) | `cd ..\rescue-lab; $env:BLIND=1; npx playwright test e2e/v4-blind.capture.spec.ts --project=desktop` | `blind_results.json`, `blind_screenshots/` |
| AmTICIS real-data study (pre-registered) | `python -m v4_eval.amticis run <AmTICIS.zip>` then `python -m v4_eval.amticis analyze` | `amticis_runs.jsonl`, `amticis_results.json` |
| Speed-up identity check | see `speedup2_verification.json` | — |
| Evidence documents 06–09, 14, 15, 28 | `python -m v4_eval.write_docs` | `docs/v4/*.md`, `28_POSTER_METRICS.json` |

## 4. Screenshots and demo
```
cd artifacts\rescue-lab
$env:CAPTURE=1; npx playwright test e2e/v4-screenshots.capture.spec.ts --project=desktop
$env:CAPTURE=1; npx playwright test e2e/v4-demo-video.capture.spec.ts --project=desktop
```

## Integrity notes
- Re-running `calibrate` or editing `v4/config.json` changes the SHA; results are then no longer v4-frozen-3.
- Test sets were evaluated once per freeze; the TEST-1 failures and fixes are logged in `failures_found_before_fix.json`.
- Timings depend on the machine and on background load; sleep/hibernation invalidates maximum-latency values.
