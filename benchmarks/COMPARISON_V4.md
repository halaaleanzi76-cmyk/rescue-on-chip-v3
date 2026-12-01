# Rescue-on-Chip V4: before / after comparison

| | Baseline | After |
|---|---|---|
| Snapshot | `benchmarks/v4_baseline.json` | `benchmarks/v4_after.json` |
| Git commit | `6b6b844` (main) | `6f3ff8e` (branch `v4/evidence-and-engine`) |
| Engine | `bench-1.0.2` | `bench-1.2.0` |
| Validation suite | `validation-suite-1.0.0` | `validation-suite-1.3.0` |
| Environment (both) | Python 3.11.9 · NumPy 2.4.6 · SciPy 1.17.1 · scikit-learn 1.9.1 · RDKit 2026.09.3 | same |
| Dataset SHA-256 (both) | `ab191dcc466e466f70612faa0dcdfd0a713b0a1826fc1b89d8345d47cb228f0f` (PubChem AID 1288, 773 records, 42 active) | same |

Both snapshots come from `scripts/benchmark.py`, with every random state pinned. Status labels: **IMPROVED** and **REGRESSED** follow each metric's own direction. **UNCHANGED** means bit-identical or the same verdict. **NEW** means the item did not exist before. **CHANGED** is a change with no better direction.

---

## 1. Validation page, category B (Task 1)

| Item | Before | After | Status |
|---|---|---|---|
| B status | `NOT_POSSIBLE` (hard-coded sentence) | `FAIL`, 1 of 2 pre-registered studies pass. Derived at run time from `REAL_WORLD_VALIDATION_EVIDENCE/outputs/` | CHANGED (now evidence-based) |
| S1 Poiseuille 1846 | not shown | **PASS**. S1-a +0.23 / +0.25 / +0.28 % (bias +0.25 %), S1-b +0.35 %, S1-c max \|e\| 0.81 %. Pre-registered limit 5.83 % (U, k = 2) | NEW |
| S2 Büker et al. 2026 | not shown | **FAIL**. M1 +42.9 / +41.3 % (En 3.58 / 3.66), M2 −11.9 / −12.9 % (En 1.28 / 1.52). Limit En ≤ 1 for both systems. Cause shown: a model-form limitation, not a numerical bug (square-duct fRe 56.9 vs 64 for a circle) | NEW |
| V verification (11 analytic checks) | not shown | 11/11, worst relative error 5.4 × 10⁻⁶. Labelled as supporting verification, **not** counted as B | NEW |
| Evidence integrity | — | The files are checked against `outputs/SHA256SUMS.txt`, and each stated verdict is re-derived from its own numbers. Any mismatch turns B into FAIL with a warning | NEW |
| "Verification and synthetic benchmarks are not evidence of experimental agreement or clinical validity" | shown | still shown | UNCHANGED |
| C clinical validation | `NOT_PERFORMED` | `NOT_PERFORMED` | UNCHANGED |
| Languages | EN / AR | EN / AR for every new string; RTL layout checked in a browser | UNCHANGED |

No number on the page is typed into the code. All of them are read from the evidence files.

## 2. Validation suite runtime and cache (Task 2)

| Item | Before | After | Status |
|---|---|---|---|
| Visit with a warm server | an in-memory cache per engine version, lost on restart | disk cache keyed by a SHA-256 fingerprint (versions, libraries, every engine/suite source file, the evidence files, the regression baseline): **0.02–0.04 s** | IMPROVED |
| Cold run, or "Re-run all tests now" | 4.75 s (34 checks) | 6.27–6.40 s (44 checks) | REGRESSED (10 more checks); cached visits avoid it |
| Cache after a code or evidence change | survived a code change if the version string was unchanged | voided. If the code on disk changes while the server runs, the suite still runs but the result is never cached under the new key | IMPROVED |
| Page states "executed, not pre-recorded" and when | "Run at …" | also: "Executed by this server at … and served from its cache for code fingerprint …" | IMPROVED |

The cache lives in `.runtime/` (git-ignored), so a served result is always one this server executed itself.

