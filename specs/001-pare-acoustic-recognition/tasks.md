---

description: "Task list for PARE increment 001 — WAV-to-PXR and research foundations"
---

# Tasks: PXR Acoustic Recognition Engine (PARE) — Increment 001

**Input**: Design documents from `specs/001-pare-acoustic-recognition/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: MANDATORY. Constitution Principle V (NON-NEGOTIABLE) and FR-050 require
machine-verifiable tests written **before** implementation (red → green → refactor). Every test task
below MUST be committed and observed failing before its implementation task starts. Expected values
come from independent fixtures, documented mathematics, `scipy` cross-checks or the pinned C#
reference codec — never from the code under test.

**Scope**: Increment 001 only (plan.md). It delivers spec **User Story 1** (WAV→PXR, P1),
**User Story 2** (corpus factory, P1, Phase 1 portion) and **User Story 8** (automated gates, P1).
User Stories 3–7 (Phases 2–6) are **out of scope** for this task list; they get their own
`/speckit-specify` → `/speckit-plan` → `/speckit-tasks` cycle after Phase 1 owner approval.

**Organization**: Tasks are grouped by user story so each story can be implemented and verified
independently.

**Stages vs phases**: "Stage 1–6" below are groupings of *tasks* in this file. "Phase 1–6" always
means the constitution's *research phases* (e.g. "Phase 1 gate" = WAV-to-PXR acceptance gate).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an incomplete task)
- **[Story]**: US1, US2, US8 (spec.md user story numbers)
- Paths are repository-relative (single project, `src/` layout per plan.md)

## Path Conventions

`src/pare/…` library, `tests/…` tests, `configs/…` versioned configs, `fixtures/…` versioned test
data, `tools/…` repo tooling, `docs/…` documentation, `external/cssimg` pinned reference codec.

---

## Stage 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and tooling

- [X] T001 Create the directory skeleton from plan.md "Source Code" with empty `__init__.py` files: `src/pare/{config,audio,features,quantize,pxr,pxr/native,pipeline,provenance,corpus,corpus/providers,corpus/phonetics,evaluation,evaluation/collectors,bench,viz,guards,tools,cli,cli/commands}/`, `tests/{unit,property,golden,codec,contract,integration,e2e,adversarial,performance,regression,gate}/`, `configs/{features,gates,corpus,voices,rights,splits}/`, `fixtures/{signals,wav-malformed,pxr-golden,pxr-malformed,speech-smoke,human}/`, `docs/`, `benchmarks/`, `tools/`
- [X] T002 Create `pyproject.toml` (package `pare`, `src/` layout, `requires-python = ">=3.12,<3.15"`, runtime deps `numpy`, `scipy`, `pydantic>=2`, `psutil` with exact pins; extra `viz = ["matplotlib"]`; dev group `pytest`, `hypothesis`, `pytest-cov`, `pytest-timeout`, `pytest-socket`, `ruff`, `mypy`, `pip-audit`, `bandit`; console script `pare = "pare.cli.main:main"`; `[tool.ruff]` lint+format, `[tool.mypy] strict = true`, `[tool.pytest.ini_options]` with markers `network`, `reference`, `piper`, `espeak`, `slow`, `perf` and `--disable-socket`; `[tool.coverage]` branch = true) and generate `uv.lock` with `uv lock`
- [X] T003 [P] Extend `.gitignore` with `data/`, `out/`, `artifacts/`, `.venv/`, `.hypothesis/`, `coverage.json`; create `.gitattributes` forcing `eol=lf` for `*.pxr`, `*.json`, `*.toml`, `*.md` under `fixtures/` and `configs/`, and `binary` for `*.wav`, `*.npy`, `*.png`
- [X] T004 Add git submodule `external/cssimg` from `https://github.com/kontacthimanshu/css-approximation-of-an-image.git` pinned to commit `876c7ce`; write `docs/pxr-integration.md` recording the commit, .NET SDK `10.0.302`, the normative contract path `external/cssimg/specs/003-pxr-compact-representation/contracts/pxr-format.md`, the build command `dotnet build external/cssimg/src/Cssimg.Cli -c Release`, and the two-backend design (research R-001/R-002, plan Complexity Tracking #1)
- [X] T005 [P] Create `tests/conftest.py`: register Hypothesis profiles `ci` (derandomize=True, max_examples=200) and `nightly` (max_examples=5000) selected by `HYPOTHESIS_PROFILE`; skip-as-BLOCKED helpers for markers `reference`/`piper`/`espeak` when the tool is missing (record reason in `pytest` user properties, never silently pass); fixture `file_access_recorder` using `sys.addaudithook` to record every `open` path during a test; fixture `tmp_store` for a temporary data root; set `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` to `1`
- [X] T006 [P] Create `.github/CODEOWNERS` assigning `configs/gates/**`, `fixtures/pxr-golden/**`, `configs/splits/**`, `**/frozen/**` and `.specify/memory/constitution.md` to the project owner
- [X] T007 [P] Create `.github/workflows/ci.yml` (PR + push): matrix Ubuntu 24.04 / Windows 2025 × Python 3.12 / 3.14 using `astral-sh/setup-uv`; steps `uv sync --frozen --all-extras`, `ruff check`, `ruff format --check`, `mypy src`, `pip-audit`, `bandit -r src`, `pytest -m "not network and not reference and not piper and not espeak and not perf" --cov=pare --cov-branch --cov-report=json`, `python tools/check_coverage.py coverage.json`; job `gate-config-guard` that fails when files under `configs/gates/`, `fixtures/pxr-golden/` or frozen manifests change without the PR label `gate-change`
- [X] T008 [P] Create `docs/decisions/0001-increment-001-scope.md` (decision record, status `PROPOSED`) for the project owner to decide and sign: (1) approval of increment 001 scope exactly as listed in plan.md (FR-001–FR-011, FR-013–FR-027 Phase 1 portions, FR-046–FR-060, SC-101–SC-107, SC-070–SC-076); (2) the Principle I interpretation in plan Complexity Tracking #1 — option A: `native` backend default with the C# cssimg codec as authority/oracle, option B: `reference` (C# cssimg) backend default with `native` as an optimisation — with the consequence of each; (3) recorded deferrals: FR-003 alternate-config comparison (applies when a second feature config exists), FR-012 full 5 000-recording plan (increment 002), FR-016 reverb/mic-filter/resample/time-stretch augmentation (increment 002/003), FR-024 independent phonetic label audit tooling (increment 004); (4) constitution ratification status and date. Fields `decision`, `decided_by`, `date` are left empty — a coding agent MUST NOT fill them (FR-060). Codec backend selection reads `pxr.backend` from config so option B needs no code change

---

## Stage 2: Foundational (Blocking Prerequisites)

**Purpose**: Errors, configuration, limits, provenance, guards and CLI skeleton used by every story

**⚠️ CRITICAL**: No user story work can begin until this stage is complete

### Tests (write first, must fail)

