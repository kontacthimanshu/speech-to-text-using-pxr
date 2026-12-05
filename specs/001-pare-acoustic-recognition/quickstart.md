# Quickstart & Validation Guide: PARE Increment 001

**Feature**: `001-pare-acoustic-recognition` | **Plan**: [plan.md](./plan.md)

Runnable scenarios that demonstrate increment 001 end-to-end. Commands are the contract in
[contracts/cli.md](./contracts/cli.md); expected outputs reference the spec's acceptance scenarios
and success criteria. This is a validation guide, not an implementation.

## 0. Prerequisites

| Need | For | Required? |
|------|-----|-----------|
| Python 3.14 (3.12+ supported) and `uv` | Everything | Yes |
| Git submodule `external/cssimg` at pinned commit | Golden-fixture regeneration, live differential codec test | For SC-101 `verified`; otherwise BLOCKED |
| .NET SDK 10.0.302 | Building the reference `cssimg` CLI | Same as above |
| `piper` executable + approved voice models | Live synthesis | No — cached fixtures cover routine runs |
| `espeak-ng` executable | Live synthesis, phoneme-input samples | No — cached fixtures cover routine runs |

```powershell
git submodule update --init external/cssimg
uv sync --frozen --all-extras
uv run pare env fingerprint --out artifacts/env.json
```

Expected: `artifacts/env.json` lists CPU, threads = 1, Python, lock hash, and (if present) .NET SDK,
cssimg commit, Piper and eSpeak NG versions.

## 1. Convert a WAV and reconstruct without audio (US1, SC-102/104)

```powershell
uv run pare convert fixtures/signals/tone-1000hz-1s.wav --out-dir out/tone
uv run pare pxr decode out/tone/tone-1000hz-1s.pxr --out-npz out/tone/recon.npz --json
```

Expected:
- `out/tone/` contains `tone-1000hz-1s.pxr`, `tone-1000hz-1s.pxr.meta.json`, `tone-1000hz-1s.logmel.npy`.
- PXR header is `PXR1` / `99,80` / `RGB`; every literal is `VVVVVV` (grayscale).
- Decode JSON reports `n_frames: 99`, `original_duration_s: "1.000000"`, conformance status, and
  `files_opened` contains only the `.pxr` and `.pxr.meta.json`.
- The 1 000 Hz tone's peak STFT bin is 32 (= 1000/31.25, ± 1) and its peak Mel band equals the band
  whose centre is nearest 1 000 Hz (SC-103).
- `data/recordings/<wav_sha256>.wav` and `data/pcm/<pcm16_sha256>.pcm16` exist and their hashes
  match the sidecar lineage (retention `retain`, research R-019).

## 2. Stereo / 44.1 kHz input normalisation (US1-2)

```powershell
uv run pare convert fixtures/signals/sweep-stereo-44k1.wav --out-dir out/sweep --json
```

Expected: `normalization.rules.downmix = "mean"`, resample `up/down = 160/441`, duration preserved
from the original sample count; frame count matches the formula in research R-005.

## 3. Refusals before allocation (US1-5, SC-102)

```powershell
uv run pare audio validate fixtures/wav-malformed/*.wav --json
uv run pare pxr decode fixtures/pxr-malformed/r12-hostile-repeat.pxr --json
```

Expected: every malformed fixture is refused with its declared code (e.g. `E-AUDIO-TRUNCATED`,
`E-AUDIO-UNSUPPORTED-FORMAT`, `E-AUDIO-TOO-LONG`, `E-PXR-SYNTAX/R-12`); exit code 2; peak RSS stays
under 64 MiB for the hostile-header fixtures (asserted by the adversarial suite).

## 4. Determinism (SC-105)

```powershell
uv run pare convert-batch fixtures/signals --out-dir out/run1
uv run pare convert-batch fixtures/signals --out-dir out/run2
uv run python -m pare.tools.compare_dirs out/run1 out/run2
```

Expected: identical SHA-256 for every `.pxr`, sidecar and `.npy`.

## 5. Codec conformance (SC-101)

```powershell
uv run pytest tests/codec -m "not reference"           # golden + 1 000 randomized round-trips (offline)
uv run pytest tests/codec -m reference                 # live differential vs cssimg (needs .NET)
```

Expected: 100% exact pixel round-trip on ≥ 1 000 randomized matrices and all golden fixtures;
native output byte-identical to reference on golden + randomized differential corpus. Without .NET
the `reference` tests are reported as BLOCKED by the gate, not skipped-as-pass.

## 6. Corpus factory smoke run (US2, SC-107)

```powershell
uv run pare corpus generate configs/corpus/smoke-words.manifest.toml --cache-only --json
# Live (optional, local engines installed):
uv run pare corpus generate configs/corpus/smoke-words.manifest.toml --provider piper --max-requests 20
# interrupt with Ctrl+C, then:
uv run pare corpus generate configs/corpus/smoke-words.manifest.toml --provider piper --resume <RUN_ID>
uv run pare corpus import fixtures/human/speech-commands-subset --rights configs/rights/speech-commands.toml --kind human
uv run pare corpus dedupe; uv run pare corpus validate
uv run pare corpus coverage --manifest configs/corpus/smoke-words.manifest.toml --source all --json
uv run pare corpus split --policy configs/splits/phase1.toml --id phase1-smoke
uv run pare corpus freeze --split phase1-smoke; uv run pare corpus audit --frozen phase1-smoke
uv run pare corpus export --out out/bundle --split phase1-smoke
```

Expected:
- `--cache-only` makes zero synthesis calls (network disabled; asserted by test).
- Resume reuses verified cached items, re-plans incomplete ones, never exceeds `max_requests`.
- Every accepted sample record has all FR-017 fields; duplicates grouped, not counted twice.
- Leakage audit: `pass` for recording, family, speaker/base-voice and duplicate checks.
- Coverage report lists phone × context counts, gaps, the deliberately unsupported word-initial `NG`
  context under `unsupported_contexts`, and human vocabulary coverage per word.
- Generation never exceeds `max_requests_per_s`; the export bundle's `bundle.json` hashes verify.

## 7. Phase 1 gate (US8, SC-075)

```powershell
uv run pare gate run --phase 1 --out-dir artifacts/gate-phase1
echo $LASTEXITCODE
```

Expected: `artifacts/gate-phase1/gate-report.json` and `.md` with every SC-101…SC-107 and
SC-070…SC-075 criterion, denominators and status; `GOV-001` BLOCKED until the owner has accepted
`docs/decisions/0001-increment-001-scope.md`; `SC-076` shown as pending owner approval; exit 0
(PASS), 10 (FAIL) or 11 (BLOCKED — e.g. reference codec toolchain, required voices or owner decision
absent).
Deliberately failing/blocked gate fixtures under `tests/gate/fixtures/` must yield 10 and 11.

## 8. Full automated suite

```powershell
uv run ruff check . ; uv run mypy src
uv run pytest --cov=pare --cov-branch -p no:randomly
uv run python tools/check_coverage.py coverage.json
uv run pip-audit ; uv run bandit -r src
```

Expected: all pass; core packages ≥ 90% line / 85% branch, project ≥ 85% line.
