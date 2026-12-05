# Phase 0 Research: PARE Increment 001 — WAV-to-PXR and Research Foundations

**Feature**: `001-pare-acoustic-recognition` | **Date**: 2026-12-05 | **Plan**: [plan.md](./plan.md)

Each entry: **Decision / Rationale / Alternatives considered**. Every NEEDS CLARIFICATION in the
plan's Technical Context is resolved here. Owner answers received during planning:

- PXR specification and codec live in
  `C:\Users\konta\source\repos\html-user-experience-synthesis\external\cssimg`
  (`https://github.com/kontacthimanshu/css-approximation-of-an-image.git`, observed commit `876c7ce`).
- Phase 1 TTS: local **Piper + eSpeak NG**; cloud providers optional, off by default.

---

## R-001: Which PXR is "the approved PXR specification and codec"

**Decision**: The approved format is **PXR1** as defined normatively by
`external/cssimg/specs/003-pxr-compact-representation/contracts/pxr-format.md` (grammar, semantics,
canonical output §5, prohibited constructs §6, refusal taxonomy R-01…R-17 §7, writer conformance §8,
versioning §10). The approved codec is the C# `Cssimg.Pxr` library and `cssimg pxr` CLI
(`contracts/cli.md`, exit codes 0/1/2/4/5) at a pinned submodule commit. PARE vendors the repository
as a git submodule at `external/cssimg`, pinned to the commit used for golden-fixture generation.

**Rationale**: Constitution Principle I and FR-005 require reuse of the existing specification and
codec. Pinning by commit makes the contract version and the reference encoder reproducible, and the
format's own §10 guarantees that `PXR1` documents are never reinterpreted.

**Alternatives considered**: *Copy the contract text into this repo only* — loses the executable
reference codec needed as a conformance oracle. *Depend on a published package* — none exists.

---

## R-002: How a Python engine reuses a C# codec

**Decision**: A `PxrCodec` port with two interchangeable backends:

1. **`reference` backend** — invokes the pinned `cssimg pxr` CLI (built from the submodule with the
   pinned .NET SDK `10.0.302`). It is the **conformance oracle** and the generator of all codec
   golden fixtures. Encoding goes through a lossless 8-bit RGB PNG intermediary
   (`cssimg pxr encode x.png --from image --format rgb --pxr-profile readable`), since the reference
   CLI accepts CSS or image input, not raw matrices. Decoding uses the reference's own decoder via
   `cssimg pxr render doc.pxr --out x.png --raster png --force` and reads the PNG with a small
   stdlib-only PNG reader (`pare.pxr.png`), so the oracle never relies on the native PXR parser it
   is meant to check (`cssimg pxr decode` only reports validity, it does not emit pixels).
2. **`native` backend** — a pure-Python strict PXR1 reader and canonical writer (Readable profile)
   implementing contract §2–§8 and the cssimg research decisions D-007 (bounds before allocation),
   D-008 (analytic cost; ties literal → RLE → palette; palette only if strictly smaller), D-009
   (palette order: descending frequency, ties by `(R,G,B,A)`), D-010 (Readable: one row per line,
   repetitions end at row boundary) and D-013 (output depends only on matrix, profile, format,
   grammar version).

The default backend is the configuration value `pxr.backend`, set according to the owner's decision
in `docs/decisions/0001-increment-001-scope.md` (option A: `native`; option B: `reference`). Under
option A the native backend is the runtime default (offline, no .NET needed). It may be **claimed
compatible** only while it is byte-identical to the reference backend on: all committed golden
fixtures, the cssimg repository's own PXR test fixtures, and the randomized differential corpus
(SC-101). If the reference toolchain is unavailable, the differential test reports **BLOCKED** and
the compatibility claim is withheld; committed golden fixtures still run.

**Rationale**: Runtime recognition must be offline and Python-only (FR-048/FR-049), yet Principle I
forbids an "invented replacement claiming compatibility". Treating the C# codec as the authority and
proving the native backend byte-identical against it satisfies both. Decoding is the hot path for all
later phases and is simple and fully specified; encoding canonicalisation is the risk, which the
differential test isolates.

**Alternatives considered**:

- *Reference backend only (subprocess for every encode/decode)* — always conformant, but makes .NET a
  hard runtime dependency for every recognition call and costs a process spawn per file. Kept as a
  selectable backend (`--pxr-backend reference`).