- [X] T009 [P] Write `tests/unit/test_errors.py`: `PareError` subclasses (`AudioRefused`, `QuantizeRefused`, `PxrRefused` (also raised for `E-PNG-UNSUPPORTED`), `SidecarRefused`, `RetentionRefused` (`E-RETENTION-DELETED`), `BundleRefused` (`E-BUNDLE-HASH`), `ConfigError`, `ProviderError` family, `GateError`) expose `code`, `message`, `field`, `found`, `required`; `to_dict()` is JSON-serialisable; codes match the `E-…` names in `contracts/acoustic-pxr-profile.md` §4 and `contracts/cli.md` §4
- [X] T010 [P] Write `tests/unit/test_config.py`: loading `pare.toml` via `tomllib`; relative paths resolve against the config file directory; absolute paths and unknown keys raise `ConfigError`; default `Limits` equal research R-014 (`max_wav_bytes=64 MiB`, `max_duration_s=40.0`, `max_channels=8`, rate 8000–192000, `max_work_bytes=512 MiB`, `pxr_max_dimension=4096`, `pxr_max_bytes=16 MiB`, `max_jobs=8`); `network.enabled` defaults to `false`; no field accepts credentials (keys matching `*key*`, `*secret*`, `*token*` rejected)
- [X] T011 [P] Write `tests/unit/test_provenance.py`: `sha256_bytes`/`sha256_file` return `sha256:<64 hex>`; `canonical_json` sorts keys, two-space indent, LF, trailing newline, no NaN, decimals as strings, identical bytes across runs; `ContentStore.put` writes to a temp file in the destination directory and renames atomically, never leaves partial files on exception, refuses overwrite unless `force=True`
- [X] T012 [P] Write `tests/unit/test_env_fingerprint.py`: fingerprint contains OS, CPU model, logical cores, threads-used = 1, RAM, Python version, `uv.lock` hash, NumPy/SciPy versions + BLAS info; optional tool versions (`dotnet`, cssimg commit, `piper`, `espeak-ng`) are `null` when absent; `env_id` is the hash of canonical JSON excluding nothing volatile (no timestamps)
- [X] T013 [P] Write `tests/unit/test_guards.py`: `require_network(cfg)` raises `NetworkDisabledError` (CLI exit 7) unless `network.enabled` and `--allow-network`; `assert_no_forbidden_imports()` raises when any of `whisper`, `vosk`, `speech_recognition`, `transformers`, `torchaudio`, `deepspeech`, `nemo`, `openai` is in `sys.modules` after importing `pare`
- [X] T014 [P] Write `tests/regression/test_forbidden_dependencies.py`: parse `uv.lock` and fail if any forbidden ASR/pretrained-speech package (same list as T013) is a runtime dependency; import every `pare` module and assert none imports a forbidden package
- [X] T015 [P] Write `tests/contract/test_cli_global.py`: `pare --help` lists verbs from `contracts/cli.md`; unknown verb/option exits 4; `--json` emits exactly one JSON object; `pare env fingerprint --out f.json --json` exits 0; exit-code enum values equal `contracts/cli.md` §3 (0,1,2,4,5,6,7,10,11)
- [X] T016 [P] Write `tests/unit/test_check_coverage.py` for `tools/check_coverage.py`: given synthetic `coverage.json` inputs, fails when any core package (`pare.pxr`, `pare.features`, `pare.audio`, `pare.quantize`, `pare.pipeline`, `pare.evaluation`) is < 90% line or < 85% branch, or project < 85% line; passes otherwise; prints per-package table

### Implementation

- [X] T017 [P] Implement `src/pare/errors.py` (error hierarchy, structured refusal, `to_dict`, mapping error class → CLI exit code)
- [X] T018 Implement `src/pare/config/limits.py`, `src/pare/config/schemas.py` (pydantic models: `ProjectConfig`, `Limits`, `NetworkConfig`, `PathsConfig`, `ProviderConfig`; `extra="forbid"`) and `src/pare/config/loader.py` (TOML load, relative path resolution, secret-key rejection); add default `pare.toml` at repo root (relative `data/` root, network disabled)
- [X] T019 [P] Implement `src/pare/provenance/hashing.py`, `src/pare/provenance/canonical_json.py` and `src/pare/provenance/store.py` (`ContentStore` with atomic temp+rename writes)
- [X] T020 [P] Implement `src/pare/provenance/env.py` (`environment_fingerprint()`, `EnvironmentFingerprint` model) using `platform`, `psutil`, `numpy.show_config(mode="dicts")`, and `subprocess.run([...,"--version"], timeout=10)` for optional tools
- [X] T021 [P] Implement `src/pare/guards/network.py` and `src/pare/guards/forbidden.py` (deny-list constant shared with T014)
- [X] T022 Implement `src/pare/cli/main.py` (argparse root with global options `--config`, `--json`, `--offline/--allow-network`, `--pxr-backend`, `--log-level`; verb registry; exception → exit-code mapping; JSON/human output helpers in `src/pare/cli/output.py`; logging configured to never log sample arrays or transcripts) and `src/pare/cli/commands/env.py` (`pare env fingerprint`)
- [X] T023 [P] Implement `tools/check_coverage.py` per T016

**Checkpoint**: `uv run pytest tests/unit tests/contract/test_cli_global.py tests/regression` passes; foundation ready

---

## Stage 3: User Story 1 — Convert WAV to PXR and reconstruct the matrix (Priority: P1) 🎯 MVP

**Goal**: Validated, normalised WAV → reference log-Mel → fixed grayscale → unmodified PXR1 document
+ bound sidecar, exactly reconstructible from PXR + sidecar alone, with a native codec proven
byte-identical to the pinned cssimg reference codec. (FR-001–FR-010, SC-101–SC-106)

**Independent Test**: Convert the signal fixture suite and synthetic speech fixtures, decode each
PXR independently, compare pixels/timing/metadata, rerun for identical hashes; no recognizer needed
(quickstart §1–§5).

### Fixtures for User Story 1 (generated by documented scripts, committed)

- [X] T024 [P] [US1] Write `src/pare/tools/make_signal_fixtures.py` and generate `fixtures/signals/`: 16 kHz mono 16-bit tones (250, 500, 1000, 2000, 4000 Hz; 1.0 s; −6 dBFS), linear sweep 100→7000 Hz (2 s), unit impulse at 0.5 s, digital silence (1 s), two-tone mixture (440 + 3000 Hz), a 399-sample and a 400-sample and a 561-sample clip (framing edges), stereo 44.1 kHz sweep, 8 kHz mono tone, 24-bit and float32 variants; plus `fixtures/signals/expected.json` with analytically derived expectations (frame count by research R-005 formula, padded samples, expected peak FFT bin `round(f/31.25)`, expected peak Mel band computed from the HTK formula written independently in the generator, duration)
- [X] T025 [P] [US1] Write `src/pare/tools/make_malformed_wav.py` and generate `fixtures/wav-malformed/` with `manifest.json` mapping each file to its expected refusal code: empty file, truncated header, wrong RIFF magic, `data` before `fmt `, chunk size beyond EOF, zero-length data, data length not multiple of `block_align`, A-law, µ-law, ADPCM, 12-bit PCM, 9 channels, 4 000 Hz rate, 384 000 Hz rate, header declaring 10 GiB data (file 1 KiB), header declaring 41 s duration, float32 containing NaN, float32 containing +Inf
- [X] T026 [P] [US1] Hand-write `fixtures/pxr-malformed/` with one document per PXR1 refusal R-01…R-17 (including `*999999999999999999:FFFFFF` for R-12, CRLF line endings for R-17, lowercase hex for R-07, 4097-wide header for R-04) and acoustic-profile violations (`RGBA` format, a non-gray pixel `FF0000`, height ≠ 80), plus `manifest.json` mapping file → expected code (`E-PXR-SYNTAX/R-nn`, `E-PXR-NOT-GRAY`, `E-PXR-DIMENSION`)
- [X] T027 [US1] Write `tools/generate_pxr_golden.py` that builds the reference CLI (`dotnet build external/cssimg/src/Cssimg.Cli -c Release`), creates source matrices (1×1, 1×4096, 80×1, 80×99 grayscale ramp, 80×3999 random gray seeded 1, uniform 80×50, alternating two-value rows for RLE, ≤ 12 distinct values for palette, runs spanning row boundaries, random RGB 16×16 non-gray for codec-only tests), writes each as lossless 8-bit RGB PNG, runs `cssimg pxr encode <png> --from image --format rgb --pxr-profile readable --json`, and stores `fixtures/pxr-golden/<name>.pxr`, `<name>.matrix.npy`, and `fixtures/pxr-golden/provenance.json` (cssimg commit, SDK version, command lines, SHA-256 of every file); run it once and commit outputs

### Tests for User Story 1 (write first, must fail)

