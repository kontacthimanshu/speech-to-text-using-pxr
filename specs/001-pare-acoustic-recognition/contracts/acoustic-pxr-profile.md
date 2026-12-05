# Contract: Acoustic PXR Profile and Sidecar

**Feature**: `001-pare-acoustic-recognition` | **Status**: Normative for increment 001 |
**Profile id**: `pare-acoustic-pxr1-v1`

This contract defines how PARE stores an acoustic matrix in an **unmodified PXR1 document** and the
metadata PARE keeps beside it. It does **not** extend or alter PXR1. The PXR1 grammar, semantics,
canonical output, prohibited constructs and refusal taxonomy are governed solely by the pinned
`external/cssimg/specs/003-pxr-compact-representation/contracts/pxr-format.md`.

---

## 1. Document constraints (a subset of PXR1)

A PARE acoustic PXR document is a valid PXR1 document that additionally satisfies:

| # | Constraint |
|---|------------|
| A-01 | Pixel format line is `RGB`. |
| A-02 | Every decoded pixel has `R = G = B`. A document with any `R ≠ G` or `G ≠ B` pixel is refused as `E-PXR-NOT-GRAY` (it is valid PXR1 but not an acoustic matrix). |
| A-03 | Height = `n_mels` from the sidecar's feature config (80 in `pare-logmel-ref-v1`). |
| A-04 | Width = `n_frames` from the sidecar; `1 ≤ width ≤ 4096`. |
| A-05 | Written by a canonical writer in the `Readable` profile (one Mel band per line). Decoders MUST accept any valid PXR1 profile. |
| A-06 | File extension `.pxr`; UTF-8, LF, no BOM (inherited from PXR1 §1). |

Cell `(x, y)` (PXR1 row-major cursor) holds `v = pixel.R` for frame `t = x` and Mel band
`m = n_mels − 1 − y` (row 0 = highest band).

## 2. Sidecar `<stem>.pxr.meta.json`

UTF-8 JSON, keys sorted, two-space indent, LF, trailing newline (canonical form, so its hash is
deterministic). Unknown keys are refused for `schema_version` 1.

```json
{
  "schema_version": 1,
  "profile": "pare-acoustic-pxr1-v1",
  "pxr": {
    "sha256": "sha256:…",
    "grammar": "PXR1",
    "pixel_format": "RGB",
    "width": 98,
    "height": 80,
    "codec_backend": "native",
    "codec_version": "pare-pxr1-native/0.1.0",
    "reference_conformance": "verified"
  },
  "axes": {
    "rows": "mel_band_descending",
    "columns": "time_frame_ascending",
    "row0_mel_index": 79
  },
  "feature_config": { "config_id": "pare-logmel-ref-v1", "sha256": "sha256:…", "...": "full object" },
  "mapping": {
    "mapping_id": "pare-gray-fixed-v1",
    "db_min": -100.0, "db_max": 0.0, "levels": 256,
    "rounding": "half_even", "channels": "rgb_equal", "alpha": "none"
  },
  "timing": {
    "sample_rate_hz": 16000, "hop_length": 160, "win_length": 400,
    "n_frames": 98, "time_origin_s": "0",
    "frame_start_formula": "hop_length*t/sample_rate_hz",
    "frame_center_formula": "(hop_length*t+win_length/2)/sample_rate_hz",
    "original_duration_s": "0.987500",
    "padded_samples_at_end": 120
  },
  "quantization": {
    "in_range_count": 7800, "below_floor_count": 40, "above_ceiling_count": 0,
    "max_abs_error_normalized": 0.0019607,
    "mean_abs_error_db": 0.098
  },
  "lineage": {
    "recording_id": "rec_…",
    "wav_sha256": "sha256:…",
    "pcm16_sha256": "sha256:…",
    "float_features_sha256": "sha256:…",
    "pare_version": "0.1.0",
    "git_revision": "…",
    "env_fingerprint_id": "sha256:…"
  }
}
```

### Rules

| # | Rule |
|---|------|
| S-01 | `pxr.sha256` MUST equal the SHA-256 of the `.pxr` bytes; otherwise `E-SIDECAR-MISMATCH`. |
| S-02 | `pxr.width/height` MUST equal the decoded document's dimensions. |
| S-03 | `timing` MUST allow `frame_start_s(t)` and `original_duration_s` to be recovered **without** reading audio (SC-104, US1-7). |
| S-04 | No field may contain absolute paths, raw transcripts of human speech, or credentials. |
| S-05 | The sidecar is required for reconstruction to physical units (dB, seconds). A PXR without its sidecar may be decoded to a `uint8` matrix but is flagged `timing_unknown` and is not eligible as recognition input. |
| S-06 | `lineage` hashes refer to artifacts that may be deleted under retention policy; their absence never blocks reconstruction. |

## 3. Reconstruction

`reconstruct(pxr, sidecar) → (uint8[n_mels, n_frames], dB float32[n_mels, n_frames], frame_times)`
using only those two files: rows reversed per §1, `dB̂ = db_min + (db_max − db_min)·v/(levels−1)`.
No WAV, PCM or float-feature file is opened (enforced by audit-hook test, research R-016).

## 4. Refusal codes (PARE layer, in addition to PXR1 R-01…R-17)

| Code | Condition |
|------|-----------|
| `E-PXR-SYNTAX` | Any PXR1 refusal; carries the underlying `R-nn` id |
| `E-PXR-NOT-GRAY` | A-02 violated |
| `E-PXR-DIMENSION` | A-03/A-04 violated or > configured limit |
| `E-SIDECAR-MISSING` | Sidecar required but absent |
| `E-SIDECAR-SCHEMA` | Invalid JSON, unknown key, wrong type or unsupported `schema_version` |
| `E-SIDECAR-MISMATCH` | S-01/S-02 violated |
| `E-SIDECAR-CONFIG-MISMATCH` | `feature_config.config_id` matches the requested config but `feature_config.sha256` differs (or vice versa); never silently migrated |

## 5. Backend conformance

Both codec backends MUST produce byte-identical `.pxr` documents for the same matrix (canonical
output, PXR1 §5). The reference backend decodes through cssimg's own decoder (`cssimg pxr render`
→ PNG), never through the native parser. The native backend's `reference_conformance` is `verified`
only when the release's differential suite against the pinned reference passed (golden + ≥ 1 000
randomized matrices, both encode bytes and independent decode);
otherwise `unverified` (golden only) or `blocked` (no golden evidence). Gate SC-101 requires
`verified`.