- *pythonnet / in-process CLR hosting* — fragile across platforms and Python versions; adds a heavy
  runtime coupling.
- *Native backend without a differential oracle* — would be an unverified reimplementation;
  prohibited by Principle I.

---

## R-003: Acoustic matrix → PXR1 mapping ("acoustic PXR profile")

**Decision**:

| Aspect | Value |
|--------|-------|
| Pixel format | `RGB` (no alpha required, so none written; FR-004) |
| Pixel value | Grayscale `v ∈ {0…255}` written as `R=G=B=v` (hex `VVVVVV`) |
| Width (columns) | Time frames, column `t` = frame `t` |
| Height (rows) | Mel bands; **row 0 = highest Mel band**, row 79 = lowest (conventional spectrogram display orientation) |
| Serialization profile | `Readable` (reference default; one Mel band per line) |
| Max dimension | Reference default `4096` per dimension (cssimg D-007) |

Orientation, mapping and timing are not representable inside PXR1 (it forbids non-pixel
constructs, §6), so they live in a **sidecar** `<name>.pxr.meta.json` bound to the PXR bytes by
SHA-256 (see `contracts/acoustic-pxr-profile.md`).

**Rationale**: Mel bands on one axis and frames on the other satisfies Principle I. RGB grayscale is
the constitution's stated rule for an RGB codec. Readable profile keeps one band per line for
inspection. Highest-band-first rows render as a conventional spectrogram with no transform.

**Alternatives considered**: *Rows = frames* — makes width 80 and height unbounded by the line
layout; worse readability and a conventional render would be transposed. *RGBA with alpha 255* —
adds 2 bytes per literal for no information.

---

## R-004: Reference audio normalisation

**Decision**: Accept RIFF/WAVE (`WAVE_FORMAT_PCM` 8/16/24/32-bit integer, `WAVE_FORMAT_IEEE_FLOAT`
32/64-bit, and `WAVE_FORMAT_EXTENSIBLE` wrapping those), 1–8 channels, 8 000–192 000 Hz. Normalise to
mono by arithmetic mean of channels; resample to 16 000 Hz with `scipy.signal.resample_poly`
(Kaiser window, β = 5.0, rational up/down from `gcd`); represent as float64 in [-1, 1]; record
16-bit PCM (round-half-even, saturating) as the canonical normalised PCM artifact. No gain
normalisation, no DC removal, no trimming in the reference configuration. Duration is computed from
original sample count / original rate and preserved separately from normalised length.

Anything else (A-law/µ-law, ADPCM, compressed, malformed headers, zero data length, NaN/Inf floats)
is refused with a structured error before decoding sample data.

**Rationale**: FR-002 and edge cases require supported stereo/arbitrary-rate input to follow
recorded rules without timing loss. Mean downmix and polyphase resampling are deterministic and
documented; no gain change keeps absolute levels meaningful for the fixed dB mapping (R-006).

**Alternatives considered**: *`soundfile`/libsndfile* — broader formats, but a native dependency and
the header must be validated before any library allocates. *Peak or loudness normalisation* — would
make the absolute dB scale per-file; kept as a non-reference ablation option.

---

## R-005: STFT and log-Mel reference parameters (Feature config `pare-logmel-ref-v1`)

**Decision**:

| Parameter | Value |
|-----------|-------|
| Sample rate | 16 000 Hz |
| Window | Hann, **periodic**, 400 samples (25 ms) |
| Hop | 160 samples (10 ms) |
| FFT size | 512 (zero-padded), one-sided → 257 bins, bin width 31.25 Hz |
| Framing | No centring. Frame `t` covers samples `[160t, 160t + 400)`. Signal end is zero-padded to complete the last frame. Frame count `T = 1` if `N ≤ 400`, else `1 + ceil((N − 400) / 160)`. |
| Frame time | Start `160t / 16000` s; centre `(160t + 200) / 16000` s (recorded in sidecar) |
| Power spectrum | `|X|² / (Σw)²`, so a full-scale sine maps to ≈ −6.02 dB per bin peak (documented constant) |
| Mel scale | HTK formula `2595·log10(1 + f/700)` |
| Mel filters | 80 triangular filters, 0–8 000 Hz, unit peak height (no area normalisation) |
| Log | `10·log10(max(P_mel, 1e-10))` dB |

