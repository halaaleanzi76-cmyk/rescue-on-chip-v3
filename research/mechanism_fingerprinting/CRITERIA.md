# Pre-registered decision criteria — Mechanism Fingerprinting (written BEFORE any analysis was run)

Direction: can mechanisms that give the SAME total perfusion be told apart using (i) an independent reference-fluid
measurement, (ii) spatial per-channel measurements, (iii) controlled pressure / fluid switching and recovery responses?

Scope: a cell-free hydraulic question only. No biological, diagnostic or clinical claim is made or tested.
The existing Rescue-on-Chip invention, engine and evidence are not modified.

## Measurement sets compared (same synthetic chips, same noise model, same classifier)
- S1 bulk flow only (one pressure, test fluid)                         — negative control for information content
- S2 conventional 2x2 crossover: + reference-fluid flow                 — the existing design
- S3 pressure–flow analysis: S2 at 4 pressures, both fluids             — strong existing (microfluidic rheometry)
- S4 S2 + tracer mean transit time (central volume principle)           — strong existing (indicator dilution)
- S5 spatial imaging snapshot: per-channel flow + diameter, + S2        — strongest existing
- S6 PROPOSED imaging-free fingerprint: S3 + transit time + recovery after a high-pressure / flush challenge
- S7 imaging + the same recovery challenge                              — strongest existing + challenge

## Classifier
Likelihood model selection on physically derived features (no machine learning): for each candidate mechanism, fit its
severity on a pre-computed grid, choose the minimum chi-square (+ BIC penalty for 2-parameter classes).

## Decision rules
- **GO** only if ALL hold:
  1. S6 reaches balanced accuracy >= 0.90 at nominal noise, AND
  2. S6 resolves at least one mechanism pair that S5 (imaging + crossover) cannot (pairwise accuracy < 0.70 for S5,
     >= 0.90 for S6), AND
  3. the information that resolves that pair is not just a known principle (central volume / indicator dilution,
     microfluidic rheometry, crossover with a reference fluid, simple flush-recovery), per the prior-art review.
- **NO-GO** if S5 or S7 matches or beats S6 on every pair (no meaningful advantage over strong existing methods), or if
  every advantage of S6 traces to a known principle.
- **INCONCLUSIVE** otherwise (e.g. S6 useful only where imaging is unavailable — an engineering niche, not a novel capability).

Pairs that are structurally non-identifiable under ALL measurement sets are reported as such and excluded from GO.
Negative controls: healthy chips must be classified healthy (>= 0.95); identical-hydraulics pairs (different biology,
same geometry) must come out at chance.
