# 09 — Mechanism identifiability report (Experiment D, mandatory falsification)

Generator: v4_synth.generator (independent of the inference code). Microvascular bed: relative flow q = n·r⁴/μ, relative volume v = n·r²
(μ viscosity → blood-associated; r capillary radius → vessel-associated; n open-capillary fraction → obstruction, which can be
blood-borne or vessel-wall). Inverse crime avoided: observations come from the independent generator; inference is the V4 pipeline.

## Group 1 — structurally non-identifiable pairs (q = 0.6, v = 0.7)
Pure vessel-associated (μ = 1, r = 0.926, n = 0.817) vs blood viscosity + obstruction (μ = 1.167, r = 1, n = 0.7).
Same seed → bit-identical images: **10/10** pairs identical.
different mechanisms -> bit-identical DSA -> structurally non-identifiable from DSA.

## Group 2 — same flow, different volume
Leave-one-seed-out nearest-centroid on DSA features (|log AUC ratio|, ΔMTT, ΔTTP), noise 1–2.5×:
3-class accuracy **0.950**; blood (viscosity) vs vessel (constriction) rows: 0.950.
Confusion (rows true, columns predicted; order ['pure constriction (vessel)', 'pure obstruction', 'pure viscosity (blood)']): [[18, 2, 0], [1, 19, 0], [0, 0, 20]].
Even where a volume-sensitive feature separates pure mechanisms *in this generator*, Group 1 shows that mixtures defeat it, and
real DSA volume measures are confounded by projection and overlap. **No real-world mechanism identification is claimed.**

## Platform behaviour
Never assigned RED/YELLOW without independent evidence: **True**
(outputs: {'GREEN': 0, 'GRAY': 80, 'RED': 0, 'YELLOW': 0}). When impairment is detected the dashboard says
"Perfusion impairment suspected — mechanism indeterminate".

**Verdict:** blood- vs vessel-associated mechanisms are NOT identifiable from DSA alone (PASS for the falsification test:
the platform reports ambiguity correctly; FAIL for any claim of DSA-only mechanism identification).