- [X] T028 [P] [US1] Write `tests/unit/test_wav_header.py`: `inspect_wav` parses PCM 8/16/24/32, float 32/64 and `WAVE_FORMAT_EXTENSIBLE`; returns `WavInfo` (format, bits, rate, channels, frame_count, duration_s); enforces every R-014 limit using header fields only (assert via `tracemalloc` that peak allocation < 1 MiB for a header declaring 10 GiB)
- [X] T029 [P] [US1] Write `tests/adversarial/test_wav_malformed.py`: for every entry in `fixtures/wav-malformed/manifest.json`, `pare.audio.load_wav` raises `AudioRefused` with the declared code; peak traced memory < 64 MiB; nothing is written to the store
- [X] T030 [P] [US1] Write `tests/unit/test_normalize.py`: stereo→mono is the arithmetic mean; 44 100→16 000 uses `resample_poly` with up=160, down=441 and Kaiser β=5.0; 16 kHz input is unchanged bit-for-bit; `original_duration_s` equals original frames/rate; 16-bit conversion uses round-half-even and counts saturated samples; quality flags `silent`, `clipped`, `low_amplitude`, `dc_offset` set on synthetic inputs and never block
- [X] T031 [P] [US1] Write `tests/unit/test_stft.py`: periodic Hann of length 400 equals `scipy.signal.get_window("hann", 400, fftbins=True)`; frame count/padding formula (N=1, 399, 400, 401, 560, 561, 16000) per research R-005; power spectrum equals an independent `scipy.signal.stft(..., window=hann400, nperseg=400, noverlap=240, nfft=512, boundary=None, padded=True, scaling)` result rescaled to `|X|²/(Σw)²` within 1e-9 relative; an on-bin full-scale sine peaks at −6.0206 dB ± 0.01; Parseval energy check
- [X] T032 [P] [US1] Write `tests/unit/test_mel.py`: HTK `hz_to_mel(700) == 2595*log10(2)`; 80 filters over 0–8000 Hz with unit peak and every filter's total weight > 0; filter centre frequencies strictly increasing; filters are zero outside their triangle; `mel_filterbank` shape `(80, 257)`
- [X] T033 [P] [US1] Write `tests/golden/test_signal_fixtures.py` against `fixtures/signals/expected.json`: frame counts and padding match; each unambiguous tone's peak STFT bin equals `round(f/31.25)` ± 1 bin (SC-103 "expected STFT bin tolerance") and its peak Mel band equals the expected band; impulse frame shows broadband energy across ≥ 70 bands within 6 dB; silence frames are all at the −100 dB floor; sweep peak band is monotonically non-decreasing over time; two-tone mixture has two separated peaks
- [X] T034 [P] [US1] Write `tests/property/test_quantize.py` (Hypothesis): for in-range dB values `|v/255 − (dB+100)/100| ≤ 0.5/255 + 1e-12` (SC-106); values < −100 and > 0 counted in `below_floor_count`/`above_ceiling_count` and excluded from the bound; exact half-steps round half-even; `from_gray(to_gray(x))` error ≤ 100/510 dB in range; NaN/Inf input raises `QuantizeRefused` with code `E-QUANT-NONFINITE`
- [X] T035 [P] [US1] Write `tests/unit/test_pxr_native_decoder.py`: worked example from contract §9 decodes to the stated 8 cells; readable and compact forms of the same matrix decode identically (§4); whitespace/newline placement irrelevant (§3.3); palette references, `*n:@k`, `*n:RRGGBB` expansions; decoder computes bounds in Python ints before allocating
- [X] T036 [P] [US1] Write `tests/adversarial/test_pxr_refusals.py`: every file in `fixtures/pxr-malformed/manifest.json` is refused with its declared code; R-12 hostile repeat is refused with peak traced memory < 1 MiB; refusal message names found/required/position
- [X] T037 [P] [US1] Write `tests/codec/test_native_writer_canonical.py`: uppercase hex only; Readable profile writes one row per line and ends repetitions at row boundaries; palette emitted only when strictly smaller; equal-size ties choose literal → RLE → palette; palette ordered by descending frequency then `(R,G,B,A)`; integers without padding/sign; output independent of `PYTHONHASHSEED` (run in subprocesses with two seeds); RGB matrix never written with alpha; cost-model byte count equals `len(output)` for every encoded test matrix
- [X] T038 [P] [US1] Write `tests/codec/test_golden.py`: for every `fixtures/pxr-golden/*.pxr` verify `provenance.json` hashes; native decode equals `<name>.matrix.npy` exactly; native encode of the matrix is byte-identical to the golden `.pxr`
- [X] T039 [P] [US1] Write `tests/codec/test_roundtrip_randomized.py`: ≥ 1 000 randomized valid matrices (seeded `numpy.random.Generator(PCG64(20261205))`: widths 1–4096, heights 1–96, gray and RGB, value distributions uniform/sparse/runs/few-colours) plus a Hypothesis strategy; native encode→decode is exact for every pixel; writes `artifacts/codec/roundtrip.jsonl` with one record per matrix (shape, hash, result) for gate evidence (SC-101 denominator)
- [X] T040 [P] [US1] Write `tests/codec/test_differential_reference.py` (marker `reference`): for the golden set and the same ≥ 1 000 randomized matrices, (a) reference-encoded bytes equal native-encoded bytes, (b) the reference backend's decode — obtained independently via `cssimg pxr render <doc> --out <tmp>.png --raster png` and the PNG reader, never via the native PXR parser — equals the source matrix, and (c) the native decode equals the source matrix; writes `artifacts/codec/differential.jsonl`; when the toolchain is missing the test records BLOCKED (not pass)
- [X] T041 [P] [US1] Write `tests/unit/test_png.py` for the stdlib-only PNG codec used by the reference backend: writer output for 8-bit RGB is readable by the reader with exact pixels; reader decodes hand-built PNGs using each filter type (None, Sub, Up, Average, Paeth) across rows; CRC and IHDR validated; interlaced, 16-bit, palette and grayscale-alpha PNGs refused with `E-PNG-UNSUPPORTED`; declared dimensions bounded by `PxrLimits` before inflating (zlib decompression size capped)
- [X] T042 [P] [US1] Write `tests/unit/test_sidecar.py`: canonical JSON bytes deterministic; schema_version 1 refuses unknown keys (`E-SIDECAR-SCHEMA`); S-01 hash mismatch → `E-SIDECAR-MISMATCH`; S-02 dimension mismatch; S-04 rejects absolute paths; a sidecar whose `feature_config.config_id` matches the requested config but whose `feature_config.sha256` differs → `E-SIDECAR-CONFIG-MISMATCH` (no silent migration); round-trips every field in `contracts/acoustic-pxr-profile.md` §2
- [X] T043 [P] [US1] Write `tests/unit/test_acoustic_profile.py`: A-01…A-04 enforced; orientation maps cell `(x, y)` to frame `x`, Mel band `79 − y`; `DecodedPxrMatrix` cannot be constructed outside `read_acoustic_pxr` (constructor-token check raises `TypeError`); missing sidecar yields a `timing_unknown` uint8 result that is not a `DecodedPxrMatrix`
- [X] T044 [P] [US1] Write `tests/integration/test_convert_pipeline.py` (US1 scenarios 1, 2): mono 16 kHz fixture produces `.pxr`, `.pxr.meta.json`, `.logmel.npy` with `PXR1`/`<T>,80`/`RGB` header and all-gray pixels; stereo 44.1 kHz fixture records normalisation rules and preserves original duration; a forced verification mismatch (monkeypatched decoder) yields exit-1 semantics and no published files; existing outputs refused without `force=True`; `ConversionRecord` state transitions follow data-model.md §7
- [X] T045 [P] [US1] Write `tests/integration/test_reconstruct_no_audio.py` (US1 scenario 7, FR-008): with `file_access_recorder`, `pare.pipeline.reconstruct(pxr, sidecar)` opens only the two given files (no `.wav`, `.npy`, PCM); reconstructed dB equals `−100 + 100·v/255`; frame start/centre times and `original_duration_s` match the sidecar formulas
- [X] T046 [P] [US1] Write `tests/integration/test_retention.py` (Principle I retention, FR-007): with `retention = "retain"`, `convert` stores the original WAV bytes at `data/recordings/<wav_sha256>.wav` and the canonical normalised PCM at `data/pcm/<pcm16_sha256>.pcm16` (16-bit LE mono 16 kHz) and every lineage hash in the sidecar resolves to a stored file whose bytes hash correctly; re-running normalisation on the stored WAV reproduces the stored PCM bytes exactly (reproducibility); with `retention = "delete_after_features"`, after a verified conversion the WAV and PCM are deleted, `AudioRecording.retention` becomes `deleted`, a `RetentionEvent` (what, when, hash, policy) is recorded, the PXR + sidecar still reconstruct exactly, and any later request to regenerate or re-convert that human recording from cache refuses with `E-RETENTION-DELETED` (deleted personal data is never silently regenerated); retention never deletes anything when the conversion failed verification
- [X] T047 [P] [US1] Write `tests/integration/test_determinism.py` (SC-105): converting every `fixtures/signals` file twice into separate directories yields identical SHA-256 for `.pxr`, sidecar and `.npy`; cross-platform numerical comparisons of float features use declared tolerance `atol=1e-6 dB` (stored in `configs/features/pare-logmel-ref-v1.toml`)
- [X] T048 [P] [US1] Write `tests/integration/test_batch.py`: `convert_batch` processes inputs in sorted path order; `jobs=4` yields byte-identical outputs to `jobs=1`; one malformed input yields a per-item refusal while others succeed and overall exit 2; a `CancelToken` set mid-batch stops cleanly leaving only verified outputs; `jobs > max_jobs` refused
- [X] T049 [P] [US1] Write `tests/contract/test_cli_us1.py`: `pare audio validate`, `pare convert`, `pare convert-batch`, `pare pxr decode`, `pare pxr inspect`, `pare viz` options, JSON shapes and exit codes per `contracts/cli.md`; `pare pxr decode` JSON includes `files_opened`
- [X] T050 [P] [US1] Write `tests/contract/test_python_api_us1.py`: names and type signatures listed for `pare.audio`, `pare.features`, `pare.quantize`, `pare.pxr`, `pare.pipeline` in `contracts/python-api.md` exist and are exported; `get_codec("native")` and `get_codec("reference")` satisfy `PxrCodec`
- [X] T051 [P] [US1] Write `tests/unit/test_conversion_metrics.py`: `QuantizationStats` aggregation over a batch; byte sizes for WAV, float32 `.npy`, `.pxr`, literal-only PXR (computed by encoding with palette/RLE disabled in a test-only writer option); compression ratios; encode/decode throughput recorded
- [X] T052 [P] [US1] Write `tests/unit/test_viz.py` (skips as BLOCKED without extra `viz`): renders waveform, log-Mel and PXR panels to PNG for a fixture; PXR panel pixel values equal decoded gray values; any colour-mapped panel carries the text "display only"; source artifacts unchanged (hashes before/after)