**Rationale**: Matches the constitution's reference starting configuration and fixes every free
parameter the constitution says must be recorded (window, FFT, padding, range, floor, scaling,
orientation). Non-centred framing makes frame-time mapping exact and trivially invertible for
alignment. 512-point FFT is the smallest power of two ≥ 400.

**Alternatives considered**: *Centred framing with reflect padding* (librosa default) — extra
padding convention to record and frames that see mirrored signal. *Slaney mel / area normalisation*
— fine alternative; becomes a versioned variant if ever needed. *librosa as the implementation* —
pulls numba/llvmlite (Python-version lag); librosa is not used at runtime.

---

## R-006: Log-power to grayscale mapping (`pare-gray-fixed-v1`)

**Decision**: Fixed absolute range, not per-utterance: `L = clip(dB, −100, 0)`,
`v = round_half_even(255 · (L + 100) / 100)`. Normalised intensity `n = (L + 100) / 100 ∈ [0, 1]`;
decoded `n̂ = v / 255`. Values with `dB < −100` or `dB > 0` are **saturated** and counted separately
(below-floor and above-ceiling counts), excluded from the quantization error bound. Quantization step
≈ 0.392 dB. Inverse for reconstruction: `dB̂ = 100·v/255 − 100`.

**Rationale**: SC-106 bounds error at 0.5/255 for nearest-integer mapping; this mapping meets that
bound by construction and is testable from documented maths. A fixed range keeps pixels comparable
across utterances and voices (per-file min/max would destroy absolute level information and make
silence look like speech).

**Alternatives considered**: *Per-utterance min-max* — kept as a labelled ablation; not the
reference. *−80…0 dB range* — clips more low-level speech energy; the measured saturation report
(FR-009) will show whether the range needs a versioned revision.

---

## R-007: Python version and dependency set

**Decision**: CPython **3.14** reference interpreter (installed on the reference machine), supported
range `>=3.12,<3.15`; CI matrix 3.12 and 3.14 on Ubuntu 24.04 and Windows Server 2025. Project and
lock managed with **uv** (`pyproject.toml` + `uv.lock`, hashes recorded).

| Purpose | Choice |
|---------|--------|
| Numerics / DSP | `numpy`, `scipy` |
| Config & schemas | `pydantic` v2 (TOML config via stdlib `tomllib`; JSON Schema export) |
| CLI | stdlib `argparse` (no framework dependency) |
| Visualisation (optional extra `viz`) | `matplotlib` (Agg backend), PNG output |
| Tests | `pytest`, `hypothesis`, `pytest-cov` (branch coverage), `pytest-timeout`, `pytest-socket` (network guard) |
| Quality | `ruff` (lint + format), `mypy --strict` |
| Security | `pip-audit`, `bandit` |
| Peak memory | stdlib `tracemalloc` (Python heap) + `psutil` (RSS high-water) |

**Rationale**: FR-049 mandates Python + NumPy/SciPy with pinned dependencies. Keeping the runtime set
small (numpy, scipy, pydantic, psutil) limits supply-chain surface. TTS engines are invoked as
external executables, so their Python/ONNX compatibility never constrains the core.

**Alternatives considered**: *Poetry / pip-tools* — uv is faster and produces a cross-platform lock.
*Click/Typer* — not needed for the verb set. *librosa / torchaudio* — heavy; see R-005.

---

## R-008: TTS providers for the corpus factory

**Decision**: Provider-neutral `SynthesisProvider` port with capability negotiation. Phase 1
adapters:

| Adapter | Engine | Mode | Notes |
|---------|--------|------|-------|
| `piper` | Piper neural TTS (`piper` executable, ONNX voices) | Local, offline | Multi-speaker models supply distinct voice IDs; each voice model card's licence recorded; `--length-scale`, `--noise-scale`, `--noise-w`, speaker id recorded |
| `espeak-ng` | eSpeak NG formant synthesiser | Local, offline | Explicit phoneme input (`[[...]]` mnemonics), rate/pitch/variant controls; GPL-3.0 (compatible with this repo's GPL-3.0) |
| `cached` | Replays committed/generated assets by request hash | Offline | Default in tests; no synthesis, no network |
| `fake` | Deterministic synthetic tones per request | Test double only | Exercises the contract; **never counts as generated-speech evidence** |

Cloud adapters (Azure/Google/Polly) are out of scope for 001 beyond the port; they are disabled by
default and would require credentials from the environment and a budget ceiling.

Piper and eSpeak NG are **independently implemented engines** (neural vs formant), which satisfies
"at least two independently implemented synthesis engines" for later provider-held-out experiments.
Different Piper speakers inside one multi-speaker model are recorded with a shared `base_model_id`
so they are never mis-counted as independent providers; whether they count as distinct voice
*identities* is decided by the curator and recorded (FR-012).

**Rationale**: Owner choice; both are free, offline and scriptable, keeping routine runs
network-free (NFR-001) and costless.

**Alternatives considered**: Cloud-first — rejected by owner for Phase 1. *Coqui XTTS* — voice
cloning model; cloning is prohibited without consent (FR-020).

---

## R-009: Human-speech fixture for Phase 1

**Decision**: Commit a small attributed subset (≤ 20 clips) of **Google Speech Commands v0.02**
(CC BY 4.0) as the Phase 1 human import fixture, with licence, attribution, speaker hash and
original filename in the registry. Full dataset download is an explicit, network-enabled command,
disabled in offline mode.

**Rationale**: User Story 2's independent test requires importing a licensed human fixture and
verifying split isolation. CC BY 4.0 permits redistribution with attribution. Speaker IDs in Speech
Commands file names enable speaker-disjoint split tests.

**Alternatives considered**: *TIMIT* — licence restricts redistribution; only usable where
authorised, never committed. *Self-recorded clips* — need consent records; possible later.

---

## R-010: Phoneme inventory v1

**Decision**: `en-US-arpabet39-v1`: the 39-phone CMU/ARPAbet benchmark set (stress digits stripped for
the evaluation inventory, retained as a separate stress attribute), with a versioned table mapping
each to IPA and to eSpeak NG mnemonics, and a documented list of differences from broader IPA
(e.g. no separate flap, syllabic consonants, glottal stop). Indian English (`en-IN`) mapping is a
separate versioned dialect table started in 001 and expanded in Phase 4. Pronunciations come from a
versioned CMUdict snapshot (BSD-style licence) plus a PARE override lexicon.

**Rationale**: Constitution III/FR-013 accept an initial 39-phone set if differences are documented;
CMUdict is the de-facto source for it.

**Alternatives considered**: *Full IPA inventory from day one* — premature for Phase 1, which only
needs coverage planning and labels.

---

## R-011: Near-duplicate detection

**Decision**: Two tiers. (1) Exact: SHA-256 of normalised 16-bit PCM. (2) Near: compare float
log-Mel matrices (not PXR — this is corpus hygiene, not recognition) with frame-wise mean absolute
dB difference after length check (`|ΔT| ≤ 2 frames`); pairs below a configured threshold
(initial 1.0 dB, tuned on the smoke corpus and recorded) are grouped into a duplicate family; only one
member counts as an independent realisation. Candidate pairs are restricted to same text + same base
voice to keep cost O(n per bucket).

**Rationale**: FR-012/FR-018 require that identical or acoustically near-identical generations not
inflate counts. Deterministic TTS (eSpeak) with unchanged settings produces exact duplicates; Piper
with fixed noise parameters can produce near-duplicates.

**Alternatives considered**: *Perceptual audio fingerprinting (Chromaprint)* — tuned for music; extra
native dependency. *DTW distance* — more robust but heavier; reserved for Phase 2 tooling.

---

## R-012: Split assignment and leakage control

**Decision**: Deterministic assignment by grouping key, not by sample: key = `(source_type,
base_voice_id or speaker_hash)`; augmentation and duplicate families inherit their source's split.
Assignment = `SHA-256(split_salt ‖ group_key)` mod 1000 against configured role proportions, plus
explicit overrides for intentional regimes (Phase 2 same-speaker experiment marks speaker overlap
allowed but keeps recording/family disjoint). Frozen manifests list sample IDs + content hashes and
are themselves hashed; a leakage audit checks recording, family, speaker/base-voice, near-duplicate
and text/template overlap across roles and fails on any unapproved overlap.

**Rationale**: FR-021–FR-023; hashing makes splits reproducible without stored randomness.

**Alternatives considered**: *Random per-sample split with seed* — leaks speakers/families.

---

## R-013: Gate harness, statuses and exit codes

**Decision**: `pare gate run --phase 1` evaluates a versioned gate definition
(`configs/gates/phase1.toml`, hash recorded) against evidence produced in a clean run, and writes
`gate-report.json` (schema in `contracts/gate-report.md`) and `gate-report.md`. Status per criterion
and overall: `PASS`, `FAIL`, `BLOCKED`. Process exit codes: `0` PASS; `10` FAIL; `11` BLOCKED;
`2` invalid input; `4` invalid arguments; `5` internal error. Overall precedence: any FAIL → FAIL;
else any BLOCKED → BLOCKED; else PASS. Phase-1 SCs that need the reference codec (live differential)
are BLOCKED when the toolchain is absent.

**Rationale**: FR-055/SC-075: nonzero on failure or blockage, distinguishable statuses. Exit codes
2/4/5 deliberately match cssimg's meanings for familiarity; 10/11 avoid colliding with cssimg's 1
(`NotLossless`).

**Alternatives considered**: *Single nonzero code* — loses FAIL vs BLOCKED distinction for CI.

---

## R-014: Resource limits (Phase 1 defaults, configurable, recorded)

**Decision**: WAV file ≤ 64 MiB; declared duration ≤ 40.0 s (⇒ ≤ 3 999 frames < 4 096 PXR
dimension limit); channels ≤ 8; sample rate 8 000–192 000 Hz; estimated working memory for a
conversion ≤ 512 MiB, computed from header fields before reading samples; PXR decode limit = 4 096
per dimension (reference default) and file ≤ 16 MiB. Batch concurrency default = 1 (deterministic
order), max 8.

**Rationale**: NFR-005/FR-002 require limits before allocation; aligning duration with the codec's
default dimension bound avoids silently resizing time (Principle I forbids it). Longer audio is a
Phase 5 concern (chunking with explicit continuity metadata), not 001.

**Alternatives considered**: *Raise PXR max-dimension* — allowed by cssimg as an explicit option, but
unnecessary for isolated words and short phrases.

---

## R-015: Reference machine and performance reporting

**Decision**: The reference machine is declared in `benchmarks/reference-machine.toml` (CPU model,
cores, threads used = 1, RAM, OS, Python, NumPy/SciPy BLAS info) captured by `pare env fingerprint`
and approved by the owner before the first formal benchmark. Initial candidate: the owner's Windows
11 development workstation; CI runners are used only for functional tests, never for accepted
performance baselines. Phase 1 reports p50/p95 conversion latency, real-time factor, peak RSS, bytes
(WAV, float `.npy`, PXR, sidecar), PXR compression ratio vs literal-only and vs float32; no
performance threshold is gated in Phase 1 except the >10% regression rule once a baseline is accepted.
BLAS threads pinned via `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`.

**Rationale**: FR-057/SC-074. Shared CI hardware produces flaky timing (cssimg D-014 made the same
observation).

**Alternatives considered**: *GitHub-hosted runner as reference* — noisy; rejected.

---

## R-016: Offline enforcement and forbidden-path instrumentation

**Decision**: (1) Tests run with `pytest-socket` `--disable-socket` by default; network tests are
marked `@pytest.mark.network` and excluded unless `PARE_ALLOW_NETWORK=1`. (2) A runtime guard in the
CLI/library refuses network-capable providers unless `network.enabled = true` in config.
(3) Recognition-input instrumentation: the PXR-consuming entry point accepts only a
`DecodedPxrMatrix` value type constructible solely by the PXR decoder; an audit hook
(`sys.addaudithook` on `open`) in integration tests records file reads during reconstruction and
asserts that no `.wav` or float-feature file is opened (US1 scenario 7, FR-008, SC-071).
(4) A dependency deny-list test fails if ASR packages (e.g. `whisper`, `vosk`, `speech_recognition`,
`transformers`, `torchaudio.pipelines`) are importable in the runtime environment or imported by
`pare`.

**Rationale**: Principle II/V require *proof* that no forbidden path produces primary output.

**Alternatives considered**: *Code review only* — not machine-verifiable.

---

## R-017: CI and repository workflow

**Decision**: GitHub Actions (repository is on GitHub). `ci.yml` on every PR: ruff, mypy, pip-audit,
bandit, unit/property/golden/contract/adversarial tests with coverage thresholds, cached E2E smoke
corpus, gate-config/manifest change detection (requires `gate-change` label + owner review via
CODEOWNERS). `nightly.yml` (scheduled + manual): build cssimg reference CLI, live differential codec
test, full Phase 1 gate, controlled local TTS generation into a non-frozen workspace, robustness
suite, performance report artifact upload. Hypothesis profile `ci` uses a fixed derandomised seed for
PR runs; `nightly` explores further and stores failures as regression examples.

**Rationale**: FR-054. Mirrors the CI/nightly split already used in the cssimg repository.

**Alternatives considered**: *Azure Pipelines* — no existing setup.

---

## R-018: Coverage policy mechanics

**Decision**: `coverage.py` with branch coverage; per-package thresholds enforced by a small check
script reading `coverage.json`: `pare.pxr`, `pare.features`, `pare.audio`, `pare.quantize`,
`pare.pipeline`, `pare.evaluation` ≥ 90% line / ≥ 85% branch ("core" for increment 001); whole
`pare` package ≥ 85% line. Excluded: generated code, `pare/_version.py`, optional `viz` rendering bodies are **not**
excluded.

**Rationale**: FR-056/SC-070 name core recognition, PXR integration and evaluation; in 001 the core
consists of the conversion chain and the gate/metrics code.

**Alternatives considered**: *Single global threshold* — would let core modules hide behind tests of
peripheral code.

---

## R-019: Retention of original audio and normalised PCM

**Decision**: `convert` stores the original WAV bytes at `data/recordings/<wav_sha256>.wav` and the
canonical normalised PCM (16-bit LE, mono, 16 kHz) at `data/pcm/<pcm16_sha256>.pcm16` through the
content store before feature extraction. Float features (`.npy`) and the PXR + sidecar are published
after verification. Each recording carries a retention policy:

- `retain` (default for synthetic and licensed public audio): originals kept; PCM reproducibility is
  proven by re-normalising the stored WAV and comparing bytes.
- `delete_after_features` (option for consented human audio): originals deleted only after a
  verified conversion; a `RetentionEvent` (artifact kind, hash, policy, UTC time, reason) is appended
  to `data/retention-log.jsonl`; the hash enters a deleted-content registry; importers and cached
  providers refuse to regenerate it with `E-RETENTION-DELETED`. The PXR + sidecar remain fully
  reconstructible; lineage hashes are kept as audit facts (sidecar rule S-06).

**Rationale**: Principle I: "Original WAV bytes (subject to retention policy), normalized PCM,
floating-point acoustic features and the generated PXR matrix SHALL be retained or reproducibly
reconstructible", and FR-007: "Deleted personal data must not be silently regenerated".

**Alternatives considered**: *Record only the input path and hash* — reconstructibility would depend
on files outside PARE's control. *Never delete* — conflicts with consent-based retention for human
speech (Principle III, FR-020).

---

## R-020: Corpus coverage, export bundles and rate limiting

**Decision**:

- **Coverage** (`pare corpus coverage`): phone × context type × source type matrix of accepted,
  independent samples (one per duplicate family) from `expected_phones`; zero-coverage phone classes
  listed as gaps; manifest targets marked `expect_unsupported` and provider-rejected contexts listed
  under `unsupported_contexts` with reasons (never fabricated). Human vocabulary coverage reports
  speakers and clips per vocabulary item and accent counts. Coverage labels are *intended* phones,
  reported as such (the actual phones are not verified in Phase 1).
- **Export/import** (`pare corpus export|import --bundle`): directory bundle with `bundle.json`
  listing every file and SHA-256; import verifies every hash (`E-BUNDLE-HASH`); samples without
  approved rights or with deleted originals are excluded and listed.
- **Rate limiting**: token bucket `max_requests_per_s` per provider on an injectable clock, applied
  in addition to the request budget and concurrency bound.

**Rationale**: FR-014 (generate *and verify* coverage), FR-019 (human coverage verified, not
presumed), FR-018 ("rate limits … import/export").

**Alternatives considered**: *Defer coverage to Phase 4* — FR-014 is within increment 001's
"initial" range; the smoke corpus must already show what it covers and what it can't.
