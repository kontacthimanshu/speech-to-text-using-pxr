# Phase 2 result, one page

**Outcome: FAIL (exit 10), not approved.** Clean clone of `3d62978`, `dirty=false`, run on
2026-12-06 on the reference machine (Windows 11, 8 logical cores, Python 3.14.6). The setup was:

- `uv sync --frozen --all-extras`;
- the pinned cssimg checkout, verified;
- `pare corpus import --bundle corpus-bundles/phase2-v3`, then
  `pare corpus to-pxr --split phase2-v3`;
- `pare gate run --phase 2 --with-tests`.

The gate itself built the dictionary twice and fitted every rejection rule on validation only.

## What Phase 2 asks, and the answer

| Criterion | Question | Result |
|---|---|---|
| Phase 1 (SC-101 to SC-107, SC-070 to SC-075, GOV-001) | Is the Phase 1 foundation still intact? | **PASS**; 1,174 / 1,174 tests; core 97.0% line, 89.4% branch; project 93.7% line |
| SC-201-synthetic | Top-1 ≥ 95% on held-out recordings of enrolled synthetic voices? | **PASS**: 95.4% (1,854 / 1,943; 95% CI 94.4–96.3), 12 voices |
| SC-201-human | The same, on ≥ 3 consenting human speakers × 50 words × 3? | **BLOCKED**: no cohort recorded yet (owner item O-2) |
| SC-202 | Top-3 ≥ 98%? | synthetic 98.1% (1,906 / 1,943); human part **BLOCKED** |
| SC-203 | Rejects ≥ 90% of unknown words and noise, with ≤ 5% false rejection? | **FAIL**: unknown rejection 46.1% synthetic (142 / 308), 9.0% real noise (24 / 267); false rejection 1.6% (passes) |
| SC-204 | No crash on non-speech, noise accuracy reported? | **PASS**: 0 crashes in 945 |
| SC-205 | Complete, explainable results; offline end to end; reproducible dictionary? | **PASS**: 3,197 / 3,197 |
| SC-206 | Latency (not gating) | p95 462 ms (limit 2,000 ms) |
| SC-207 | Identical repeat builds and recognitions? | **PASS**: 20 / 20, identical dictionary hashes |
| SC-208 | Did recognition open only PXR, the sidecar and the dictionary? | **PASS**: 3,197 / 3,197 traced |
| SC-073 / SC-074 | Four representations compared; resources within 10%? | **PASS**; recognition latency 0.79× the accepted baseline |
| SC-076 | Owner approval | PENDING: not requested, because the gate fails |

## Honest weaknesses (from the report)

- **Rejection is the failing part.** A single distance threshold, fitted to keep false rejection
  below 3%, lets more than half of the out-of-vocabulary words through. It also accepts 91% of
  real background-noise segments.
- **Noise.** At 10 dB SNR top-1 falls to about 7–10%, because the endpointer then spans the whole
  clip.
- **Unseen voices** (FR-224, not gating): top-1 is 60.0% and top-3 81.3%. The templates do not
  generalise across speakers, which is the subject of Phase 3.
- **Speech Commands** human clips (supplementary, not the cohort): top-1 78.3%.
- **PXR against float.** PXR makes the same decision as quantised float on every clean trial,
  and the same top-1 as float log-Mel. The waveform baseline reaches 50.4%. See
  `representation-comparison.md`.

## Files

- `gate-report.{json,md}`: the full report.
- `env.json`: the environment.
- `collectors/`: raw evidence from each collector.
- `confusion-*.csv`, `per-speaker.csv` and `tradeoff-*.csv` with `tradeoff.png`: the result tables.
- `alignments/`: 3 correct, 2 confusions and 1 rejection, each as PNG and JSON.
- `dictionary-reproducibility.json`: the two dictionary builds.
- `recognition-trace.jsonl`: the trace behind SC-208.

## What would turn this into a PASS

1. Increment 003: better rejection of unknown words and noise, plus a noise-robust endpointer.
   Develop on validation data and evaluate on a new held-out split, because the phase2-v3 test
   set has now been seen.
2. Owner item O-2: the consented human cohort (`docs/recording-guide.md`). This unblocks
   SC-201-human, SC-202 and the human part of SC-203.