### Implementation for User Story 1

- [X] T053 [US1] Implement `src/pare/audio/wav.py`: bounded RIFF/WAVE chunk walker (reads at most the header region until `data`), `inspect_wav`, `load_wav` (numpy `frombuffer` for PCM 8 unsigned/16/24/32 and float32/64; NaN/Inf scan → `E-AUDIO-NONFINITE`), `WavInfo`, `RawAudio`, refusal codes from T025 manifest
- [X] T054 [US1] Implement `src/pare/audio/normalize.py`: `REFERENCE_RULES`, mean downmix, `resample_poly` with `gcd`-reduced factors and `("kaiser", 5.0)`, float64 in [−1, 1], canonical 16-bit PCM bytes (round-half-even, saturating count), quality flags, `NormalizedAudio`
- [X] T055 [US1] Create `configs/features/pare-logmel-ref-v1.toml` (all fields in data-model.md §3–§4 plus cross-platform tolerance) and implement `src/pare/features/config.py` (`AcousticFeatureConfig`, `GrayscaleMapping`, registry `load_feature_config`, canonical hash, validation incl. nonzero filter weight)
- [X] T056 [US1] Implement `src/pare/features/stft.py` (periodic Hann, non-centred framing with end zero-padding, 512-point rFFT, `|X|²/(Σw)²`) and `src/pare/features/mel.py` (HTK filterbank, unit peak) and `src/pare/features/logmel.py` (`log_mel_db`, `FloatLogMel` with `TimingMap`)
- [X] T057 [US1] Implement `src/pare/quantize/gray.py`: `to_gray` (clip −100…0, round-half-even, saturation counts, `QuantizationStats`), `from_gray`, NaN/Inf refusal
- [X] T058 [US1] Implement `src/pare/pxr/port.py` (`PxrCodec` protocol, `PxrLimits`, `get_codec`) and `src/pare/pxr/native/lexer.py` + `src/pare/pxr/native/decoder.py` (strict PXR1 reader: UTF-8/LF/no-BOM checks, header, palette, tokens, checked bounds before allocation, all refusals R-01…R-17 mapped to `PxrRefused("E-PXR-SYNTAX", rule="R-nn")`)
- [X] T059 [US1] Implement `src/pare/pxr/native/cost.py` (analytic byte costs per cssimg D-008) and `src/pare/pxr/native/writer.py` (canonical Readable/Compact writer: per-row RLE decisions, whole-document palette decision strictly-smaller, tie order literal → RLE → palette, palette order per D-009, uppercase, LF, verify-by-decode before returning) iterating until T037–T039 pass
- [X] T060 [US1] Implement `src/pare/pxr/png.py`: stdlib-only (`zlib`, `struct`) PNG writer for 8-bit RGB (filter None) and reader for 8-bit RGB/RGBA non-interlaced with all five filter types, CRC checks and bounded decompression (`zlib.decompressobj().decompress(data, max_length)`) per `tests/unit/test_png.py`
- [X] T061 [US1] Implement `src/pare/pxr/reference.py`: `ReferenceCssimgCodec` locating the built CLI (config path or `external/cssimg/src/Cssimg.Cli/bin/Release/net10.0/`); `encode` writes the matrix as a lossless PNG via `pare.pxr.png` and runs `cssimg pxr encode <png> --from image --format rgb --pxr-profile readable --out <tmp>.pxr --json`; `decode` writes the document to a temp file and runs `cssimg pxr render <tmp>.pxr --out <tmp>.png --raster png --force --json`, then reads the PNG with `pare.pxr.png` (no use of the native PXR parser, so the oracle stays independent); maps cssimg exit codes 1/2/4/5 to `PareError`s; `subprocess.run` with list args, timeout and no shell
- [X] T062 [US1] Implement `src/pare/pxr/sidecar.py` (pydantic `Sidecar` schema v1 with `extra="forbid"`, canonical serialisation, binding checks S-01/S-02/S-04) and `src/pare/pxr/acoustic.py` (gray→RGB expansion, `write_acoustic_pxr`, `read_acoustic_pxr`, A-01…A-04 checks, orientation flip, `DecodedPxrMatrix` with private constructor token, `timing_unknown` result type); refuse feature-config id/hash mismatches with `E-SIDECAR-CONFIG-MISMATCH`
- [X] T063 [US1] Implement `src/pare/provenance/retention.py`: `RetentionPolicy` (`retain`, `delete_after_features`), `store_originals(recording, normalized, store)` writing `recordings/<sha>.wav` and `pcm/<sha>.pcm16` via `ContentStore`, `apply_retention(record, store)` deleting originals only after verified publication and appending a `RetentionEvent` to `data/retention-log.jsonl`, and a deleted-hash registry consulted by importers and cached providers to refuse `E-RETENTION-DELETED`
- [X] T064 [US1] Implement `src/pare/pipeline/convert.py` (`convert`: validate → normalise → store originals (`pare.provenance.retention.store_originals`) → features → quantize → encode → decode-verify → atomic publish of `.pxr`, sidecar and `.npy` via `ContentStore` → `apply_retention`; `ConversionRecord` with state machine, timings, peak RSS via `psutil`) and `src/pare/pipeline/reconstruct.py` (`reconstruct` reading only PXR + sidecar)
- [X] T065 [US1] Implement `src/pare/pipeline/batch.py` (`convert_batch`: sorted order, bounded `ThreadPoolExecutor` ≤ `max_jobs`, ordered result collection, `CancelToken`, JSONL per-item report, aggregated `BatchReport`)
- [X] T066 [US1] Test-first in two commits: (1) write `tests/unit/test_compare_dirs.py` (identical trees → exit 0 and empty diff; a changed byte, a missing file and an extra file each reported with path and both hashes → exit 1) and confirm it fails (red) because the module is absent; (2) only then implement `src/pare/tools/compare_dirs.py` (`python -m pare.tools.compare_dirs A B [--json]`) used by quickstart §4
- [X] T067 [US1] Implement `src/pare/evaluation/conversion_metrics.py` (batch `QuantizationStats`, size and compression figures, throughput) used by `pare pxr inspect`, `pare bench` and gate collectors
- [X] T068 [US1] Implement CLI verbs in `src/pare/cli/commands/audio.py` (`audio validate`), `src/pare/cli/commands/convert.py` (`convert`, `convert-batch`) and `src/pare/cli/commands/pxr.py` (`pxr decode` with `files_opened` from an audit hook, `pxr inspect`); register them in `src/pare/cli/main.py`
- [X] T069 [P] [US1] Implement `src/pare/viz/render.py` (matplotlib Agg; grayscale `imshow` of exact decoded values with `vmin=0, vmax=255, interpolation="nearest"`; "display only" label on any colour-mapped panel) and `src/pare/cli/commands/viz.py`
- [X] T070 [P] [US1] Write `docs/dsp-reference.md` documenting research R-004–R-006 (normalisation rules, framing formula, power scaling constant −6.02 dB, HTK Mel, fixed dB mapping and its inverse, orientation, explicit statement that WAV→PXR is lossy and PXR→matrix is exact)