## 3. Model: single scaffold-held-out test (Tasks 3–4)

The test set is 157 compounds with **10 actives**, and the split is the same before and after. A difference this size on 10 actives cannot establish a model change by itself; §4 has the paired test. The intervals below are 95 %: Wilson for precision, recall and specificity, and 2000 seeded percentile-bootstrap resamples of the test compounds for the rest. Compounds, not scaffolds, are resampled, so the bootstrap intervals are if anything too narrow.

| Metric | Before (random forest) | After (extra trees) | Status |
|---|---|---|---|
| Algorithm chosen by the existing rule (development scaffold-CV mean fold PR-AUC) | random_forest (0.121) | extra_trees (0.140; RF 0.121, LR 0.112) | CHANGED |
| PR-AUC | 0.393 | **0.427 [0.116, 0.733]** | IMPROVED (point); intervals overlap heavily |
| ROC-AUC | 0.700 | 0.709 [0.470, 0.909] | IMPROVED (point) |
| Brier (raw score) | 0.0617 | 0.0610 [0.039, 0.087]; prevalence baseline 0.0598 | IMPROVED (point), **still worse than the prevalence baseline** |
| Precision at the F1-optimal threshold | 0.133 | 0.308 [0.127, 0.576] | IMPROVED |
| Recall at that threshold | 0.600 [0.313, 0.832] | 0.400 [0.168, 0.687] (TP 6 → 4) | REGRESSED |
| Specificity | 0.735 [0.658, 0.799] | 0.939 [0.888, 0.967] | IMPROVED |
| F1 | 0.218 | 0.348 [0.091, 0.571] | IMPROVED |
| precision@5 / @10 / @20 | — | 0.80 [0.20, 1.00] / 0.40 [0.10, 0.80] / 0.20 [0.05, 0.40] | NEW |
| enrichment@5 / @10 / @20 (test prevalence 0.064) | — | 12.6× [2.9, 20.9] / 6.3× [1.4, 11.4] / 3.1× [0.9, 5.9] | NEW |
| `bootstrap_pr_auc_ci95` | — | [0.116, 0.733] | NEW |
| Reliability gate | **FAILING** (not eligible) | **FAILING**, decision text verbatim identical | UNCHANGED (as required) |
| Training wall time (temp dir) | 16 s | 33 s | REGRESSED (one more candidate model, plus the bootstrap) |

Precision@k shares compounds tied at the cut-off evenly, so the value never depends on input order. Every existing metric key is kept.

### 3a. Stored model (final pass, Task A)

The model was retrained through `research.training.train_model()`, the function the app's training job calls, and stored in `research/models/`. It ran with `force_refresh=False`, so it trained on the pinned, hash-verified snapshot (SHA-256 `ab191dcc…`) that every benchmark here used, not on a fresh download.

| Item | Result |
|---|---|
| Algorithm selected by the existing rule | **extra_trees** (`ExtraTreesClassifier`): development scaffold-CV mean fold PR-AUC 0.140 vs RF 0.121 and LR 0.112. This is the same choice Task 3 measured, so there was nothing to investigate |
| Stored as | `e-selectin-aid1288-ab191dcc46-scaffold-f2437156` (model SHA-256 `97de2457…`); the previous random-forest model `…-d25e8ff0` is kept for provenance |
| Loaded by `research.service` | the newest hash-verified manifest, i.e. the extra-trees model |
| Test metrics | identical, key by key, to the table above (`benchmarks/v4_after.json`): PR-AUC 0.427 [0.116, 0.733] · ROC-AUC 0.709 [0.470, 0.909] · precision@5/10/20 0.80 [0.20, 1.00] / 0.40 [0.10, 0.80] / 0.20 [0.05, 0.40] · enrichment@5/10/20 12.6× [2.9, 20.9] / 6.3× [1.4, 11.4] / 3.1× [0.9, 5.9] · Brier 0.0610 [0.039, 0.087] (prevalence baseline 0.0598) |
| Reliability gate | **FAILED**, wording identical to before |

