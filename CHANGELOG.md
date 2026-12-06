# Changelog

All notable changes are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/). Persisted formats carry their own `schema_version`.
A change to any of them is called out here together with a migration note.

## [Unreleased]

Increment 002 (`specs/002-enrolled-word-recognition`): Phase 2, enrolled-speaker isolated word
recognition. This is the first increment in which audio becomes a word. Every recognition reads
decoded PXR only.

### Added

- **`.m4a` input** for `pare recognise`, `recognise-batch` and `pare.recognition.recognise()`:
  AAC or ALAC is decoded to WAV by `pare.audio.compressed`, through the optional, pinned extra
  `m4a` (PyAV 19.0.2, FFmpeg's container and codec libraries only), then converted by the
  unchanged Phase 1 pipeline. Results gain the optional `input.decoder`. There are new refusal
  codes `E-AUDIO-DECODE` and `E-AUDIO-DECODER-MISSING`.
- **Vocabularies** (`pare.vocabulary`): `phase2-v1`, 50 words. 35 of them are shared with Speech
  Commands, and the vocabulary includes minimal pairs. Homophones and duplicate pronunciations are
  refused (`E-VOCAB-*`).
- **Dictionary** (`pare.dictionary`): the `pare-pxrdict` v1 format (`dictionary.json`,
  `templates.u8`) holds content-hashed templates decoded from reference-role PXR.
  Builds are reproducible byte for byte. Near-duplicate templates of different words are refused
  (`E-DICT-CROSSDUP`). `dict build`/`inspect`.
- **Matching** (`pare.matching`): the frontend `pare-frontend-v1` does endpointing and band-mean
  normalisation. `pare-dtw-slope2-v1` is constrained, symmetric slope-2 DTW with a Sakoe–Chiba band
  and n + m normalisation. `pare-segmean-v1` is a segment-mean nearest template matcher. A registry
  selects the matcher.
- **Recognition** (`pare.recognition`): `recognise()`, `recognise`, `recognise-batch`. Results
  follow `pare-recognition-result/1` (ranked candidates, raw and normalised distances, alignment,
  versions, reason). The rejection rule `pare-reject-v1` is fitted on validation only, frozen
  before test, and comes with a trade-off curve (`reject fit`/`show`). Distances are never
  presented as probabilities.
- **Evaluation**: trials, `eval run`/`compare`, and four representations on identical trials
  (`primary:pxr`, `ablation:quantized-float`, `baseline:float-logmel`, `baseline:waveform`).
  Clean, white-noise and real-noise conditions at 10 dB SNR. Wilson and speaker-cluster bootstrap
  intervals.
- **Corpus**: role grids with spare cells, the `grid_roles` split policy, held-out voices
  (FR-224), Piper multi-speaker and noise-scale controls, real background-noise segments, the
  cohort record script and consent template, a deterministic Speech Commands Phase 2 selection,
  and `corpus to-pxr`.
- **Gate**: `configs/gates/phase2.toml` includes Phase 1 and adds SC-201 (synthetic and human
  reported independently) through SC-208, with 8 new collectors. A new `INFO` status covers
  non-gating criteria. The report has a `phase2` section: confusions, per-speaker results, the
  trade-off figure, alignment examples, the representation comparison and human coverage.
- **Benchmark**: `bench recognise` (declared workload of 5 fixture words, warm-up, fresh process).
- **Docs**: `docs/recognition.md`, `docs/recording-guide.md`, Phase 2 sections in
  provider setup and traceability, and ADR 0003 (voice download).

### Changed

- The gate report schema adds `INFO` to the criterion status and an optional `phase2` object.
  Phase 1 reports remain valid, and no migration is needed.
- Gate definitions may `include` other definitions. The definition hash covers every included
  file.

### Known limitations

- `SC-201-human` is BLOCKED until 3 consenting speakers record all 50 words (owner item O-2).
- In Speech Commands v0.02, `bird`, `cat` and `marvin` have fewer than 3 speakers with 5 takes.
  They are recorded as short, not padded.
- Measured on frozen split `phase2-v3` (`specs/002-enrolled-word-recognition/representation-results.md`):
  - Enrolled synthetic voices, clean: top-1 95.4%, top-3 98.1%.
  - Unseen voices: top-1 60.0%.
  - **Unknown rejection fails SC-203**: 46.1% for synthetic unknowns and 9.0% for real noise,
    against ≥90%.
  - At 10 dB SNR, accuracy collapses (top-1 7–10%), because the energy endpointer no longer finds
    the word.
  - PXR, quantised float and float log-Mel are indistinguishable. The raw waveform baseline is far
    worse (top-1 50.4%).
- Recognition latency is 588 ms p95 on the reference workload (SC-206 ≤ 2 s).

## [0.1.0] - 2026-12-05

First increment (`specs/001-pare-acoustic-recognition`): Phase 1, the shared corpus factory and the
gate harness. **The Phase 1 gate reports BLOCKED** until external tools, a network fetch and owner
decisions are in place (see README, "What is still blocked"). Nothing in this release claims
speech recognition.

### Added

- **Audio** (`pare.audio`): a strict RIFF/WAVE parser (PCM 8/16/24/32 and IEEE float 32/64)
  that checks limits before allocating; mean downmix; polyphase resampling to 16 kHz; PCM16
  rounding to nearest, ties to even, with saturation; quality flags for silence, clipping and low
  level.
- **Features** (`pare.features`): periodic Hann window, STFT power, HTK-scale Mel
  filterbank, log-Mel dB, and `TimingMap` (frame starts and centres, original duration). The
  reference configuration is `pare-logmel-ref-v1`.
- **Quantisation** (`pare.quantize`): fixed dB → uint8 grayscale mapping with error and
  saturation statistics.
- **PXR** (`pare.pxr`): a native PXR1 encoder and strict decoder (rules R-01 … R-16, limits
  checked before allocation), a reference-cssimg CLI adapter, the acoustic grayscale profile, and a
  sidecar bound by hashes to its PXR.
- **Pipeline** (`pare.pipeline`): `convert`, `convert_batch` (isolated per-item failures,
  cancellation, JSONL report) and `reconstruct`, which opens only the PXR and its sidecar.
- **Corpus** (`pare.corpus`):
  - manifests, a deterministic planner and an ARPAbet-39 inventory with a CMUdict lexicon
  - Piper, eSpeak NG, fake and cached providers
  - a runner with budgets, retries, rate limiting, resume and cache-only replay
  - a content-addressed registry, quality validation and quarantine, near-duplicate families,
    rights records and evidence eligibility
  - human import, salted group-hash splits, freezing, leakage audits, coverage reports and
    export/import bundles
- **Evaluation** (`pare.evaluation`): gate definitions in TOML, evidence collectors, Clopper-Pearson
  intervals, a JSON report with a committed JSON Schema, Markdown rendering, and
  FAIL > BLOCKED > PASS precedence with `PENDING_OWNER` reserved for owner approval.
- **Bench** (`pare.bench`): p50/p95 latency, RTF, peak RSS and sizes, compared with an
  owner-accepted baseline under the 10% regression rule.
- **CLI** (`pare`): `audio validate`, `convert`, `convert-batch`, `pxr decode|inspect`, `viz`,
  `corpus plan|generate|import|dedupe|validate|coverage|split|freeze|audit|export|fetch-speech-commands`,
  `env fingerprint`, `bench phase1`, `gate run`. Global `--json` emits one JSON object.
- **Tools**: `python -m pare.tools.compare_dirs` (determinism check; excludes run logs by
  default), `tools/check_coverage.py`, `tools/fetch_cssimg.py`, `tools/generate_pxr_golden.py`.
- **Tests and CI**: more than 600 tests across unit, property, golden, codec (including 1,000
  randomized round-trips and a live differential against cssimg), adversarial, contract,
  integration, e2e, gate, performance and regression suites. Sockets are disabled. Core coverage is
  at least 97% line and 89% branch. CI runs on pull requests; a nightly workflow also runs.

### Public API (0.1.0)

`pare.audio`, `pare.features`, `pare.quantize`, `pare.pxr`, `pare.pipeline`, `pare.corpus` and
`pare.bench` exports (their `__all__`); `pare.errors` (`PareError` and subclasses with stable
codes); `pare.config.loader.load_config` / `config_from_dict`; the `pare` CLI verbs and exit codes
0, 1, 2, 4, 5, 6, 7, 10, 11.

### Persisted formats (all `schema_version = 1`)

| Artifact | Where |
|----------|-------|
| PXR sidecar `*.pxr.meta.json` | `pare.pxr.sidecar` |
| Corpus sample record | `pare.corpus.records` |
| Generation manifest | `pare.corpus.manifest` |
| Generation run record | `pare.corpus.runner` |
| Frozen split manifest | `pare.corpus.freeze` |
| Export bundle `bundle.json` | `pare.corpus.exporter` |
| Gate evidence report `gate-report.json` | `pare.evaluation.report_schema` (`schemas/gate-report.schema.json`) |
| Feature configuration `pare-logmel-ref-v1` | `configs/features/` |
| PXR documents | PXR1, unchanged from cssimg |

### Decisions (under owner delegation, ADR 0002)

- Constitution ratified as 1.1.0, adding the Governance "Delegation" clause.
- ADR 0001 accepted: scope as planned, codec option A, deferrals accepted.
- Piper `en_US-libritts_r-medium` voices approved for research use only.
- Performance baseline accepted: p95 16.44 ms, peak RSS 123,357,184 bytes.

### Changed during Phase 1 closure

- `pare bench phase1` warms up once per input and times 20 repeats by default. Only that
  workload is compared with the baseline; custom workloads are reported as not comparable.
- The gate's SC-074 check runs `python -m pare bench phase1` in a fresh process, so it measures the
  same workload as the baseline and its peak RSS is not inflated by earlier collectors.
- `python -m pare` runs the CLI.
- Committed fixtures: `fixtures/speech-smoke/` (Piper 1.9.0 and eSpeak NG 1.52.0, 304 synthetic
  and 912 augmented clips, research-only) and `fixtures/human/speech-commands-subset/` (20 clips,
  5 speakers, CC BY 4.0).

### Known limitations

- The Piper smoke clips are research-only. Replace them before any commercial use.
- The CMUdict revision pin has not been checked against upstream.
- `env fingerprint` resolves `uv.lock` and `external/cssimg` relative to the working directory.
  Run it from the repository root.