**Checkpoint**: quickstart §1–§5 pass; `pytest tests/unit tests/property tests/golden tests/codec tests/adversarial tests/integration tests/contract -m "not reference"` green; with .NET present `-m reference` green. US1 is independently demonstrable (MVP).

---

## Stage 4: User Story 2 — Generate and curate AI speech and phonetic test data (Priority: P1)

**Goal**: Provider-neutral, budgeted, resumable corpus factory with Piper + eSpeak NG adapters,
cached/offline replay, FR-017 sample records, rights, quality quarantine, dedupe families, gain/noise
augmentation with lineage, licensed human import, deterministic group-based splits, freezing and
leakage audit. (FR-011, FR-013–FR-024; Phase 1 portion of FR-012/FR-016)

**Independent Test**: Run a small manifest through an available adapter (or cache-only), validate WAVs
and metadata, interrupt and resume, rerun cache-only offline, import a licensed human fixture and
verify split isolation (quickstart §6).

### Fixtures and configs for User Story 2

- [X] T071 [P] [US2] Create `src/pare/corpus/phonetics/data/en-US-arpabet39-v1.toml` (39 phones: symbol, IPA, eSpeak NG mnemonic, class vowel/diphthong/plosive/fricative/affricate/nasal/approximant, voicing) with a `differences_from_ipa` list, `src/pare/corpus/phonetics/data/en-IN-v0.toml` (draft dialect map, marked draft), and `src/pare/corpus/phonetics/data/lexicon-smoke.toml` (CMUdict-derived pronunciations for the smoke vocabulary with the CMUdict revision hash and licence note)
- [X] T072 [P] [US2] Create `configs/voices/piper.toml`, `configs/voices/espeak-ng.toml` (≥ 2 Piper speakers from one model sharing `base_model_id`, ≥ 2 eSpeak NG variants; `identity_group`, language/accent, licence/attribution from each voice model card, `rights_status`) and `configs/rights/piper-voices.toml`, `configs/rights/espeak-ng.toml`, `configs/rights/speech-commands.toml` per `contracts/corpus-manifest.md` §4
- [X] T073 [P] [US2] Create `configs/corpus/smoke-words.manifest.toml` (≈ 20 word targets incl. minimal pairs `bit/bet`, `pat/bat`, `sip/zip`; ≥ 12 `phone_context` targets covering CV, VC, CVC, a consonant cluster, a carrier phrase and one connected sentence, spanning every phone class in the inventory at least once, each with `expected_phones` and `context_type`; one deliberately phonotactically impossible context (e.g. word-initial `NG`) marked `expect_unsupported = true`; carriers; 4 voice identities across 2 engines; realizations_per_target_voice = 3; gain + noise augmentations at 20 and 10 dB SNR with seeds; budget `max_requests = 500`; `[execution] max_requests_per_s = 5`) and `configs/splits/phase1.toml` (group key, proportions 0.6/0.2/0.2, salt, no intentional overlaps)
- [X] T074 [US2] Acquire ≤ 20 Speech Commands v0.02 clips (≥ 4 speakers, words overlapping the smoke vocabulary where available) into `fixtures/human/speech-commands-subset/` with `ATTRIBUTION.md` (CC BY 4.0, citation, source URL, original filenames, speaker hashes) — one-time, network-enabled maintainer step documented in `docs/provider-setup.md`

### Tests for User Story 2 (write first, must fail)

