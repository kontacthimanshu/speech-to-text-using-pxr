# PARE: PXR Acoustic Recognition Engine

PARE is a research engine. It asks whether speech can be turned into text using acoustic matrices
stored in the existing **PXR1** image format, recognised by transparent, explainable algorithms.
It is not a wrapper around an external speech-recognition service.

This repository holds **increment 001**: Phase 1 (WAV → log-Mel → PXR → exact matrix
reconstruction), the shared AI-speech corpus factory, and the reproducible gate harness. Word,
phoneme and continuous recognition (Phases 2–6) are specified but not yet built.

- Specification: [`specs/001-pare-acoustic-recognition/spec.md`](specs/001-pare-acoustic-recognition/spec.md)
- Constitution: [`.specify/memory/constitution.md`](.specify/memory/constitution.md)
- Run guide with expected outputs: [`quickstart.md`](specs/001-pare-acoustic-recognition/quickstart.md) and its [recorded results](specs/001-pare-acoustic-recognition/quickstart-results.md)

> **Status.** **Phase 1: PASS, approved** on 2026-12-05. One-page result:
> [`evidence/phase1/add16a5/README.md`](evidence/phase1/add16a5/README.md). Owner decisions are
> taken by the agent under the owner's written delegation
> ([ADR 0002](docs/decisions/0002-owner-delegation.md)) and are recorded as such. See
> [Phase 1 status](#phase-1-status) for what was decided and the known limitations.

---

## What it does

```
 WAV ──validate──► normalise (mono, 16 kHz, PCM16) ──► STFT ──► 80-band log-Mel (dB)
                                                                    │
                       fixed, documented dB → 0..255 grayscale mapping
                                                                    ▼
         name.pxr  (PXR1 text, RGB with R = G = B, width = frames, height = Mel bands)
         name.pxr.meta.json (sidecar: timing, mapping, feature config, hashes, lineage)
         name.logmel.npy    (float features, kept only as an explicit baseline)
```

- **Exact round-trip.** The `.pxr` decodes back to exactly the same 8-bit matrix. Using only the
  sidecar, you also recover dB values, frame times and the original duration. No WAV or float
  file is read.
- **Measured, not assumed.** Quantisation is lossy relative to the float features. Every sidecar
  records the error and saturation counts, so nothing implies the WAV can be reconstructed.
- **Safe on hostile input.** Malformed WAV/PXR files are refused with structured codes such as
  `E-AUDIO-TRUNCATED` or `E-PXR-SYNTAX/R-12`, before any large buffer is allocated.
- **Deterministic.** Same input, configuration and environment give byte-identical artifacts.
- **Offline by default.** Network access needs both `--allow-network` and `network.enabled = true`.
  Tests run with sockets disabled.
- **Corpus factory.** Manifest-driven speech generation through pluggable synthesis providers
  (Piper, eSpeak NG, and a deterministic fake for tests). It supports budgets, resume, cache-only
  replay, deduplication, rights records, leakage-safe splits, freezing and audits.
- **Gates.** `pare gate run` turns the success criteria into machine-readable evidence with
  PASS, FAIL or BLOCKED and denominators. The tool never writes approvals itself.

## Install

Requirements: Python 3.12–3.14 and [`uv`](https://docs.astral.sh/uv/). Everything else is pinned
in `uv.lock`.

```powershell
git clone <this repository> && cd speech-to-text-using-pxr
uv sync --frozen --all-extras          # --all-extras adds matplotlib for `pare viz`
uv run pare --help
uv run pare env fingerprint --out artifacts/env.json   # record the environment (threads = 1)
```

Optional extras:

| Need | For | Setup |
|------|-----|-------|
| `external/cssimg` + .NET SDK | Reference PXR codec (`--pxr-backend reference`) and the live differential codec tests | `uv run python tools/fetch_cssimg.py`, then see [`docs/pxr-integration.md`](docs/pxr-integration.md) |
| `piper` executable and approved voices | Live synthesis | [`docs/provider-setup.md`](docs/provider-setup.md) |
| `espeak-ng` executable | Live synthesis and phoneme input | [`docs/provider-setup.md`](docs/provider-setup.md) |

Without these, the native codec is used and the dependent tests and gate criteria report
**BLOCKED**. They never pass by default.

## Configuration

Commands read `./pare.toml` if present (or `--config FILE`). Paths are relative to the config
file. Absolute paths, and any key that looks like a credential, are refused.

```toml
[paths]
data_root  = "data"         # content-addressed store: recordings, PCM, corpus registry
cache_root = "data/cache"   # synthesis cache (enables --cache-only replay)

[network]
enabled = false              # plus --allow-network on the command line

[pxr]
backend = "native"           # or "reference" (needs the built cssimg CLI)

[limits]
max_duration_s = 40.0        # refuse longer audio before decoding
pxr_max_dimension = 4096
```

The defaults are in [`pare.toml`](pare.toml). The reference feature configuration
(`pare-logmel-ref-v1`: 25 ms Hann window, 10 ms hop, 512-point FFT, 80 Mel bands, 0–8 kHz,
HTK Mel scale, and a fixed −100…0 dB mapping) is in
[`configs/features/pare-logmel-ref-v1.toml`](configs/features/pare-logmel-ref-v1.toml) and
[`docs/dsp-reference.md`](docs/dsp-reference.md).

## CLI usage

Global options go **before** the verb: `pare [--json] [--config FILE] [--allow-network]
[--pxr-backend native|reference] <verb> …`. With `--json`, every command prints exactly one JSON
object. Exit codes are listed [below](#exit-codes).

### Example 1: convert one WAV and look at the result

```powershell
uv run pare convert fixtures/signals/tone-1000hz-1s.wav --out-dir out/tone
uv run pare pxr inspect out/tone/tone-1000hz-1s.pxr          # header, histogram, quantisation, timing
```

`out/tone/` now holds `tone-1000hz-1s.pxr`, `.pxr.meta.json` and `.logmel.npy`. The PXR header
reads `PXR1` / `99,80` / `RGB`: 99 frames by 80 Mel bands, grayscale. The source WAV and its
normalised PCM are stored content-addressed under `data/recordings/` and `data/pcm/`, with hashes
recorded in the sidecar lineage. Use `--retention delete_after_features` to keep only hashes.

### Example 2: reconstruct the matrix without the audio

```powershell
uv run pare --json pxr decode out/tone/tone-1000hz-1s.pxr --out-npz out/tone/recon.npz
```

```json
{"status": "ok", "width": 99, "height": 80, "n_frames": 99, "original_duration_s": "1.000000",
 "codec_backend": "native", "reference_conformance": "verified", "timing_unknown": false,
 "files_opened": ["out\\tone\\tone-1000hz-1s.pxr", "out\\tone\\tone-1000hz-1s.pxr.meta.json"], "...": "..."}
```

`recon.npz` contains `gray` (uint8), `db` (float32, the dequantised dB values) and `frame_start_s`.
`files_opened` shows that only the PXR and its sidecar were read. Without a sidecar the matrix
still decodes, but it is marked `timing_unknown`.

### Example 3: stereo or other sample rates

```powershell
uv run pare --json convert fixtures/signals/sweep-stereo-44k1.wav --out-dir out/sweep
```

The record shows the normalisation that was applied (`downmix = "mean"`, `up/down = 160/441`
polyphase resampling). The duration is still taken from the original sample count.

### Example 4: validate untrusted audio, and see refusals

```powershell
uv run pare audio validate fixtures/wav-malformed/*.wav        # exit 2: every file refused
uv run pare --json pxr decode fixtures/pxr-malformed/r12-hostile-repeat.pxr
```

```json
{"status": "refused", "refusal": {"code": "E-PXR-SYNTAX", "rule": "R-12",
 "message": "repetition claims 999999999999999999 cells but only 2 remain at line 4, column 1, byte 13 (R-12)", "...": "..."}}
```

### Example 5: batch conversion and determinism

```powershell
uv run pare convert-batch fixtures/signals --out-dir out/run1 --jobs 4
uv run pare convert-batch fixtures/signals --out-dir out/run2
uv run python -m pare.tools.compare_dirs out/run1 out/run2     # "identical", exit 0
```

Each batch writes `convert-batch-report.jsonl`, one line per input with its status or refusal. One
bad file never stops the batch. Ctrl+C finishes the current item and exits 6. `compare_dirs`
skips that run log by default (it contains per-run ids) and says so in its output.

### Example 6: pictures for humans

```powershell
uv run pare viz fixtures/signals/two-tone-440-3000hz.wav --kind all --out out/two-tone.png
```

The PNG shows the waveform, a log-Mel panel and the exact decoded PXR values. The colour map is
for display only and is never used as a feature.

### Example 7: generate a synthetic corpus (offline, fake provider)

```powershell
uv run pare corpus plan configs/corpus/demo-fake.manifest.toml --out plan.json
uv run pare corpus generate configs/corpus/demo-fake.manifest.toml --provider fake --max-requests 20
#   exit 6 (budget exhausted); note the run_id it prints
uv run pare corpus generate configs/corpus/demo-fake.manifest.toml --provider fake --resume <RUN_ID>
uv run pare corpus generate configs/corpus/demo-fake.manifest.toml --cache-only   # zero synthesis calls
```

The plan expands targets × voices × carrier phrases × prosody variations. It lists contexts that
cannot be produced (for example word-initial `NG`) under `unsupported_contexts` and does not
fabricate them. Resuming reuses verified cached items and never goes over the budget. With real
providers, use `--provider piper` or `--provider espeak-ng` once
[`docs/provider-setup.md`](docs/provider-setup.md) is done and the voices' rights are approved.
Until then, manifests with pending voices are refused with `E-MANIFEST-VOICE`.

### Example 8: import human speech, curate, split, freeze and audit

```powershell
# one-time, network-enabled maintainer step (CC BY 4.0, writes ATTRIBUTION.md):
uv run pare --allow-network corpus fetch-speech-commands --out fixtures/human/speech-commands-subset

uv run pare corpus import fixtures/human/speech-commands-subset --rights configs/rights/speech-commands.toml --kind human
uv run pare corpus dedupe --threshold-db 1.0        # group duplicates; they never count twice
uv run pare corpus validate                         # accepted / quarantined / evidence eligibility
uv run pare corpus coverage --manifest configs/corpus/demo-fake.manifest.toml --source all
uv run pare corpus split  --policy configs/splits/phase1.toml --id phase1-smoke
uv run pare corpus freeze --split phase1-smoke      # hashes the manifest; a frozen split is immutable
uv run pare corpus audit  --frozen phase1-smoke     # recording / family / speaker / duplicate / text leakage
uv run pare corpus export --out out/bundle --split phase1-smoke   # portable, hash-verified bundle
uv run pare corpus import --bundle out/bundle                       # ... and back in elsewhere
```

Splits are assigned by a salted hash of a *group key*. Recordings, augmentation families,
duplicate families and base voices are kept together, and sentence texts are held out. Clips
without an approved rights record are imported but stay **excluded from formal evidence**. A split
found to be leaky can be retired with `corpus audit --frozen ID --mark-compromised --reason "…"`.
Its old results are kept and a new split is required.

### Example 9: run the Phase 1 gate

```powershell
uv run pare gate run --phase 1 --out-dir artifacts/gate-phase1                # uses existing evidence
uv run pare gate run --phase 1 --with-tests --out-dir artifacts/gate-phase1   # also runs the suite + coverage
echo $LASTEXITCODE     # 0 PASS, 10 FAIL, 11 BLOCKED
```

```
gate phase1 phase 1: PASS (awaiting owner: SC-076)
  SC-101   PASS
  SC-102   PASS
  ...
  GOV-001  PASS
  SC-076   PENDING_OWNER awaiting explicit project-owner approval (FR-060)
```

This writes `gate-report.json` (schema:
[`src/pare/evaluation/schemas/gate-report.schema.json`](src/pare/evaluation/schemas/gate-report.schema.json)),
a readable `gate-report.md` with a "Known weaknesses" section, and `evidence/*.json`. Overall
status is the worst criterion (FAIL > BLOCKED > PASS). A criterion whose denominator is below its
declared minimum FAILs. Owner-approval criteria can only ever be `PENDING_OWNER` in tool output.
The approval itself is a separate signed `APPROVAL.md` next to the archived report.

To try the harness itself on synthetic evidence:

```powershell
uv run pare gate run --phase 1 --gate-config tests/gate/fixtures/gate.toml --evidence tests/gate/fixtures/fail    # exit 10
uv run pare gate run --phase 1 --gate-config tests/gate/fixtures/gate.toml --evidence tests/gate/fixtures/blocked # exit 11
```

### Example 10: benchmark

```powershell
uv run pare bench phase1 --out-dir artifacts/bench                                   # the baseline workload
uv run pare bench phase1 --inputs my.wav other.wav --repeat 5 --out-dir artifacts/bench   # ad hoc
```

This reports p50/p95 latency, real-time factor, peak RSS, and WAV/float/PXR sizes, after one
untimed warm-up per input. The default workload (5 signal fixtures × 20 repeats) is the one the
accepted baseline in `benchmarks/reference-machine.toml` was measured on. Only that workload is
compared with the baseline; a regression above 10% exits 1 unless an approval is recorded. Custom
`--inputs`/`--repeat` runs are reported as "not comparable". The gate's SC-074 check runs this
same command in a fresh process.

## Library usage

The CLI is a thin layer over the library, so everything above can also be called from Python.

**Convert and reconstruct:**

```python
from pathlib import Path

import numpy as np

from pare.config.loader import config_from_dict, load_config
from pare.pipeline import convert, reconstruct

cfg = load_config("pare.toml")  # or config_from_dict({}, Path("."))
record = convert("fixtures/signals/tone-1000hz-1s.wav", "out", cfg)
print(record.status, record.n_frames, record.original_duration_s)  # succeeded 99 1.000000

recon = reconstruct(record.pxr_path, record.sidecar_path)  # opens only these two files
print(recon.gray.shape, recon.db.dtype)  # (80, 99) float32
print(recon.frame_start_s[:3], recon.original_duration_s)  # [0. 0.01 0.02] 1.000000
loudest_band = int(np.argmax(recon.db.mean(axis=1)))
```

**Batch conversion with progress and cancellation:**

```python
from pare.pipeline import CancelToken, convert_batch

cancel = CancelToken()
report = convert_batch(
    sorted(Path("fixtures/signals").glob("*.wav")),
    "out/batch",
    cfg,
    jobs=4,
    cancel=cancel,
    on_item=lambda item: print(item.status),
)
```

**Strict decoding of an untrusted PXR:**

```python
from pare.errors import PxrRefused
from pare.pxr import PxrLimits, read_acoustic_pxr

try:
    matrix = read_acoustic_pxr("upload.pxr", "upload.pxr.meta.json", PxrLimits(max_dimension=1024))
except PxrRefused as exc:
    print(exc.code, exc.rule)  # e.g. E-PXR-SYNTAX R-12
```

**Plan and generate a corpus:**

```python
from pare.corpus import Budget, CorpusStore, FakeProvider, generate, load_manifest, plan

generation_plan = plan(load_manifest("configs/corpus/demo-fake.manifest.toml"))
store = CorpusStore("data")
run = generate(generation_plan, FakeProvider(), store, budget=Budget(max_requests=30))
print(run.status)  # budget_exhausted
run = generate(
    generation_plan,
    FakeProvider(),
    store,
    budget=Budget(max_requests=1000),
    resume_run_id=run.run_id,
)
print(run.status)  # completed
```

Every error is a `pare.errors.PareError` subclass with a stable `code`, plus `field`, `found` and
`required` where they apply. Errors never contain absolute paths, raw audio or transcripts.

## Exit codes

| Code | Meaning |
|-----:|---------|
| 0 | success / gate PASS |
| 1 | verification failed (a written artifact did not decode back exactly) |
| 2 | input refused (malformed or unsupported WAV/PXR, frozen split, failed audit) |
| 4 | invalid arguments or configuration (`E-ARGS`, `E-CONFIG-*`, `E-MANIFEST-*`, missing input file) |
| 5 | internal error |
| 6 | budget exhausted or cancelled (resumable) |
| 7 | network disabled (`--allow-network` and `network.enabled = true` required) |
| 10 | gate FAIL |
| 11 | gate BLOCKED |

## Repository layout

```
src/pare/
  audio/        WAV parsing, validation, normalisation (mono, 16 kHz, PCM16)
  features/     STFT, Mel filterbank, log-Mel, timing map
  quantize/     dB <-> grayscale mapping and error statistics
  pxr/          native PXR1 codec, reference-cssimg adapter, acoustic profile, sidecar
  pipeline/     convert, convert_batch, reconstruct
  corpus/       manifests, planner, providers, runner, registry, dedupe, rights, splits, audits, export
  evaluation/   gate harness, evidence collectors, report schema, Markdown renderer
  bench/        Phase 1 benchmark
  cli/          `pare` command
configs/        feature, gate, split, voice, rights and corpus manifests
fixtures/       signals, malformed WAV/PXR, golden PXR vectors
tests/          unit, property, golden, codec, adversarial, contract, integration, e2e, gate, performance, regression
docs/           DSP reference, PXR integration, provider setup, data governance, traceability, decisions
```

## Development

```powershell
uv run ruff check . ; uv run ruff format --check . ; uv run mypy src
uv run pytest                                            # offline; sockets disabled
uv run pytest -m "not reference and not slow"            # fast loop
uv run pytest --cov=pare --cov-branch --cov-report=json:coverage.json
uv run python tools/check_coverage.py coverage.json      # core >= 90% line / 85% branch, project >= 85% line
uv run pip-audit ; uv run bandit -q -r src
```

Development is test-first: every behaviour change starts with a failing test. Expected values come
from independent fixtures or documented mathematics, never from the code under test. CI runs lint,
types, security scans and the offline suite on every pull request; `.github/workflows/nightly.yml`
runs the reference-codec and slow suites. Current figures: 600+ tests, core packages ≥ 97% line
and ≥ 89% branch coverage.

## Phase 1 status

Decisions taken on 2026-12-05 under [ADR 0002](docs/decisions/0002-owner-delegation.md):

| Decision | Outcome | Record |
|----------|---------|--------|
| Increment 001 scope, deferrals | Approved as planned | [ADR 0001](docs/decisions/0001-increment-001-scope.md) |
| Codec | Option A: native Python codec, with pinned cssimg as the authority | ADR 0001 |
| Constitution | Ratified as 1.1.0 (adds the delegation clause) | [constitution](.specify/memory/constitution.md) |
| Piper voices | Approved for **research use only**: the model is fine-tuned from a research-licensed dataset | [`configs/rights/piper-voices.toml`](configs/rights/piper-voices.toml) |
| Performance baseline | p95 16.44 ms, peak RSS 123.4 MB (median of 6 runs) | [`benchmarks/reference-machine.toml`](benchmarks/reference-machine.toml) |
| Phase 1 sign-off (SC-076) | Signed only on a PASS gate from a clean checkout | `evidence/phase1/<revision>/APPROVAL.md` |

Known limitations:

- The synthetic smoke corpus covers 4 voices from 2 engines, and the human fixture has 20 clips
  from 5 speakers. They are enough for the Phase 1 gate, but far below the Phase 2+ corpus targets.
- Latency is measured on a laptop-class CPU whose boost state varies; the 10% rule is applied to a
  20-repeat, warmed-up p95 for that reason.
- The CMUdict revision pin has not been checked against upstream.

## Licensing and attribution

PARE is licensed under the GNU GPL v3 (see [`LICENSE`](LICENSE)).

- **PXR1** is the existing format from the cssimg project. PARE reuses it unchanged; the reference
  CLI is pinned via `tools/fetch_cssimg.py` because a submodule is not possible (SHA-1 vs SHA-256
  repositories).
- **Speech Commands v0.02** (Warden, 2018) is CC BY 4.0. The fetched subset carries its own
  `ATTRIBUTION.md`.
- **Synthetic voices** may be used only once their rights record says `approved`
  (`configs/rights/`). Voice cloning and impersonation are prohibited.

See [`docs/data-governance.md`](docs/data-governance.md) for retention, deletion and consent.