**Limitation:** no route in the running site serves this model. The `/api/ai/*` research endpoints were removed in the earlier "platform-only" release (`/api/ai/overview` returns 404), and no page calls `research.service`. Retraining therefore changes what is stored and what the service would load, but nothing a user can reach in the current site.

## 4. Paired test: random forest vs extra trees, 40 scaffold folds (Task 3)

`scripts/paired_classifiers.py` → `benchmarks/v4_paired_classifiers.json`. It runs StratifiedGroupKFold(5) by scaffold, split seeds 0–7, over the full dataset, using both production factories.

| Quantity | Measured here | Quoted in the brief |
|---|---|---|
| Mean PR-AUC, RF → ET | 0.227 → **0.250** | 0.236 → 0.261 |
| Mean paired difference | **+0.023**, bootstrap 95 % CI [+0.003, +0.043] | +0.025 |
| Wilcoxon signed-rank, two-sided | **p = 0.020** (W = 238) | p = 0.010 |
| Folds where ET wins | **27 / 40 (67.5 %)**, no ties | 68 % |
| enrichment@10 (fold mean) | RF 3.61×, ET 3.79× (both > 1 in 39/40 folds) | — |

The direction holds, but the measured effect is slightly smaller and the p-value is twice the one quoted. The run is deterministic: it reproduced to all digits. **Caveat:** folds from different split seeds share compounds, so the 40 differences are not independent. The p-value and the fold-bootstrap interval are therefore optimistic, and the evidence for ET is moderate rather than strong.

## 5. Engine regression with the new options off (Tasks 5–6)

`scripts/engine_regression.py` (logic in `validation/regression.py`) replays every configuration stored in the baseline: defaults plus three seeded variants covering extreme offset, narrow and viscous channels, and wide channels with rescue. It also replays the default vascular solve. It compares every numeric output with the correction off and the cross-section circular.

| Check | Result |
|---|---|
| Numeric values compared | 54,557 |
| Bit-identical | **54,557 (100 %)** |
| Maximum relative / absolute deviation | **0 / 0** (requirement ≤ 1 × 10⁻⁹) |
| Strings and flags compared | 13,880, all unchanged |
| Expected to differ, reported rather than hidden | `model_version` (bench-1.0.2 → 1.2.0), `fingerprint` (hashes version + config), `config` (5 new inputs at their defaults) |
| Added output keys | `viscosity_used_mpas`, `rheology`, `geometry` |

The same check now runs inside the validation suite as an A check, so any future change that moves the circular path is reported on the page.

## 6. New engine options and their checks (Tasks 5–6)

| Item | Result | Status |
|---|---|---|
| Fåhræus–Lindqvist option (Pries 1992 in vitro), off by default | Applied per tube (nominal, each virtual chip, narrowed and rescued vessels). With it on, `viscosity_mpas` must be plasma (0.9–1.6 mPa·s), and whole blood is rejected with the reason. The readout shows the apparent viscosity used (e.g. 2.454 mPa·s for 1.2 mPa·s plasma in a 50 µm tube) | NEW |
| Rheology checks | f_FL → 1 (\|f − 1\| = 9 × 10⁻¹¹ at 10 mm); η rises with D over 7–1978 µm and with H (0 violations); whole blood rejected; plasma accepted with exact Poiseuille (rel. err 0); off = entered viscosity | NEW, 6/6 PASS |
| Rectangular cross-section, circular default | Calls `validation_common.py::rect_resistance_si`, the one implementation, with 1000 odd terms. Rejected in combination with the Fåhræus–Lindqvist fit (circular tubes only) | NEW |
| Rectangular checks | Square duct fRe 56.908 (rel. err 5.4 × 10⁻⁶); series converged (1000 vs 10,000 terms, 0); parallel-plate limit at aspect ratio 400 (6 × 10⁻⁷); circular path = baseline (0) | NEW, 4/4 PASS |
| Category A | 24/24 → **34/34** | IMPROVED (coverage) |
| Category S | 9/10, the same documented failure (interaction contrast under 3 % chip variability) | UNCHANGED |
| The 34 checks that existed before | all 34 values and verdicts identical | UNCHANGED |