- [X] T075 [P] [US2] Write `tests/unit/test_phonetics.py`: inventory has exactly 39 unique symbols, each with IPA, eSpeak mnemonic and a class; every class in Principle III's list (vowels, diphthongs, plosives, fricatives, affricates, nasals, approximants, voiced/unvoiced pairs) is represented; `differences_from_ipa` non-empty; lexicon pronunciations use only inventory symbols; stress kept as a separate attribute
- [X] T076 [P] [US2] Write `tests/unit/test_textnorm_manifest.py`: `pare-textnorm-v1` (NFC, lowercase, strip punctuation except apostrophes, collapse whitespace) on table-driven cases; manifest schema rejects unknown keys, unapproved voices, phone symbols outside the inventory, concurrency > 8, missing budget; `manifest_sha256` stable
- [X] T077 [P] [US2] Write `tests/unit/test_planner.py`: plan order is targets × voices × carriers × variation grid × realization index; `item_key` = SHA-256 of canonical request; identical manifests give identical plans; unsupported controls recorded in `unsupported`; items not distinct after removing unsupported controls are skipped with reason `not_distinct`
- [X] T078 [P] [US2] Write `tests/contract/test_provider_contract.py`: parametrized over `FakeProvider`, `CachedProvider`, and (markers `piper`, `espeak`) `PiperProvider`, `EspeakNgProvider`: `capabilities()` fields, `list_voices()` returns `VoiceProfile`s with licence, `synthesize()` returns WAV bytes + actual engine args + engine version; timeout → `TransientProviderError`; bad voice → `PermanentProviderError`; no environment variable values or credentials appear in logs/results (caplog scan); subprocesses invoked without shell
- [X] T079 [P] [US2] Write `tests/integration/test_generation_runner.py` using `FakeProvider` with scripted faults and an injected clock: budget ceiling never exceeded across resumes (`max_requests`); request rate never exceeds `max_requests_per_s` over any 1 s window (token bucket, measured on the injected clock); transient errors retried with exponential backoff (1 s, 2 s, 4 s, seeded jitter) up to 3 attempts; quota exhaustion stops with exit-6 semantics and persisted state; cancellation mid-run persists state; resume skips `accepted` items whose file hash verifies, re-plans incomplete ones, deletes partial files; concurrency never exceeds the configured bound (instrumented counter)
- [X] T080 [P] [US2] Write `tests/integration/test_cache_only_offline.py`: with sockets disabled and `--cache-only`, generation from `fixtures/speech-smoke/` performs zero `synthesize` calls on any live provider (spy) and zero subprocess launches; missing cache entries fail those items explicitly
- [X] T081 [P] [US2] Write `tests/unit/test_quality.py`: quarantine for audio refusal, duration < 0.1 s or over limit, RMS < −60 dBFS, > 1% clipped samples, provider error, augmentation duration change beyond bound; quarantined samples excluded from counts but retained with reason
- [X] T082 [P] [US2] Write `tests/unit/test_dedupe.py`: byte-identical PCM grouped (exact tier); a copy with +0.1 dB gain grouped (near tier, < 1.0 dB mean abs diff); different words never compared; independent-realisation counts include one member per `duplicate_family_id` (US2 scenario 3)
- [X] T083 [P] [US2] Write `tests/unit/test_augment.py`: gain op scales exactly; noise op achieves requested SNR within ±0.1 dB computed independently from signal/noise energies; same seed → identical output; lineage records parent, op, params, seed, family_id; augmented sample inherits parent's `identity_group`
- [X] T084 [P] [US2] Write `tests/unit/test_sample_record.py`: every FR-017 field required for `accepted` samples; timing provenance enum `provider_estimate|automatic_alignment|human_verified`; `human_verified` refused unless an `Annotation` with `audit_status="passed"` exists; intended labels never overwritten by provider alignments (US2 scenario 6); records serialise to canonical JSON
- [X] T085 [P] [US2] Write `tests/unit/test_import_rights.py`: importing the Speech Commands subset with its rights file registers human samples with licence/attribution and speaker hashes; importing without a rights record or with `rights_status != approved` excludes samples from formal evidence; logs never contain transcripts of human speech; coverage of the manifest vocabulary by the imported human clips is computed and recorded, never assumed (see the corpus coverage test)
- [X] T086 [P] [US2] Write `tests/unit/test_splits.py`: split assignment by `SHA-256(salt ‖ group_key)` is deterministic; all members of a speaker/base-voice group, augmentation family and duplicate family share a split (US2 scenario 7); proportions within ±10% on a 1 000-group synthetic registry; configured intentional speaker overlap allows speaker overlap but never recording/family overlap
- [X] T087 [P] [US2] Write `tests/unit/test_freeze_leakage.py`: freeze produces immutable canonical JSON with `frozen_sha256`; modifying a frozen manifest is refused; leakage audit fails on injected recording, family, speaker, near-duplicate and text/template overlaps with counts; marking a split `compromised` is terminal, keeps history and requires a new split id
- [X] T088 [P] [US2] Write `tests/unit/test_corpus_coverage.py` (FR-014, FR-019, US2 scenario 2): `phonetic_coverage(store, inventory)` returns a matrix of phone × context type (CV, VC, CVC, cluster, minimal_pair, carrier, sentence, bare) × source type with counts of accepted, independent (one per duplicate family) samples; phone classes with zero coverage are listed as gaps; targets marked `expect_unsupported` and contexts a provider could not render are listed under `unsupported_contexts` with reasons, never fabricated or counted; `vocabulary_coverage(store, manifest, source_type="human")` reports, per vocabulary item, the number of human speakers and clips, plus dialect/accent counts, and flags items with zero human coverage
- [X] T089 [P] [US2] Write `tests/integration/test_corpus_export.py` (FR-018 export/import): `pare corpus export --out <dir>` writes a self-contained bundle (sample records, WAVs, rights records, voice profiles, generation manifests, split/frozen manifests and `bundle.json` listing every file with SHA-256); importing the bundle into an empty store reproduces byte-identical canonical records; a tampered file fails hash verification with `E-BUNDLE-HASH`; samples whose rights are not `approved` or whose originals were deleted under retention are excluded from export and listed
- [X] T090 [P] [US2] Write `tests/contract/test_cli_us2.py`: `pare corpus plan|generate|import|export|dedupe|validate|coverage|split|freeze|audit` options (including `split --policy`, `freeze --split`, `audit --frozen`, `export --out`, `import --bundle`), JSON shapes and exit codes (0, 2, 4, 6, 7) per `contracts/cli.md`
- [X] T091 [P] [US2] Write `tests/e2e/test_corpus_smoke.py`: cache-only generate → import human subset → dedupe → validate → split → freeze → audit → convert all accepted samples to PXR; asserts ≥ 2 engines and ≥ 4 voice identities present, leakage audit passes, every sample has a PXR artifact with sidecar lineage back to its sample record

### Implementation for User Story 2

- [X] T092 [P] [US2] Implement `src/pare/corpus/phonetics/inventory.py` (load/validate inventory, dialect map, lexicon snapshot; `PhonemeInventory`, `Pronunciation`)
- [X] T093 [P] [US2] Implement `src/pare/corpus/textnorm.py` (`pare-textnorm-v1`)
- [X] T094 [US2] Implement `src/pare/corpus/voices.py`, `src/pare/corpus/rights.py` and `src/pare/corpus/manifest.py` (pydantic schemas from data-model.md §8, §9, §12 and `contracts/corpus-manifest.md`; validation rules)
- [X] T095 [US2] Implement `src/pare/corpus/planner.py` (deterministic expansion, `item_key`, capability-aware variation mapping, `not_distinct` skipping)
- [X] T096 [US2] Implement `src/pare/corpus/providers/base.py` (`SynthesisProvider` protocol, `ProviderCapabilities`, `SynthesisRequest/Result`, error classes) and `src/pare/corpus/providers/fake.py` (deterministic tones; scripted fault injection; results tagged `provider="fake"`)
- [X] T097 [US2] Implement `src/pare/corpus/providers/cached.py` (lookup by `request_sha256` under the cache root; hash verification; never synthesises)
- [X] T098 [P] [US2] Implement `src/pare/corpus/providers/piper.py` (`piper` executable via `subprocess.run` list args, model path from config, `--speaker`, `--length-scale`, `--noise-scale`, `--noise-w`, `--output_file`; version capture; capability: no explicit phoneme input unless detected)
- [X] T099 [P] [US2] Implement `src/pare/corpus/providers/espeak_ng.py` (`espeak-ng -v <voice> -s <rate> -p <pitch> -w <out.wav>`; phoneme input via `[[...]]` mnemonics from the inventory map; version capture)
- [X] T100 [US2] Implement `src/pare/corpus/registry.py` (`CorpusStore`: sample/recording/run/split records as canonical JSON under the data root, atomic writes, queries by text/voice/family) and the sample record model in `src/pare/corpus/records.py` (FR-017 fields, timing provenance, disposition)
- [X] T101 [US2] Implement `src/pare/corpus/quality.py` (quarantine rules from `contracts/corpus-manifest.md` §3)
- [X] T102 [US2] Implement `src/pare/corpus/runner.py` (`generate`: run state persistence, item state machine from data-model.md §10, budget enforcement, token-bucket rate limiting (`max_requests_per_s`) on an injectable clock, bounded concurrency, retry/backoff with seeded jitter, timeout, cancellation via `CancelToken`/SIGINT, resume, partial-file cleanup, quality validation, registration)
- [X] T103 [US2] Implement `src/pare/corpus/augment.py` (gain, white/fixture noise at target SNR with seeded RNG, lineage + `family_id`)
- [X] T104 [US2] Implement `src/pare/corpus/dedupe.py` (exact PCM-hash tier; near tier using float log-Mel from `pare.features` with mean abs dB difference, same-text same-base-voice buckets, configured threshold recorded)
- [X] T105 [US2] Implement `src/pare/corpus/importer.py` (`import_samples` for local directories with rights file; Speech Commands filename parsing for speaker hash and word)
- [X] T106 [US2] Implement `src/pare/corpus/splits.py`, `src/pare/corpus/freeze.py` and `src/pare/corpus/leakage.py` (group-hash assignment, family inheritance, intentional-overlap policy, freeze/compromise state machine, leakage audit report)
- [X] T107 [US2] Implement `src/pare/corpus/coverage.py` (`phonetic_coverage`, `vocabulary_coverage`, unsupported-context reporting) per `tests/unit/test_corpus_coverage.py`
- [X] T108 [US2] Implement `src/pare/corpus/exporter.py` (`export_bundle`, `import_bundle` with hash verification, rights and retention exclusions) per `tests/integration/test_corpus_export.py`
- [X] T109 [US2] Implement CLI verbs in `src/pare/cli/commands/corpus.py` (`plan`, `generate` with `--provider`, `--resume`, `--cache-only`, `--max-requests`; `import` with `--rights`/`--kind` or `--bundle`; `export --out`; `dedupe`, `validate`, `coverage`, `split --policy`, `freeze --split`, `audit --frozen`) with network guard and exit codes 6/7
- [X] T110 [US2] Generate the cached smoke corpus with local Piper and eSpeak NG (`pare corpus generate configs/corpus/smoke-words.manifest.toml --provider piper` and `--provider espeak-ng`), review quarantines, and commit `fixtures/speech-smoke/` (WAVs, sample records, run record, engine versions) so routine tests need no engines
- [X] T111 [P] [US2] Write `docs/provider-setup.md` (installing Piper + approved voice models and eSpeak NG on Windows/Linux, recording versions, voice licence review, Speech Commands subset acquisition) and `docs/data-governance.md` (retention/deletion policy, consent, licensing, secrets via environment only, logging rules, quarantine handling)

