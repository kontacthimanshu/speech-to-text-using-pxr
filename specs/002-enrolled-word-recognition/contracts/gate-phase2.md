# Contract: Phase 2 gate (`configs/gates/phase2.toml`, gate version 1)

This uses the same harness, statuses (PASS, FAIL, BLOCKED, PENDING_OWNER), report schema and exit
codes as `specs/001-pare-acoustic-recognition/contracts/gate-report.md`. The thresholds are the
master specification's, copied verbatim.

Denominator rule (spec.md, "Denominator rule"): the **BLOCKED when** column lists the cases where
required recordings do not exist. If recordings exist but fewer than the minimum trials are
evaluated, the criterion is **FAIL**. Nothing PASSes below its minimum.

| Criterion | Collector | Rule | Min denominator | BLOCKED when (recordings absent) |
|---|---|---|---|---|
| `include:phase1` | Phase 1 collectors | every Phase 1 criterion is re-run; any FAIL → Phase 2 FAIL | as Phase 1 | as Phase 1 |
| SC-201-synthetic | `recognition_accuracy` | top-1 ≥ 0.95 on test, in-vocabulary, `source=synthetic`, clean, `primary:pxr` | 750 trials, ≥5 voices × 50 words × 3 | corpus bundle missing or digest mismatch |
| SC-201-human | `recognition_accuracy` | top-1 ≥ 0.95, `source=human_cohort` | 450 trials, ≥3 speakers × 50 words × 3 | fewer than 3 cohort speakers each covering every word (names uncovered speaker–word cells) |
| SC-202 | `recognition_accuracy` | top-3 ≥ 0.98, synthetic and human cohort each | as SC-201 | as SC-201 |
| SC-203 | `rejection` | unknown rejection ≥ 0.90 **and** in-vocabulary false rejection ≤ 0.05, per source category: `source=synthetic` (enrolled voices; `synthetic_unseen` excluded) and human/real-noise | 200 OOV and non-speech test trials per category | a source category has no recordings (for example no real-noise segments imported) |
| SC-204 | `robustness` | 0 crashes over all silence and non-speech trials; noise-condition accuracy reported | all non-speech trials | – |
| SC-205 | `recognition_trace` + `dictionary_reproducibility` | every test result has ranked candidates, versions and rejection fields; offline e2e passes; 2 builds give equal hashes | – | – |
| SC-206 | `recognition_latency` | p95 ≤ 2.0 s; **reported, non-gating** (status INFO) | 20 repeats | – |
| SC-207 | `dictionary_reproducibility` | 100% identical repeat builds and recognitions | 20 inputs | – |
| SC-208 | `recognition_trace` | 100% of formal results opened only PXR, sidecar and dictionary files | all traced | – |
| SC-070–SC-075 | Phase 1 collectors, extended | SC-073 adds `representation_comparison` (4 representations); SC-074 adds recognition latency | – | – |
| SC-076 | owner | PENDING_OWNER | – | – |

Non-gating evidence (status INFO):

- unseen-voice synthetic results (FR-224): top-1, top-3 and rejection on the 2 test-only voices,
  with the 2 validation-only voices shown in the validation trade-off;
- Speech Commands per-word human accuracy for the
35 shared words, labelled `human_supplementary`.

## Evidence files (in the gate `--out-dir`)

- `gate-report.json`, `gate-report.md`, `env.json` (as Phase 1)
- `confusion-synthetic.csv`, `confusion-human.csv`, `confusion.md`
- `per-speaker.csv`
- `tradeoff-validation.csv`, `tradeoff.png`
- `alignments/` (6 examples: 3 correct, 2 confusions, 1 rejection), as PNG and JSON
- `representation-comparison.md`
- `dictionary-reproducibility.json`
- `recognition-trace.jsonl`
