# Implementation Plan: Enrolled-Speaker Isolated Word Recognition (PARE Phase 2)

**Branch**: `002-enrolled-word-recognition` | **Date**: 2026-12-05 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/002-enrolled-word-recognition/spec.md`

**Scope**: Increment 002 only. That covers master FR-012 (10-voice part), FR-028–FR-031, FR-032
(Phase 2 portion), FR-033, increment FR-201–FR-223, gate SC-201–SC-208 and SC-070–SC-076. It builds
on the approved Phase 1 (`evidence/phase1/add16a5`) and reuses its pipeline, codec, corpus factory,
splits and gate harness without changing their contracts.

## Summary

Phase 2 adds the first audio-to-word path. A versioned **vocabulary** (50 words: the 35 Speech
Commands words and 15 confusable additions) drives a Phase 2 **corpus**:

- 13 licensed enrolled synthetic voices on 2 engines, each with 15 designed realisations per word
  plus spare cells, whose roles (reference, validation or test) are fixed by the generation grid;
- 4 held-out voices (2 validation-only, 2 test-only; FR-224) for a non-gating unseen-voice
  measurement;
- OOV, silence and noise sets;
- Speech Commands as supplementary human and real-noise data;
- a consented human cohort, which the owner must supply.

A deterministic **dictionary** builder stores decoded PXR templates of reference-split samples in a
byte-reproducible `.pxrdict` directory.

The **matching** package holds two interchangeable matchers behind one protocol:

- slope-constrained DTW with a Sakoe-Chiba band, vectorised exactly across templates;
- a segment-mean nearest-template matcher.

Both run on the dequantised PXR matrix after endpoint trimming and per-utterance mean
normalisation.

A **rejection** rule (no-speech, duration, distance threshold, margin) is fitted on validation
only and frozen with its data hash. The `recognise` service turns a WAV (via the Phase 1 pipeline)
or a PXR into a result with an outcome, ranked candidates, raw and normalised distances, an
alignment path, versions and quality flags. Scores are always called distances.

An **evaluation** layer runs four labelled representations on identical frozen trials: PXR,
quantised float, float log-Mel and waveform. A Phase 2 gate config adds seven collectors and
re-checks every Phase 1 criterion. Details: [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.14 reference (supported `>=3.12,<3.15`), unchanged from increment 001

**Primary Dependencies**: The existing set is unchanged: `numpy`, `scipy`, `pydantic` v2, `psutil`,
and optionally `matplotlib` (viz, used for alignment PNGs and trade-off curves). **No new runtime
dependency.** DTW is implemented in NumPy (R2-007), not a third-party DTW package, so the algorithm
stays inspectable and its tests use independent reference implementations. Generation-time tools:
Piper and eSpeak NG (already installed), plus 11 additional Piper voice models (R2-003).

**Storage**: Local filesystem, as in increment 001. New:

- `data/dictionaries/<id>.pxrdict/` (`dictionary.json` + `templates.u8`);
- `data/rejection/<id>.json`;
- `data/eval/<run-id>/`;
- `corpus-bundles/phase2-v1/` (git-ignored export bundle, R2-010);
- `models/piper/` (git-ignored voice models).

**Testing**: pytest, with unit, property, contract, integration, e2e, regression, performance and
gate suites.

- *Correctness*: DTW is checked against a plain-Python reference DTW (an independent
  implementation in the test suite) on random cases, plus hand-computed fixtures.
- *Properties*: symmetry, identity, monotone alignment paths, band and slope compliance.
- *Determinism*: repeat dictionary hashes and recognition results.
- *Forbidden paths*: recognition must not touch WAV, `.npy` or PCM. The audit hook is extended to
  cover this.

**Target Platform**: Windows 11 reference machine and Linux CI; x86-64 CPU; offline.

**Project Type**: Single project: Python library + `pare` CLI.

**Performance Goals**: SC-206: WAV to result p95 ≤ 2 s for a 1 s utterance against the full
dictionary (about 6,500 templates). The prototype measured 1.1–1.2 s for 5,000 templates with
1 BLAS thread. Recognition latency is added to the benchmark, and the SC-074 10% rule applies once
it is accepted.

**Constraints**:

- offline runtime;
- no pretrained ASR or speech models (FR-033);
- deterministic outputs;
- resource limits checked before allocation: dictionary ≤ 20,000 templates and ≤ 512 MiB, input
  ≤ 10 s for recognition, DTW cost matrix ≤ 1.5 × 10⁹ cells per call (chunked by templates);
- thresholds fitted on validation only.

**Scale/Scope**:

- 50 words, 13 enrolled synthetic voices plus 4 held-out voices (2 validation-only, 2 test-only);
- about 13,150 in-vocabulary syntheses, including spare cells, and about 800 synthetic OOV/noise
  clips (680 OOV words, of which 160 are from held-out voices, plus 120 noise or silence clips);
- about 380 real-noise segments;
- Speech Commands supplementary clips: about 3,000 selected, not the whole 2.3 GB set;
- human cohort: ≥3 speakers × about 370 clips (owner).

All Technical Context items are resolved in [research.md](./research.md) (R2-001 to R2-014). There
is no remaining NEEDS CLARIFICATION. Two items are owner actions, not unknowns:

- **O-1**: download of 11 more Piper voice models, about 724 MB (R2-003). Approved and done
  2026-12-05 (ADR 0003);
- **O-2**: the human cohort recordings (R2-002, R2-004).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design.*

Constitution: `.specify/memory/constitution.md` v1.1.0 (ratified 2026-12-05, with the delegation
clause).

| Principle / rule | How increment 002 complies | Status |
|---|---|---|
| **I. PXR-first**: primary recognition consumes decoded PXR only | `recognise` accepts only `DecodedPxrMatrix`. A WAV input goes through the Phase 1 `convert`, and recognition then reads the published PXR and its sidecar. Templates are decoded PXR (R2-011). Audit-hook test (SC-208) | ✅ |
| I: no new PXR schema or extension | Dictionaries store decoded gray values in their own container. PXR1 itself is unchanged | ✅ |
| I: baselines only as labelled alternatives | `baseline:waveform`, `baseline:float-logmel`, `ablation:quantized-float` run as separate evaluations (R2-012) | ✅ |
| **II. Explainable recognition**: DTW, normalised distances, template and nearest-neighbour matching, interchangeable | `Matcher` protocol with `pare-dtw-slope2-v1` and `pare-segmean-v1` | ✅ |
| II: ranked candidates, raw and normalised scores, versions, rejection reason, alignment | `RecognitionResult` schema (data-model §6, contracts/recognition-result.md) | ✅ |
| II: no probabilities; no forced matches | Fields are named `distance_raw`/`distance_norm`. A contract test bans the words "probability", "confidence %" and "likelihood" in outputs. Rejection rule R2-008 | ✅ |
| II: no pretrained ASR or encoders; TTS isolated from inference | The deny-list import test is extended to the new packages. Providers are never imported by `matching`, `dictionary` or `recognition` (dependency test) | ✅ |
| **III. Corpus factory**: 50 words × ≥10 voices × 10 realisations, plus disjoint validation and test speakers | 13 reference voices × 50 × (10 reference + 2 validation + 3 test, plus spare cells). Duplicate families are not counted twice. The disjoint validation and test speakers are met by FR-224: 2 validation-only and 2 test-only voice identities (research R2-003) that never contribute templates or fit thresholds. Their unseen-voice results are reported (non-gating). The enrolled same-speaker evaluation is the experiment Principle IV explicitly permits | ✅ |
| III: ≥2 engines; base-voice settings are not voices; licensed voices only | Piper + eSpeak NG. eSpeak variants count as 1 identity. Each voice's licence chain is checked (R2-003). Unclear voices are dropped | ✅ |
| **IV. Validity**: splits frozen before tuning; leakage checks; test never tunes thresholds | `grid_roles` split policy. Freeze precedes `reject fit`. `reject fit` refuses any test-split trial. The rejection rule records its fitting-data hash | ✅ |
| IV: same-recording, augmentation and duplicate families stay within one split | Phase 1 leakage audit reused. Speaker crossing is allowed only for the Phase 2 enrolled experiment, and declared as such in the split policy | ✅ |
| IV: human evidence required; never replaced by synthetic | `SC-201-human` is BLOCKED until the cohort exists. Speech Commands results are labelled supplementary and non-gating (R2-002) | ✅ (blocked pending O-2, honest) |
| IV: report denominators, confusion matrices, per-voice breakdowns, intervals; repeated-utterance-aware CIs | Per-speaker cluster bootstrap intervals (speaker-clustered resampling); Wilson intervals as a secondary measure | ✅ |
| **V. Test-first** | Tasks order failing tests first. DTW expectations come from an independent reference implementation and hand-computed matrices | ✅ |
| V: coverage thresholds; perf regression rule | New packages count as *core* (`dictionary`, `matching`, `recognition`, `evaluation`). Recognition latency joins the benchmark | ✅ |
| **VI. Modular, offline** | New packages: `vocabulary`, `dictionary`, `matching`, `recognition`. Dependency direction is tested. No network at runtime. Limits are checked before allocation | ✅ |
| **VII. Phonetic fidelity** | Vocabulary records pronunciations and allows multiple variants. Phonemes are out of scope for this increment | ✅ |
| **Gates and delegation** (ADR 0002) | Phase 2 gate has PASS/FAIL/BLOCKED and a nonzero exit. Thresholds are copied unchanged. Approval only on a clean committed checkout. The owner-reserved items O-1 and O-2 are routed to the owner | ✅ |

**Initial gate result**: PASS, with no unjustified violations.

**Post-design re-check** (after data-model.md, contracts/, quickstart.md): PASS.

- The `RecognitionResult` contract has no probability fields.
- The dictionary stores decoded PXR values with the PXR sha256 of each template.
- `RejectionRule` cannot be constructed from a split whose `role` is `test`.
- The gate definition reproduces SC-201–SC-205 thresholds verbatim and keeps human and synthetic
  results separate.

## Project Structure

### Documentation (this feature)

```text
specs/002-enrolled-word-recognition/
├── spec.md
├── plan.md                 # This file
├── research.md             # Phase 0
├── data-model.md           # Phase 1
├── quickstart.md           # Phase 1
├── contracts/
│   ├── cli.md              # new `pare` verbs: vocab, dict, recognise, reject, eval, corpus record-script
│   ├── python-api.md       # library API additions
│   ├── recognition-result.md  # result JSON schema
│   ├── dictionary-format.md   # .pxrdict layout and hashing
│   └── gate-phase2.md      # phase2.toml criteria, collectors, evidence files
├── checklists/requirements.md
└── tasks.md                # /speckit-tasks
```

### Source Code (repository root)

```text
src/pare/
├── vocabulary/             # NEW: Vocabulary model, loader, homophone/confusable validation
│   └── data/phase2-v1.toml, lexicon-phase2.toml
├── dictionary/             # NEW: builder (deterministic), .pxrdict reader/writer, integrity, near-duplicate check
├── matching/               # NEW: Matcher protocol, frontend (dequantise, endpoint, normalise),
│   ├── frontend.py         #      dtw.py (banded slope-2, vectorised, path backtrack), segmean.py,
│   ├── dtw.py              #      registry.py (id → matcher, params)
│   ├── segmean.py
│   └── registry.py
├── recognition/            # NEW: recognise(), batch, RejectionRule fit/apply, result schema, limits
│   ├── service.py, rejection.py, result.py
├── evaluation/
│   ├── trials.py           # NEW: frozen split → Trial list (shared by `reject fit` and evaluation)
│   ├── recognition_eval.py # NEW: evaluation runner, metrics, confusion, cluster bootstrap
│   ├── representations.py  # NEW: pxr / quantized-float / float-logmel / waveform feature sources
│   └── collectors/         # NEW: recognition_accuracy, rejection, robustness, representation_comparison,
│                           #      dictionary_reproducibility, recognition_trace, recognition_latency
├── corpus/
│   ├── manifest.py         # EXTEND: Variation.noise_scale, text_forms, explicit grid roles
│   ├── splits.py           # EXTEND: grid_roles policy
│   ├── noise_segments.py   # NEW: cut background-noise files into labelled non-speech segments
│   ├── record_script.py    # NEW: prompt lists + folder skeleton for the human cohort
│   └── providers/piper.py  # EXTEND: noise_scale + multi-speaker `--speaker`
├── bench/runner.py         # EXTEND: recognition latency workload
└── cli/commands/           # NEW: vocab.py, dict.py, recognise.py, reject.py, eval.py; EXTEND corpus.py
configs/
├── corpus/phase2-words.manifest.toml, phase2-oov.manifest.toml, phase2-noise.manifest.toml
├── voices/piper.toml, espeak-ng.toml        # EXTEND: 12 + 1 identities
├── rights/piper-voices-phase2.toml, speech-commands.toml (EXTEND), cohort-consent.template.toml
├── splits/phase2.toml
├── matching/pare-dtw-slope2-v1.toml, pare-segmean-v1.toml
└── gates/phase2.toml
benchmarks/phase2-corpus.toml   # bundle digest + frozen split hashes
fixtures/recognition/           # small committed fixture corpus (fake provider): 6 words × 3 voices
docs/recording-guide.md         # cohort instructions + consent template
tests/ (unit, property, contract, integration, e2e, gate, regression, performance)  # new modules per package
```

**Structure Decision**: Single project, extending increment 001's layout. The new packages follow
the constitution's responsibilities: acoustic dictionary, word matcher, evaluation. Dependency
direction:

```text
cli → recognition/evaluation → matching/dictionary → pxr/quantize/features → config/errors/provenance
```

`vocabulary` is a leaf used by `corpus` and `dictionary`. `matching` imports neither `corpus` nor
any provider. A regression test enforces this with an import-graph check.

## Complexity Tracking

| Item | Why needed | Simpler alternative rejected because |
|---|---|---|
| **#1 Four representations through one evaluation path** | Constitution IV requires PXR against waveform and float log-Mel, with quantisation isolated by ablation | Separate code paths per baseline could differ in preprocessing and invalidate the comparison |
| **#2 Corpus kept as a git-ignored, digest-pinned bundle** (R2-010) | About 15k WAVs (about 1–1.5 GB) and Piper is non-deterministic, so the corpus can't be regenerated identically | Committing the audio bloats the repo; LFS needs a hosting decision. The gate reports BLOCKED (never PASS) without the bundle |
| **#3 Owner actions O-1 and O-2 inside the delivery path** | ADR 0002 reserves downloads beyond approval and personal-data collection for the owner | Using only the 2 installed models would breach FR-203's cap. Making the human gate pass with Speech Commands per-word would reinterpret an evaluation population, which needs an owner amendment |