**Checkpoint**: quickstart §6 passes; US2 tests green offline; `tests/e2e/test_corpus_smoke.py` green. US1 and US2 both work independently.

---

## Stage 5: User Story 8 — Execute reproducible automated gates (Priority: P1)

**Goal**: A clean-environment `pare gate run --phase 1` that collects evidence, evaluates the
versioned gate definition, emits `gate-report.json` + `gate-report.md`, distinguishes
PASS/FAIL/BLOCKED with exit codes 0/10/11, and never self-certifies; plus the Phase 1 benchmark and
nightly workflow. (FR-055–FR-060, SC-070–SC-076, SC-107)

**Independent Test**: Run the harness on synthetic metric fixtures (pass, fail, blocked) without a
recognizer; then run the real Phase 1 gate on the cached smoke corpus and fixtures (quickstart §7).

### Tests for User Story 8 (write first, must fail)

- [X] T112 [P] [US8] Create `tests/gate/fixtures/{pass,fail,blocked,undercount}/` synthetic evidence bundles (collector outputs as JSON) and write `tests/gate/test_status_precedence.py`: overall status precedence FAIL > BLOCKED > PASS; `denominator < min_denominator` → FAIL; unmet `requires` → BLOCKED; skipped mandatory tests → BLOCKED; SC-076 always `PENDING_OWNER`; a `PENDING_OWNER` criterion never changes the overall PASS/FAIL/BLOCKED result and is listed under `awaiting_owner`; `PENDING_OWNER` on any criterion other than one flagged `owner_approval = true` is a schema error; GOV-001 (pre-implementation decision) yields BLOCKED, not `PENDING_OWNER`
- [X] T113 [P] [US8] Write `tests/gate/test_report_schema.py`: report validates against the JSON Schema exported from the pydantic model in `contracts/gate-report.md` §2; `owner_approval` fields are null; Markdown report contains only numbers present in the JSON (parse and cross-check) and a "Known weaknesses / unfavourable results" section; reports include gate hash, revision, env fingerprint, manifests and feature config hash
- [X] T114 [P] [US8] Write `tests/unit/test_uncertainty.py`: Clopper-Pearson 95% interval matches reference values (x=1000,n=1000 → [0.99632, 1.0]; x=0,n=10; x=5,n=10) to 1e-5; small-sample flag set when n < 30
- [X] T115 [P] [US8] Write `tests/gate/test_gate_config_integrity.py`: `configs/gates/phase1.toml` contains criteria SC-101…SC-107, SC-070…SC-076 and `GOV-001`; every SC threshold equals the value stated in `specs/001-pare-acoustic-recognition/spec.md` (table in the test, with the SC id and spec wording quoted); `GOV-001` is BLOCKED unless `docs/decisions/0001-increment-001-scope.md` has `status: ACCEPTED` with non-empty `decided_by` and `date`; changing the file changes `gate_sha256`
- [X] T116 [P] [US8] Write `tests/contract/test_cli_gate.py`: `pare gate run --phase 1 --gate-config <fixture>` exits 0/10/11 for pass/fail/blocked bundles; writes both report files to `--out-dir`; `pare bench phase1` writes JSON + Markdown with p50/p95 latency, RTF, peak RSS and sizes
- [X] T117 [P] [US8] Write `tests/performance/test_bench_harness.py` (marker `perf`): repeated runs produce stable structure; regression comparator flags > 10% latency or peak-memory increase versus an accepted baseline file and requires an `approved_regression` record to pass
- [X] T118 [P] [US8] Write `tests/integration/test_gate_phase1_e2e.py`: on fixtures + cached smoke corpus, the gate produces a report where SC-102–SC-106 are evaluated with real denominators, SC-101 is PASS with reference toolchain present and BLOCKED without it, SC-107 includes corpus smoke-run evidence, SC-071 includes forbidden-import and file-access evidence

### Implementation for User Story 8

- [X] T119 [US8] Implement `src/pare/evaluation/report_schema.py` (pydantic `EvidenceReport`, `CriterionResult`, criterion statuses `PASS|FAIL|BLOCKED|PENDING_OWNER` (the last only for `owner_approval = true` criteria), overall status `PASS|FAIL|BLOCKED`, `awaiting_owner` list; JSON Schema export to `contracts`-matching file `src/pare/evaluation/schemas/gate-report.schema.json`) and `src/pare/evaluation/uncertainty.py` (Clopper-Pearson via `scipy.stats.beta`)
- [X] T120 [US8] Implement evidence collectors in `src/pare/evaluation/collectors/`: `codec_conformance.py` (reads `artifacts/codec/roundtrip.jsonl`, `differential.jsonl`, golden results), `conversion_fixtures.py` (SC-102 valid/malformed outcomes), `tone_localization.py` (SC-103), `timing.py` (SC-104), `determinism.py` (SC-105), `quantization.py` (SC-106), `corpus_smoke.py` + `resources.py` (SC-107), `tests_summary.py` (pytest JUnit XML), `coverage.py` (SC-070), `offline_guard.py` (SC-071), `data_integrity.py` (SC-072: rights, splits, hashes, leakage), `baselines.py` (SC-073: float32 vs PXR size/error/speed), `environment.py` (SC-074) — each returning numerator/denominator/observed or BLOCKED with reason; `governance.py` (GOV-001: reads `docs/decisions/0001-increment-001-scope.md`, BLOCKED until the owner has recorded an accepted decision, and reports the chosen codec-backend option)
- [X] T121 [US8] Create `configs/gates/phase1.toml` per `contracts/gate-report.md` §1 with every SC-101…SC-107 and SC-070…SC-076 criterion, requirement refs, thresholds copied from spec.md, `min_denominator`, `requires`, plus criterion `GOV-001` (owner decision record for increment scope and Principle I codec interpretation; evidence `governance`)
- [X] T122 [US8] Implement `src/pare/evaluation/gate.py` (`run_gate`: load + hash gate config, run test suites into JUnit XML in a fresh output dir, invoke collectors, evaluate thresholds with tolerances, status precedence, assemble `EvidenceReport`) and `src/pare/evaluation/render_md.py` (Markdown strictly from the JSON model)
- [X] T123 [US8] Implement `src/pare/bench/runner.py` (repeated conversions over a manifest; p50/p95 latency, RTF, peak RSS via `psutil`, byte sizes; baseline comparison with 10% regression rule and approval records) and create `benchmarks/reference-machine.toml` (filled from `pare env fingerprint`, `approved_by` empty pending owner)
- [X] T124 [US8] Implement CLI verbs `src/pare/cli/commands/gate.py` (`gate run`, exit 0/10/11) and `src/pare/cli/commands/bench.py` (`bench phase1`)
- [X] T125 [US8] Create `.github/workflows/nightly.yml` (schedule + `workflow_dispatch`): checkout with submodules, `actions/setup-dotnet` 10.0.302, build cssimg CLI, `uv sync --frozen --all-extras`, `HYPOTHESIS_PROFILE=nightly`, run `pytest -m "reference or slow"`, run `pare gate run --phase 1 --out-dir artifacts/gate-phase1`, upload `artifacts/` (gate reports, codec jsonl, coverage) as workflow artifacts; job never commits evidence and treats exit 11 as a visible non-green status

