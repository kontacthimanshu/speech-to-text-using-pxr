# Contract: `pare` Research CLI (increment 001)

**Feature**: `001-pare-acoustic-recognition` | **Status**: Normative for increment 001

Each verb is a thin adapter over a public library function ([python-api.md](./python-api.md)). Later
phases add verbs (`dict`, `recognize`, `transcribe`, `reconstruct`) without changing these.

## 1. Global options

| Option | Default | Meaning |
|--------|---------|---------|
| `--config <file.toml>` | `pare.toml` in CWD if present, else built-in defaults | Project config (feature config id, limits, providers, paths). Relative paths resolve against the config file's directory |
| `--json` | off | One JSON object on stdout, nothing else |
| `--offline / --allow-network` | `--offline` | Network-capable providers and downloads refused unless `--allow-network` **and** config `network.enabled = true` |
| `--pxr-backend native\|reference` | config `pxr.backend` (set per owner decision record 0001; `native` under option A) | Codec backend (research R-002) |
| `--log-level` | `warning` | Logs never contain sample data or transcripts of human speech |

## 2. Verbs

### `pare audio validate <wav>...`
Validates headers and limits without decoding samples beyond what validation needs. Reports format,
duration, quality flags, or a refusal.

### `pare convert <wav> [--out-dir DIR] [--feature-config ID] [--retention retain|delete_after_features] [--force]`
WAV → (store original WAV + canonical PCM16) → log-Mel → grayscale → PXR + sidecar + `.logmel.npy`
float features. Every document is decoded and compared before publication; a mismatch writes
nothing (exit 1). Existing outputs are refused without `--force`. Retention defaults to the
recording's policy (`retain` unless configured); `delete_after_features` deletes the stored WAV and
PCM only after a verified conversion and logs a RetentionEvent (research R-019).

### `pare convert-batch <manifest.jsonl|dir> [--out-dir DIR] [--jobs N]`
Deterministic order by input path; `--jobs` ≤ 8; per-item results in a JSONL report; partial failure
does not abort the batch; exit 0 only when every item succeeded.

### `pare pxr decode <file.pxr> [--sidecar FILE] [--out-npz FILE.npz]`
Decodes and validates (PXR1 + acoustic profile + sidecar binding); optionally writes one `.npz`
holding arrays `gray` (uint8, n_mels × n_frames), `db` (float32) and `frame_start_s` (float64).
Opens no audio or float-feature files; `--json` output lists `files_opened`.

### `pare pxr inspect <file.pxr>`
Dimensions, timing, quantization stats, value histogram, conformance status.

### `pare viz <wav|pxr> --out <file.png> [--kind waveform|logmel|pxr|all]`
Requires extra `viz`. Grayscale display of exactly the decoded values; any colour map is labelled
"display only" in the figure and never written back to data (FR-010).

### `pare corpus plan <manifest.toml> [--out plan.json]`
Deterministic expansion of a generation manifest into items; no synthesis.

### `pare corpus generate <manifest.toml> [--provider P] [--resume RUN_ID] [--cache-only] [--max-requests N]`
Runs or resumes generation with budget, retry/backoff, concurrency bounds. `--cache-only` performs no
synthesis and fails items not in cache. SIGINT → graceful cancel; state persisted.

### `pare corpus import <source> --rights <rights.toml> [--kind human|synthetic]`
### `pare corpus import --bundle <dir>`
Registers external audio (e.g. Speech Commands subset) with rights records and validates audio; or
imports an export bundle, verifying every file hash (`E-BUNDLE-HASH`). Hashes in the
deleted-content registry are refused (`E-RETENTION-DELETED`).

### `pare corpus export --out <dir> [--split ID]`
Writes a self-contained, hash-listed bundle (records, WAVs, rights, voices, manifests, splits);
excludes samples without approved rights or with deleted originals and lists them.

### `pare corpus dedupe [--threshold-db X]`
Builds exact and near-duplicate families (research R-011).

### `pare corpus validate`
Checks FR-017 metadata completeness, rights and audio quality; reports quarantines.

### `pare corpus coverage [--manifest FILE] [--source synthetic|human|all]`
Phone × context × source coverage, gaps, unsupported contexts and human vocabulary coverage
(research R-020).

### `pare corpus split --policy <split-policy.toml> [--id ID]`
Assigns roles by group hash; writes a draft split.

### `pare corpus freeze --split <ID>`
Writes the immutable hashed frozen manifest; refuses to modify an already frozen split.

### `pare corpus audit --frozen <ID>`
Runs the leakage audit; exit 2 on any unapproved overlap. `--mark-compromised` (owner only, with
`--reason`) moves a frozen split to the terminal `compromised` state.

### `pare env fingerprint [--out FILE]`
Writes an EnvironmentFingerprint.

### `pare bench phase1 --manifest FILE [--repeat N]`
Conversion latency p50/p95, RTF, peak RSS, sizes and compression; JSON + Markdown.

### `pare gate run --phase 1 [--gate-config FILE] [--out-dir DIR]`
Executes the Phase 1 gate definition in the current (declared clean) environment and writes
`gate-report.json` and `gate-report.md` ([gate-report.md](./gate-report.md)).

## 3. Exit codes

| Code | Meaning |
|------|---------|
| 0 | Success (gate: PASS) |
| 1 | Round-trip verification difference — nothing written |
| 2 | Unsupported or malformed input (any refusal code) |
| 4 | Invalid arguments — nothing attempted |
| 5 | Internal error |
| 6 | Budget exhausted / cancelled (corpus generation; state persisted, resumable) |
| 7 | Network required but disabled |
| 10 | Gate FAIL |
| 11 | Gate BLOCKED |

Codes 1/2/4/5 mirror cssimg's meanings.

## 4. Streams and errors

Human output → stdout, diagnostics → stderr. Refusal codes include those in
[acoustic-pxr-profile.md §4](./acoustic-pxr-profile.md) plus `E-AUDIO-*` (WAV validation),
`E-QUANT-NONFINITE` (`QuantizeRefused`), `E-PNG-UNSUPPORTED` (`PxrRefused`), `E-RETENTION-DELETED`
(`RetentionRefused`), `E-BUNDLE-HASH` (`BundleRefused`). A refusal is reported as
`{"code": "E-…", "message": "…", "field": "…", "found": "…", "required": "…"}` (in `--json`
mode inside `{"status": "refused", "refusal": {...}}`). Outputs are written to a temp file in the
destination directory and atomically renamed only after verification.

## 5. Determinism

Same inputs, config, backend and pinned environment ⇒ byte-identical `.pxr`, sidecar and `.npy`
(SC-105). Run-specific values (`conversion_id`, timings, peak memory, wall-clock) are therefore kept
out of all three and live only in the ConversionRecord / batch report.