One finding came out of this work. The series-convergence check, with its 10⁻¹² tolerance fixed before the run, **failed first**: the evidence helper's default of 100 odd terms leaves a truncation error of 1.2 × 10⁻¹⁰. The tolerance was kept. Instead, the engine now passes `nmax = 2001` (1000 terms) to the same function.

## 7. S2 before and after (Task 6)

| | Before | After |
|---|---|---|
| `run_S2_buker2026.py`, re-run **unchanged** | M1 +42.9 / +41.3 % (En 3.58 / 3.66), M2 −11.9 / −12.9 % (En 1.28 / 1.52): **FAIL** | **Identical**: largest relative change 9.6 × 10⁻¹⁴ (library versions); **FAIL** |
| Why the unchanged script cannot change | — | It enters the square channel through a circular radius (M1, M2) by design. The new engine option is never called. The pre-registered protocol and tolerances were not touched |
| S2-R: the same data and the same En ≤ 1 rule through the engine's rectangular path (`run_S2R_posthoc_rect_engine.py`) | — | MIC −0.23 % (En 0.02), Cetoni −1.35 % (En 0.15): within tolerance. **Post-hoc and not pre-registered.** The outcome was known in advance, because the engine uses the same series as S2's reference (they differ by 1.2 × 10⁻¹⁰). It shows the engine can now express the geometry. It is **not** independent evidence |
| S2 verdict on the page | (not shown) | **FAIL** (pre-registered), with its model-form cause. S2-R is shown in a separate block titled "Engine improvement, not validation evidence", with no verdict badge |
| Category B | NOT_POSSIBLE | **FAIL, 1/2**. Post-hoc runs never count toward B |

The pre-registered S2 outputs were left exactly as committed (all checksums verify). The re-run copy is in `benchmarks/S2_rerun_v4/`. S2-R's output checksum was appended to `outputs/SHA256SUMS.txt`, and a dated addendum was added to the evidence README.

---

### 7a. Presentation decision for S2-R (final pass, Task B)

**Decision:** the rectangular cross-section is an engine improvement, not validation evidence. Category B stays at **1 of 2**.

**Reasoning.** Validation evidence must be able to fail independently of the model. S2's "exact rectangular formula agrees with the data" was independent of the engine only while the engine did not contain that formula. S2-R now computes the engine's resistance with the same function S2 used as its reference (they agree to 1.2 × 10⁻¹⁰), so the agreement was guaranteed before the run. In addition, S2-R was written after S2 failed (it is not pre-registered), and its outcome was known in advance. Counting it would turn a documented failure into a pass by moving the reference into the model.

What the page shows, in English and Arabic, inside the existing category-B section:
- **S1 PASS**, marked as the independent evidence. The raw tube-A points are off by 0.23–0.28 %, and the largest error in any S1 test is 0.81 %, against the pre-registered 5.83 %.
- **S2 FAIL**, with its cause: a model-form limitation, because a circular-tube formula cannot represent a square duct (fRe 56.9 vs 64), not a numerical bug.
- Below both, separated and labelled **"Engine improvement, not validation evidence"**: the rectangular option was added, and S2-R gives MIC −0.23 % (En 0.02) and Cetoni −1.35 % (En 0.15). It states that this does not count because the reference is the same formula, the run was not pre-registered, and it does not contribute to category B.

Every number on the page is computed from the evidence files at run time. The pre-registered S2 outputs are unchanged, and their checksums verify.

## 8. Summary

**Improved**
- The validation page reports what the evidence shows instead of "not possible": S1 passes, S2 fails, and the cause and limits are stated. Every number is read from checksummed files at run time.
- Repeat visits to the validation page take 0.02–0.04 s instead of a 5–6 s block. The cache cannot outlive a code or evidence change.
- On repeated scaffold folds, extra trees beat random forest in PR-AUC by +0.023 (CI [+0.003, +0.043], p = 0.020, optimistic). The model is now also reported as a ranker: enrichment@10 is 6.3× on the held-out split, with an interval beside every estimate.
- The engine can model blood rheology (Fåhræus–Lindqvist) and rectangular channels, with 10 new verification checks, and the circular default path is bit-identical to before.

