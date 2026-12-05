# Implementation Plan: PXR Acoustic Recognition Engine (PARE) — Increment 001

**Branch**: `001-pare-acoustic-recognition` | **Date**: 2026-12-05 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-pare-acoustic-recognition/spec.md`

**Scope of this plan**: Per the spec's *Implementation Scope Boundaries*, this plan covers
**increment 001 only — WAV-to-PXR and research foundations** (FR-001–FR-010; initial FR-011,
FR-013–FR-024; applicable library, configuration, CI, provenance, benchmark/reporting and safety
requirements FR-046–FR-059; gates SC-101–SC-107 and SC-070–SC-076). Phases 2–6 get their own plans
after Phase 1 approval. Shared interfaces needed later (`DecodedPxrMatrix`, provenance, gate
harness) are designed here.

## Summary

Build an offline Python library and research CLI (`pare`) that validates and normalises WAV speech,
extracts a fully specified log-Mel representation (16 kHz, 25 ms Hann / 10 ms hop, 512-point FFT,
80 HTK Mel bands), maps it to 8-bit grayscale with a fixed −100…0 dB range, and stores it as an
**unmodified PXR1 document** (the owner's approved format from the `cssimg` project) plus a
SHA-256-bound JSON sidecar carrying axes, timing, mapping and lineage. The matrix is exactly
reconstructible from PXR + sidecar alone. Codec reuse is achieved by pinning `cssimg` as a submodule:
its C# CLI is the conformance oracle and golden-fixture generator, while a pure-Python PXR1 backend
(default, for offline runtime) must be byte-identical to it. Alongside, a provider-neutral corpus
factory (Piper + eSpeak NG locally, cached and fake providers for tests) produces labelled,
rights-tracked, deduplicated, split-isolated WAV corpora, and a gate harness emits JSON/Markdown
evidence with PASS/FAIL/BLOCKED and nonzero exit codes. Details: [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.14 reference (supported `>=3.12,<3.15`); C# .NET SDK 10.0.302 only for
the pinned reference PXR codec (build-time/test-time oracle, not a runtime dependency) — R-002, R-007

**Primary Dependencies**: Runtime — `numpy`, `scipy`, `pydantic` v2, `psutil`; optional extra
`viz` — `matplotlib`. Dev — `pytest`, `hypothesis`, `pytest-cov`, `pytest-timeout`, `pytest-socket`,
`ruff`, `mypy`, `pip-audit`, `bandit`. External executables (optional, adapters only) — `piper`,
`espeak-ng`, `cssimg` (built from submodule). Lock via `uv.lock` — R-007, R-008

**Storage**: Local filesystem only. Content-addressed artifact store under a configured data root
(`data/`): `recordings/`, `pcm/`, `features/` (`.npy`), `pxr/` (`.pxr` + `.pxr.meta.json`),
`corpus/` (sample JSON records, runs, splits, frozen manifests), `artifacts/` (reports). Original WAV
bytes (`recordings/<sha>.wav`) and canonical normalised PCM (`pcm/<sha>.pcm16`) are stored at
conversion time and kept or deleted according to the recording's retention policy, with every
deletion logged in `retention-log.jsonl` (research R-019). No database.

**Testing**: pytest (unit, property via Hypothesis, golden, codec conformance + live differential,
contract, integration, E2E, data-integrity, adversarial, performance, regression), coverage.py
branch coverage with per-package thresholds — R-016, R-018

**Target Platform**: Windows 11 (owner workstation, candidate reference machine) and Linux
(Ubuntu 24.04 CI); x86-64; CPU only; offline

**Project Type**: Single project — Python library + CLI (research engine)

**Performance Goals**: Phase 1 reports (not gates) conversion p50/p95 latency, real-time factor,
peak RSS, storage and compression; indicative expectation RTF ≪ 0.1 for single-threaded conversion
of ≤ 40 s clips. Accepted baselines then fall under the >10% regression rule (FR-057) — R-015

**Constraints**: Offline runtime; no ASR/pretrained models; deterministic outputs on the pinned
environment; limits before allocation (WAV ≤ 64 MiB, ≤ 40 s, ≤ 8 channels, 8–192 kHz; PXR ≤ 4 096
per dimension, ≤ 16 MiB); single-threaded BLAS for benchmarks; no absolute paths or secrets in
config/artifacts — R-014, R-016

**Scale/Scope**: Increment 001: Phase 1 fixture suite (synthetic signals, malformed inputs, codec
golden set, ≥ 1 000 randomized matrices), multi-voice smoke corpus (≥ 2 engines, ≥ 4 voice
identities, ~20 words), ≤ 20 attributed Speech Commands human clips. Corpus tooling designed for the
5 000-recording Phase 2 target (FR-012) and ≥ 30 voices (Phase 3)

All Technical Context unknowns were resolved in Phase 0 (no remaining NEEDS CLARIFICATION):
PXR codec identity and reuse strategy (R-001, R-002), matrix mapping (R-003, R-006), DSP parameters
(R-004, R-005), Python/dependencies (R-007), TTS providers (R-008, owner choice), human fixture
(R-009), phone inventory (R-010), dedupe (R-011), splits (R-012), gate semantics (R-013), limits
(R-014), reference machine (R-015), offline/forbidden-path enforcement (R-016), CI (R-017),
coverage (R-018).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design (see end of section).*

Constitution: `.specify/memory/constitution.md` v1.0.0 (proposed, ratification pending — noted, not
blocking planning).

| Principle / rule | How increment 001 complies | Status |
|------------------|----------------------------|--------|
| **I. PXR-First (NON-NEGOTIABLE)** — reuse approved spec & codec; no new schema/extension | PXR1 used unmodified (`RGB`, `.pxr`); approved C# codec pinned as submodule and used as oracle/golden generator and independent decoder (via its own `render`); native backend must be byte-identical (R-001/R-002). Default backend is a config value (`pxr.backend`) chosen by the owner in decision record 0001 | ⏳ owner decision (Complexity Tracking #1; gate GOV-001 BLOCKED until recorded) |
| I — reference DSP config recorded; axes; grayscale R=G=B; no palettes as features | `pare-logmel-ref-v1` fixes every parameter; rows = Mel (desc), cols = time; `pare-gray-fixed-v1` (R-003/R-005/R-006) | ✅ |
| I — duration/timing recoverable; no silent resizing | Sidecar TimingMap with original duration and padding; ≤ 40 s limit avoids resizing to fit 4 096 (R-014) | ✅ |
| I — WAV, PCM, float features, PXR retained/reconstructible with hashes | `convert` stores original WAV and canonical PCM16 in the content store; lineage hashes resolve to stored files; normalisation is re-run to prove PCM reproducibility; `delete_after_features` deletes originals only after verified publication, logs a RetentionEvent and refuses regeneration of deleted human audio (R-019) | ✅ |
| I — primary recognition consumes decoded PXR only; exact round-trip; no reversibility claims | `DecodedPxrMatrix` type gate + audit-hook test; verify-before-publish; reports state lossy WAV→PXR | ✅ |
| **II. Independent, explainable recognition** | No recognizer in 001; deny-list test forbids ASR packages; recognition input type reserved | ✅ (N/A beyond guards) |
| **III. Corpus factory** — provider-neutral, ≥ 2 engines, external credentials, budgets | Port + Piper + eSpeak NG + cached + fake; budgets, retries, resume, concurrency bounds; local only (no credentials needed) | ✅ |
| III — distinct realisations, phonetic coverage, contexts, metadata, provenance of timings, rights | Dedupe families; manifest contexts; FR-017 record; timing provenance enum; rights records required | ✅ (full 5 000-sample corpus is Phase 2 scope) |
| III — no unauthorized cloning; personal data protected | Only approved licensed voices; no cloning engines; logs exclude transcripts of human speech | ✅ |
| **IV. Scientific validity** — splits before tuning; leakage checks; frozen hashed manifests; baselines | Group-hash splits, leakage audit, freeze/compromise states; Phase 1 baseline = float32 log-Mel vs PXR size/error/speed | ✅ |
| IV — human evidence never replaced by synthetic | Phase 1 has no human accuracy gate; human import fixture used for split/registry tests only | ✅ |
| **V. Test-first (NON-NEGOTIABLE)** — tests before code; independent expectations; suite types; CI; coverage; perf | Tasks will order failing tests first; golden expectations from maths, scipy STFT cross-check and the C# reference; full suite list; CI + nightly; per-package coverage gate | ✅ |
| **VI. Modular, offline-first** — Python, pinned deps, CLI + library, separable modules, config, no UI/cloud | Package layout below mirrors the constitution's responsibility list; argparse CLI; TOML config; network off by default | ✅ |
| VI — untrusted input limits; documented retention/secrets | R-014 limits before allocation; `docs/data-governance.md` | ✅ |
| **VII. Phonetic & linguistic fidelity** | Inventory/lexicon versioning and phone-vs-phoneme distinction in schemas; recognition is later | ✅ (N/A beyond data model) |
| **Gates & workflow** — PASS/FAIL/BLOCKED, nonzero exit, versioned protected gate config, owner approval | Gate harness R-013; `gate-change` label + CODEOWNERS; SC-076 always pending owner | ✅ |

**Initial gate result**: PASS for planning — no unjustified violations.

**Governance prerequisites before implementation merges** (spec *Implementation Scope Boundaries*
requires "owner-approved scope"; Governance forbids agent self-certification):

1. The owner records a decision in `docs/decisions/0001-increment-001-scope.md` covering (a) approval
   of the increment 001 scope, (b) the Principle I codec interpretation — option A: `native` default
   with the C# codec as authority; option B: `reference` (C#) default with `native` as an
   optimisation — and (c) the recorded partial-coverage deferrals (FR-003 alternate configs, FR-012,
   FR-016 advanced augmentations, FR-024 audit tooling).
2. The constitution's ratification status and date are recorded (currently *proposed*).
3. Until (1) is accepted, gate criterion `GOV-001` reports BLOCKED, so Phase 1 cannot pass. Either
   option is supported without code change because the default backend is configuration.

**Post-design re-check (after data-model.md, contracts/, quickstart.md)**: PASS. The acoustic profile
contract constrains PXR1 to a subset and adds only an external sidecar (constitution permits "a
compatible metadata mechanism or sidecar"); no PXR grammar, extension or colour semantics changed.
The `DecodedPxrMatrix` construction rule and the audit-hook test make Principle I's input-path rule
machine-verifiable. Gate report schema carries denominators, uncertainty, environment, baselines,
weaknesses and a null owner-approval block, satisfying the Reporting Standards and Governance.
This PASS is **subject to owner decision 0001** (Principle I codec interpretation and increment
scope); until it is accepted, gate criterion GOV-001 is BLOCKED.

## Project Structure

### Documentation (this feature)

```text
specs/001-pare-acoustic-recognition/
├── spec.md
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   ├── acoustic-pxr-profile.md   # PXR1 subset + sidecar schema
│   ├── cli.md                    # `pare` verbs, exit codes
│   ├── python-api.md             # public library API
│   ├── corpus-manifest.md        # generation manifest, sample record, rights
│   └── gate-report.md            # gate definition + evidence report schema
├── checklists/requirements.md
└── tasks.md             # Phase 2 output (/speckit-tasks — not created here)
```

### Source Code (repository root)

```text
pyproject.toml            # package `pare`, extras: viz, dev; entry point `pare = pare.cli.main:main`
uv.lock
pare.toml                 # default project config (relative paths only)
external/cssimg/          # git submodule, pinned commit — reference PXR1 spec + C# codec
src/pare/
├── errors.py             # PareError + structured refusal codes
├── config/               # pydantic schemas, TOML loading, limits
├── audio/                # RIFF/WAVE header parser, loader, normalisation (downmix, resample)
├── features/             # STFT, Mel filterbank, log-Mel, feature-config registry
├── quantize/             # grayscale mapping + QuantizationStats
├── pxr/
│   ├── port.py           # PxrCodec protocol, get_codec
│   ├── native/           # lexer, parser/decoder (R-01…R-17), canonical writer, cost model
│   ├── reference.py      # cssimg CLI backend (encode via PNG, decode via cssimg render → PNG)
│   ├── png.py            # stdlib-only PNG writer/reader (bounded), used by the reference backend
│   ├── acoustic.py       # acoustic profile checks, DecodedPxrMatrix, read/write
│   └── sidecar.py        # sidecar schema + canonical JSON + binding
├── pipeline/             # convert, convert_batch, reconstruct, verify-before-publish
├── provenance/           # hashing, content-addressed store, lineage, env fingerprint, retention
├── corpus/
│   ├── manifest.py, planner.py, runner.py (resume/budget/retry/cancel)
│   ├── providers/        # base port, piper, espeak_ng, cached, fake
│   ├── registry.py, rights.py, quality.py, dedupe.py, augment.py (gain, noise)
│   ├── splits.py, freeze.py, leakage.py
│   ├── coverage.py       # phone × context × source coverage, human vocabulary coverage, unsupported contexts
│   ├── exporter.py       # hash-verified export/import bundles
│   └── phonetics/        # inventory en-US-arpabet39-v1, IPA/eSpeak maps, lexicon snapshot
├── evaluation/           # metrics (round-trip, quantization, sizes), gate harness, report writers
├── bench/                # latency/RTF/memory measurement
├── viz/                  # optional matplotlib renderings
├── guards/               # network guard, forbidden-import check
├── tools/                # compare_dirs, fixture generators
└── cli/                  # argparse verbs → library calls
configs/
├── features/pare-logmel-ref-v1.toml
├── gates/phase1.toml
├── corpus/smoke-words.manifest.toml
├── voices/*.toml, rights/*.toml, splits/phase1.toml
fixtures/
├── signals/              # generated by documented scripts: tones, sweeps, impulses, silence, mixtures
├── wav-malformed/        # truncated, bad headers, unsupported encodings, oversize headers, NaN floats
├── pxr-golden/           # reference-encoded documents + source matrices + provenance.json (cssimg commit, SDK)
├── pxr-malformed/        # one fixture per PXR1 refusal R-01…R-17 + acoustic-profile refusals
├── speech-smoke/         # cached Piper/eSpeak NG generations + sample records
└── human/speech-commands-subset/   # ≤ 20 CC BY 4.0 clips + ATTRIBUTION
tests/
├── unit/ property/ golden/ codec/ contract/ integration/ e2e/
├── adversarial/ performance/ regression/ gate/
└── conftest.py           # socket disabled, hypothesis profiles, audit-hook fixture
tools/check_coverage.py
benchmarks/reference-machine.toml
docs/                     # pxr-integration.md, dsp-reference.md, data-governance.md, provider-setup.md, traceability.md
└── decisions/            # owner decision records, e.g. 0001-increment-001-scope.md
.github/
├── workflows/ci.yml, nightly.yml
└── CODEOWNERS            # configs/gates/**, fixtures/pxr-golden/**, frozen manifests → owner
```

**Structure Decision**: Single Python project with a `src/` layout. Package boundaries follow the
constitution's separable responsibilities (Principle VI): `audio`, `features`, `pxr`, `corpus`,
`evaluation`, `cli` have no dependency on each other's internals; dependency direction is
`cli → pipeline/corpus/evaluation → features/quantize/pxr/audio → config/errors/provenance`, and no
core package imports a provider, storage or CLI module. Recognition packages (`dictionary`,
`matching`, `phonetic`, `decoding`, `language`) are added by later increments.

## Complexity Tracking

| Item | Why needed | Simpler alternative rejected because |
|------|------------|--------------------------------------|
| **#1 Two PXR codec backends (pure-Python native + C# reference)** — requires the owner decision in `docs/decisions/0001-increment-001-scope.md` under Principle I ("existing codec MUST be reused"); gate GOV-001 is BLOCKED until recorded | Runtime must be offline, Python-only and fast (FR-048/049); the approved codec is C#. The C# codec stays authoritative: it generates every golden fixture, is the differential encode oracle and decodes independently through its own `render` command; the native backend may only claim compatibility while byte-identical to it (R-002). If the owner chooses option B, `pxr.backend = "reference"` becomes the default with no code change | *Reference-only*: makes .NET a runtime dependency for every recognition call and a process spawn per file. *Native-only*: an unverified reimplementation, which Principle I forbids |
| **#2 Git submodule + .NET SDK in nightly CI** | Needed to build the oracle for SC-101 `verified` status | Committed golden fixtures alone cannot detect divergence on new matrices; without the toolchain the gate honestly reports BLOCKED |
| **#3 External sidecar file per PXR** | PXR1 forbids non-pixel constructs (§6), but Principle I requires timing, mapping and lineage to be recoverable | Encoding metadata into pixels or a new grammar would be an incompatible PXR change requiring a constitutional amendment |
