# Changelog

All notable changes are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/). Persisted formats carry their own `schema_version`.
A change to any of them is called out here together with a migration note.

## [Unreleased]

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