**Unchanged**
- The reliability gate is still failing, with the same wording. Its stated facts remain true: Brier 0.0610 is still not below the prevalence baseline of 0.0598, and the test still has 10 actives.
- Category S keeps its documented 9/10. C stays NOT_PERFORMED.
- S2's pre-registered verdict stays FAIL, and category B is FAIL (1/2).
- The network, washout, tracer and pressure-transient parts are still not validated against measured data.

**Worse, or unresolved**
- Cold validation runs take 6.3 s instead of 4.75 s, and training takes 33 s instead of 16 s.
- At the F1-optimal threshold, recall fell from 0.60 to 0.40 (6 → 4 of 10 actives found). This is a threshold trade-off on 10 actives, and the intervals overlap.
- The paired result is weaker than the brief stated (p = 0.020 vs 0.010; +0.023 vs +0.025), and its independence assumption is violated.
- S2-R shows that the engine can represent the channel. It is not new independent evidence, and it does not change any verdict. A genuinely blind test of the rectangular path needs a second rectangular-channel dataset.
- The stored model is now extra trees, but no route in the current site serves any model (the research endpoints were removed earlier), so Tasks 3 and A have no user-visible effect.
- The Arabic for new strings was written for this change and should be read by a native speaker.
- `research.test_ranking_metrics` takes about 40 s (four bootstrap runs of 2000).

**Found and fixed along the way:** a server process running old code could have cached its result under the new code's fingerprint; the series truncation described in §6; and the JSON report no longer matching the API record after the contract change (caught by `check_simulation_workflow.py`).

## 9. Category R: regression against the previous build (deploy pass)

The comparison with `benchmarks/v4_baseline.json` has moved out of category A into its own category, **R · Regression against the previous build** (validation suite 1.4.0). A says the equations are implemented and solved correctly, which must hold on any machine. A comparison with a stored file only says this build matches an earlier one, and that legitimately depends on the environment.

- **A is now 33/33.** Its 34th check was the one that moved. Every remaining A check compares against an analytic or independent reference. In a second environment (Python 3.13, NumPy 2.5.5, SciPy 1.18.1, Windows) all 33 still pass. The tightest margin is the statistical uncertainty-propagation check, at 60 % of its tolerance; every other check uses at most 6 % of its tolerance, or holds exactly by construction.
- **R has 2 checks**, and the 1e-9 tolerance is unchanged. The first: every number within 1e-9 relative. The second, new: no engine output is missing, and no text or flag has changed. Before this, missing outputs or changed text did not fail the suite's check. The library versions stamped into each run are now reported in R's environment comparison (baseline vs this server: Python, NumPy, SciPy, pandas, platform) rather than counted as an engine change. The page says a mismatch there means a different build environment, not a mathematical error.
- **R is still a build gate.** `scripts/engine_regression.py` now runs as its own step in `test-all.ps1`, since verdict A no longer covers it.
- **Correction to the deploy-pinning commit (`b4ebc3f`).** That commit said the drifted library versions would have made A fail on the live site. That failure came from `engine_regression.py`, which also failed on the library-version strings. The suite's own check compared only the largest numeric deviation (3.5e-10, within 1e-9), so the page would most likely have shown A as passing. The version pins remain correct, because they keep R comparable. But the stated reason was overstated.

## Test results on the final commit

`scripts/windows/test-all.ps1` on `6cd088b`: **0 of 20 suites failed**. That covers 11 unit-test modules (including auth, with the local PostgreSQL running), the clinical-evidence importer tests, typecheck, Arabic coverage of engine text, the verification runner, both live API checks, and Playwright (39 passed; the 12 capture specs skip by design).

The first run after retraining had one failure: the Arabic-coverage check found that the new algorithm name `extra_trees` had no Arabic display text. It was added, listed for review, and the whole suite re-run.

The verification runner rewrites `REAL_WORLD_VALIDATION_EVIDENCE/results/`. Those files were restored to their committed state, which is the record of the earlier suite (see the evidence README).