**Checkpoint**: quickstart §7 passes; deliberate fail/blocked fixtures yield exit 10/11; real Phase 1 gate report generated.

---

## Stage 6: Polish & Cross-Cutting Concerns

**Purpose**: Traceability, documentation, hardening and the formal evidence run

- [X] T126 [P] Write `docs/traceability.md` mapping every FR/NFR/SC in scope for increment 001 to the test files and gate collectors that verify it, listing out-of-scope FR/SC for Phases 2–6, and recording each partial-coverage deferral with its target increment and a link to `docs/decisions/0001-increment-001-scope.md`: FR-003 alternate-config comparison (when a second feature config is introduced), FR-012 full corpus plan (002), FR-016 reverb/mic-filter/resample/time augmentation (002/003), FR-024 independent phonetic label audit tooling (004)
- [X] T127 [P] Update `README.md` (purpose, offline guarantees, install with `uv`, PXR1 reuse and submodule, quickstart link, licence/attribution notes for Speech Commands and voices) and create `CHANGELOG.md` with the 0.1.0 public API and persisted schema versions
- [X] T128 [P] Add `tests/regression/test_logging_privacy.py`: run conversion, import and generation with `DEBUG` logging and assert no sample arrays, transcripts of human speech, absolute paths or environment variable values appear in captured logs (NFR-006, FR-020)
- [X] T129 Run `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pip-audit`, `uv run bandit -r src` and fix all findings in the affected `src/pare/` files
- [X] T130 Run the full suite with coverage (`uv run pytest --cov=pare --cov-branch --cov-report=json --junitxml=artifacts/junit.xml`) and `uv run python tools/check_coverage.py coverage.json`; add missing behavioural tests (never weaken assertions) until core ≥ 90% line / 85% branch and project ≥ 85% line (SC-070)
- [X] T131 Execute every scenario in `specs/001-pare-acoustic-recognition/quickstart.md` on the declared reference machine and record outcomes in `specs/001-pare-acoustic-recognition/quickstart-results.md` (commands, exit codes, observed values, deviations)
- [ ] T132 Run `uv run pare gate run --phase 1 --out-dir artifacts/gate-phase1` in a clean checkout (`git clean -xdf` equivalent in a fresh clone, `uv sync --frozen`) on the reference machine with the reference toolchain present; archive `gate-report.json`/`.md` under `evidence/phase1/<git-revision>/` with the env fingerprint, and leave `owner_approval` empty for the project owner's decision (FR-060 — do not self-certify)

---

## Dependencies & Execution Order

### Stage Dependencies

- **Setup (Stage 1)**: none — start immediately (T004 needs network access to fetch the submodule)
- **Foundational (Stage 2)**: depends on Setup — BLOCKS all stories
- **US1 (Stage 3)**: depends on Foundational
- **US2 (Stage 4)**: depends on Foundational; T104 (near-dedupe) and T091 (E2E) use `pare.features` and `pare.pipeline` from US1 — implement US1 T055–T056 first or run US2 after US1
- **US8 (Stage 5)**: harness tests T112–T117 and T119/T122 depend only on Foundational (synthetic fixtures); collectors T120 and T118 consume US1 and US2 evidence
- **Polish (Stage 6)**: depends on US1, US2, US8

### User Story Dependencies

- **US1 (P1, MVP)**: independent after Foundational
- **US2 (P1)**: independent for generation/registry/splits; dedupe and E2E reuse US1 feature extraction and conversion
- **US8 (P1)**: harness independent; the real Phase 1 gate needs US1 + US2 evidence

### Within Each Story

- Fixture tasks → test tasks (must fail) → implementation → story checkpoint
- US1: T053 → T054 → T055 → T056 → T057 → T058 → T059 → T062 → T063 → T064 → T065 → T066; T060 → T061 after T058; T067–T069 after T064
- US2: T094 → T095 → T096 → T097 → T100 → T101 → T102; T098/T099 after T096; T103–T106, T107, T108 after T100; T109 after T102–T108; T110 after T098, T099, T109
- US8: T119 → T120 → T121 → T122 → T124; T123 before T124; T125 after T122

### Parallel Opportunities

- Setup: T003, T005, T006, T007, T008 in parallel after T001/T002; T008 should be decided by the owner before Stage 3 codec work (T058–T061) is merged
- Foundational tests T009–T016 all in parallel; implementations T017, T019, T020, T021, T023 in parallel
- US1: fixtures T024–T026 in parallel; all US1 test tasks T028–T052 in parallel (distinct files)
- US2: T071–T073 in parallel; tests T075–T091 in parallel; T092/T093 and T098/T099 in parallel
- US8: tests T112–T118 in parallel
- US1 and the US8 harness (T112–T117, T119, T122) can proceed in parallel by different developers

---

## Parallel Example: User Story 1

```text
# Fixtures together:
Task: "T024 Generate fixtures/signals/ with src/pare/tools/make_signal_fixtures.py"
Task: "T025 Generate fixtures/wav-malformed/ with src/pare/tools/make_malformed_wav.py"
Task: "T026 Hand-write fixtures/pxr-malformed/ (R-01…R-17 + profile violations)"

# Failing tests together:
Task: "T031 tests/unit/test_stft.py"
Task: "T032 tests/unit/test_mel.py"
Task: "T034 tests/property/test_quantize.py"
Task: "T036 tests/adversarial/test_pxr_refusals.py"
Task: "T037 tests/codec/test_native_writer_canonical.py"
Task: "T039 tests/codec/test_roundtrip_randomized.py"
```

## Parallel Example: User Story 2

```text
Task: "T078 tests/contract/test_provider_contract.py"
Task: "T079 tests/integration/test_generation_runner.py"
Task: "T082 tests/unit/test_dedupe.py"
Task: "T086 tests/unit/test_splits.py"
Task: "T087 tests/unit/test_freeze_leakage.py"
```

## Parallel Example: User Story 8

```text
Task: "T112 tests/gate/test_status_precedence.py"
Task: "T113 tests/gate/test_report_schema.py"
Task: "T114 tests/unit/test_uncertainty.py"
Task: "T115 tests/gate/test_gate_config_integrity.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Stage 1 Setup → Stage 2 Foundational
2. Stage 3 US1 (tests first, then implementation)
3. **STOP and VALIDATE**: quickstart §1–§5; codec golden + randomized round-trip green; differential
   test green with the reference toolchain
4. Demo: convert WAV → PXR, decode/reconstruct without audio

### Incremental Delivery

1. Setup + Foundational → foundation ready
2. US1 → WAV/PXR conversion validated (MVP)
3. US2 → corpus factory, cached smoke corpus, human import, splits
4. US8 → Phase 1 gate harness and evidence reports
5. Polish → coverage, traceability, formal gate run on the reference machine → **owner decision**
   (Phase 2 planning starts only after explicit Phase 1 approval)

### Parallel Team Strategy

After Foundational: Developer A on US1; Developer B on US2 generation/registry/splits (T071–T103,
T105–T109); Developer C on the US8 harness with synthetic fixtures (T112–T117, T119, T122). Merge
for US2 dedupe/E2E and US8 collectors once US1 is green.

---

## Notes

- Out of scope for these tasks: spec User Stories 3–7 (Phases 2–6), cloud TTS adapters, FastAPI and
  Angular adapters
- Never mark a gate criterion PASS by skipping its evidence; missing toolchains/evidence are BLOCKED
- Never weaken an assertion or change a threshold in `configs/gates/phase1.toml` to turn a gate
  green — that needs a versioned governance decision (FR-059)
- Commit after each task or logical group; keep golden/frozen fixture changes in separate PRs with
  the `gate-change` label
