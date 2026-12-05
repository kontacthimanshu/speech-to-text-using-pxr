# Data Model: PARE Increment 001

**Feature**: `001-pare-acoustic-recognition` | **Date**: 2026-12-05 | **Plan**: [plan.md](./plan.md)

Logical entities from the spec's Key Entities, refined with fields, validation rules, relationships
and state transitions. Entities marked **(001)** are implemented in this increment; entities marked
**(interface only)** get a frozen schema stub now so later phases do not break 001 artifacts; the
rest are listed for traceability and are designed in their own increments.

Conventions: IDs are lowercase ULIDs prefixed by kind (`rec_`, `smp_`, …) unless content-addressed;
hashes are `sha256:<hex>`; times are seconds as decimal strings in JSON to avoid float drift; every
persisted record carries `schema_version`.

---

## 1. AudioRecording (001)

The original input, before normalisation.

| Field | Type | Rules |
|-------|------|-------|
| `recording_id` | str | `rec_` + ULID; stable |
| `source_uri` | str | Relative to the configured data root; never absolute (FR-047) |
| `wav_sha256` | hash | Of original bytes |
| `byte_length` | int | ≤ `limits.max_wav_bytes` (64 MiB) |
| `format_tag` | enum | `pcm_int`, `ieee_float` (extensible unwrapped) |
| `bits_per_sample` | int | PCM 8/16/24/32; float 32/64 |
| `sample_rate_hz` | int | 8 000–192 000 |
| `channels` | int | 1–8 |
| `frame_count` | int | ≥ 1 (zero-length data refused) |
| `duration_s` | decimal | `frame_count / sample_rate_hz`; ≤ `limits.max_duration_s` (40.0) |
| `quality_flags` | set | `silent`, `clipped`, `low_amplitude`, `dc_offset` (informational, never block conversion) |
| `consent_licence_ref` | str | Required for human audio; ref to `RightsRecord` |
| `retention` | enum | `retain`, `delete_after_features`, `deleted` |
| `stored_wav_path` | str | `recordings/<wav_sha256>.wav` (relative); null once deleted |

**Retention transitions** (research R-019): `retain` (terminal unless the owner changes policy) ·
`delete_after_features → deleted` only after a verified conversion; every deletion appends a
**RetentionEvent** `{artifact_kind: wav|pcm16, sha256, policy, at_utc, reason}` to
`retention-log.jsonl`, and the hash is added to the deleted-content registry; any regeneration or
re-import of a deleted hash is refused with `E-RETENTION-DELETED`.

**Validation (before any sample allocation)**: RIFF/WAVE magic; chunk sizes within file; one `fmt `
before `data`; supported format tag; `block_align == channels × bytes_per_sample`; data length a
multiple of `block_align`; byte, duration, channel, rate and estimated-memory limits. Float samples
are scanned for NaN/Inf after reading → refusal `E-AUDIO-NONFINITE`.

## 2. NormalizedAudio (001)

| Field | Type | Rules |
|-------|------|-------|
| `recording_id` | ref | → AudioRecording |
| `pcm16_sha256` | hash | Of canonical mono 16 kHz 16-bit LE PCM |
| `stored_pcm_path` | str | `pcm/<pcm16_sha256>.pcm16` (relative); null once deleted; re-normalising the stored WAV MUST reproduce these bytes |
| `sample_rate_hz` | int | = 16 000 |
| `sample_count` | int | After resampling |
| `rules` | object | `downmix: "mean"`, `resampler: "resample_poly/kaiser5.0"`, `up`, `down`, `gain: "none"`, `dc: "none"`, `trim: "none"` |
| `original_duration_s` | decimal | Copied; authoritative duration |
| `saturated_samples` | int | Count clipped when converting to 16-bit |

## 3. AcousticFeatureConfig (001)

Versioned and immutable once used for evidence. Reference instance `pare-logmel-ref-v1`.

| Field | Reference value | Rules |
|-------|-----------------|-------|
| `config_id` | `pare-logmel-ref-v1` | Unique; changing any field requires a new id |
| `sample_rate_hz` | 16 000 | |
| `window` | `hann_periodic` | enum |
| `win_length` | 400 | ≤ `n_fft` |
| `hop_length` | 160 | > 0 |
| `n_fft` | 512 | power of two |
| `framing` | `no_center_zero_pad_end` | enum |
| `power_scaling` | `sum_window_squared` | `|X|²/(Σw)²` |
| `mel_scale` | `htk` | enum |
| `n_mels` | 80 | Every filter MUST have nonzero total weight (validated) |
| `f_min_hz` / `f_max_hz` | 0 / 8 000 | `f_max ≤ sr/2` |
| `mel_norm` | `none` (unit peak) | |
| `log_floor_power` | 1e-10 | |
| `orientation` | `rows=mel_desc,cols=time` | Row 0 = highest band |
| `quantization` | → GrayscaleMapping `pare-gray-fixed-v1` | |
| `config_sha256` | hash | Of canonical JSON |

## 4. GrayscaleMapping (001)

| Field | Reference value |
|-------|-----------------|
| `mapping_id` | `pare-gray-fixed-v1` |
| `db_min` / `db_max` | −100.0 / 0.0 |
| `levels` | 256 |
| `rounding` | `half_even` |
| `channels` | `rgb_equal` (R = G = B) |
| `alpha` | `none` |

Forward: `v = round_half_even(255·(clip(dB,−100,0)+100)/100)`. Inverse: `dB̂ = 100·v/255 − 100`.

## 5. AcousticMatrix (001)

A matrix with an explicit representation kind.

| Field | Type | Rules |
|-------|------|-------|
| `kind` | enum | `float_logmel_db` (baseline/inspection only), `decoded_pxr_u8` (primary recognition input) |
| `shape` | (n_mels, n_frames) | Matches config; `n_frames ≥ 1` |
| `dtype` | `float32` / `uint8` | float32 for `float_logmel_db` (stored as `.npy`); uint8 for decoded PXR |
| `timing` | TimingMap | Required |
| `feature_config_id` | ref | |
| `source_hash` | hash | PCM hash for float; PXR document hash for decoded |

`DecodedPxrMatrix` is a distinct type that only the PXR decoder can construct; recognition
interfaces (Phase 2+) accept only this type (FR-008, SC-071).

### TimingMap

| Field | Value |
|-------|-------|
| `sample_rate_hz` | 16 000 |
| `hop_length` / `win_length` | 160 / 400 |
| `n_frames` | T |
| `time_origin_s` | 0 |
| `frame_start_s(t)` | `160t/16000` |
| `frame_center_s(t)` | `(160t+200)/16000` |
| `original_duration_s` | From AudioRecording (not derivable from T) |
| `padded_samples_at_end` | int |

## 6. PXRArtifact (001)

| Field | Type | Rules |
|-------|------|-------|
| `pxr_path` | str | Relative; `.pxr` extension (no new extension introduced) |
| `pxr_sha256` | hash | Of document bytes |
| `grammar` | `PXR1` | |
| `pixel_format` | `RGB` | |
| `profile` | `readable` | |
| `width` / `height` | int | = n_frames / n_mels; each ≤ 4 096 |
| `codec_backend` | enum | `native`, `reference` |
| `codec_version` | str | `pare-pxr1-native/<pkg version>` or `cssimg@<commit>` |
| `reference_conformance` | enum | `verified` (byte-identical to reference on this document or golden set), `unverified`, `blocked` |
| `sidecar_path` / `sidecar_sha256` | str / hash | → AcousticPxrSidecar |
| `quantization_stats` | QuantizationStats | |

### AcousticPxrSidecar (001)

Normative schema in [contracts/acoustic-pxr-profile.md](./contracts/acoustic-pxr-profile.md).
Binds to the PXR by `pxr_sha256`; a mismatch is refusal `E-SIDECAR-MISMATCH`.

### QuantizationStats (001)

`in_range_count`, `below_floor_count`, `above_ceiling_count`, `max_abs_error_normalized` (in-range
only; MUST be ≤ 0.5/255 + 1e-12), `mean_abs_error_db`, `float_bytes`, `pxr_bytes`,
`pxr_literal_only_bytes`, `compression_ratio_vs_float32`, `compression_ratio_vs_literal`.

## 7. ConversionRecord (001)

One conversion run of one recording (provenance chain).

| Field | Notes |
|-------|-------|
| `conversion_id` | `cnv_` ULID |
| `recording_id`, `pcm16_sha256`, `feature_config_id`, `config_sha256`, `pxr_sha256`, `float_npy_sha256` | Lineage |
| `pare_version`, `git_revision`, `env_fingerprint_id` | Reproducibility |
| `status` | `succeeded` / `refused` / `failed` |
| `refusal` | `{code, message, field, found, required}` when refused |
| `timings_ms` | decode, normalise, stft, mel, quantize, encode, verify |
| `peak_rss_bytes` | |

**State transitions**: `pending → validating → (refused | normalising) → extracting → quantizing →
encoding → verifying → (succeeded | failed)`. `verifying` decodes the written PXR and compares every
pixel and the sidecar; any difference → `failed` and nothing is published (temp file removed).

## 8. VoiceProfile (001)

| Field | Rules |
|-------|-------|
| `voice_id` | Stable, e.g. `piper:en_US-libritts_r-medium#spk123` |
| `provider` | `piper`, `espeak-ng`, `human`, `fake` |
| `base_model_id` | Groups speakers of one model; prevents double-counting providers |
| `identity_group` | Curator-assigned identity; two settings of one base voice share it (FR-012) |
| `language`, `accent` | BCP-47 (`en-US`, `en-GB`, `en-IN`) |
| `capabilities` | `phoneme_input`, `ssml`, `rate`, `pitch`, `seed`, `alignment_output` (booleans, discovered + recorded) |
| `licence` | SPDX id or licence URL + attribution text; required |
| `rights_status` | `approved`, `pending`, `rejected`; only `approved` voices generate |

## 9. GenerationManifest (001)

Versioned input to the corpus factory. Schema: [contracts/corpus-manifest.md](./contracts/corpus-manifest.md).

| Field | Rules |
|-------|-------|
| `manifest_id`, `manifest_version`, `manifest_sha256` | |
| `targets[]` | `{target_id, kind: word|phone_context|sentence, text, normalized_text, expected_phones[], pronunciation_variants[], context_type: CV|VC|CVC|cluster|minimal_pair|carrier|sentence|bare}` |
| `voices[]` | voice_id list |
| `realizations_per_target_voice` | int ≥ 1 |
| `variation_plan` | rate/pitch/noise-scale grids, alternate carriers |
| `augmentations[]` | `{kind: gain|noise|..., params, seed}` |
| `budget` | `max_requests`, `max_cost_units`, `max_wall_s` |
| `concurrency` | ≤ 8 |
| `max_requests_per_s` | > 0; token-bucket rate limit per provider |
| `targets[].expect_unsupported` | bool; documents a deliberately impossible/unsupported context, which is reported, never generated as evidence |

## 10. GenerationRun (001)

| Field | Notes |
|-------|-------|
| `run_id`, `manifest_sha256`, `planned_items` (deterministic order), `cache_root` | |
| `items[]` | `{item_key, request_sha256, state, attempts, last_error, sample_id?}` |
| `budget_used` | |

**Item state machine**: `planned → requested → (synthesized | failed_transient | failed_permanent |
budget_exhausted | cancelled)`; `synthesized → validating → (accepted | quarantined)`;
`failed_transient → requested` (retry with exponential backoff + jitter from a seeded RNG, max 3);
on resume, `accepted` items whose cached file hash verifies are skipped, `requested`/`synthesized`
without a verified file are re-planned, partial files are deleted. `item_key` =
SHA-256 of (target, voice, realization index, settings) → idempotent.

## 11. CorpusSample (001)

All FR-017 fields:

`sample_id`, `recording_id`, `intended_text`, `normalized_text`, `expected_phones` (opt),
`pronunciation_variants`, `voice_id`, `identity_group`, `provider`, `provider_model`,
`provider_version`, `synthesis_settings` (verbatim request + actual engine args), `seed` (opt),
`source_type` (`synthetic`, `human`, `augmented`), `language`, `accent`, `augmentation_lineage`
(`parent_sample_id`, ops with params and seeds, `family_id`), `audio_params`, `checksums`
(`wav`, `pcm16`), `rights_ref`, `split` (`reference`, `validation`, `test`, `unassigned`),
`duplicate_family_id`, `quality_disposition` (`accepted`, `quarantined:<reason>`, `invalid`),
`timings[]` (each `{unit, start_s, end_s, provenance: provider_estimate|automatic_alignment|human_verified}`).

**Rules**: `human_verified` provenance requires `Annotation.audit_status = passed`. Counts of
"independent realisations" exclude all but one member per `duplicate_family_id` (FR-012).

## 12. RightsRecord (001)

`rights_id`, `kind` (`voice_licence`, `dataset_licence`, `consent`), `licence_id`, `attribution`,
`source_url`, `consent_scope`, `retention_policy`, `expires`. Samples without an approved rights
record are excluded from formal evidence (SC-072).

## 13. PhonemeInventory / Pronunciation (001 for inventory + lexicon snapshot)

Inventory `en-US-arpabet39-v1`: `phones[] {symbol, ipa, espeak, class: vowel|diphthong|plosive|fricative|affricate|nasal|approximant, voicing}`,
`differences_from_ipa[]`. Dialect map `en-IN-v0` (draft). Lexicon snapshot: CMUdict revision hash +
override file hash.

## 14. Annotation (interface only)

`annotation_id`, `sample_id`, `spans[] {label, start_s, end_s}`, `provenance_class`, `reviewer`,
`audit_status` (`unaudited`, `passed`, `failed`), `uncertainty`.

## 15. CorpusSplit / FrozenManifest (001)

| Field | Rules |
|-------|-------|
| `split_id`, `policy` | Grouping key, proportions, salt, intentional overlaps |
| `roles` | `{reference[], validation[], test[]}` of `{sample_id, content_sha256}` |
| `frozen_sha256` | Of canonical JSON; immutable after freeze |
| `leakage_audit` | `{recording, family, speaker, duplicate, text_template}` → `pass|fail` with counts |
| `status` | `draft → frozen → (compromised)`; `compromised` is terminal; results retained; a new split id is required |

### CoverageReport (001)

`phonetic` (phone × context type × source type → independent accepted count), `gaps[]` (phone classes
with zero coverage), `unsupported_contexts[] {target_id, reason}`, `human_vocabulary[] {item,
speakers, clips, accents}`, `label_basis = "intended_phones"`.

### ExportBundle (001)

`bundle.json {schema_version, created_from_store, files[] {path, sha256, kind}, excluded[]
{sample_id, reason: rights|retention_deleted}}` plus the listed files.

## 16. BenchmarkDefinition / Run (001, Phase 1 content)

`benchmark_id`, `regime`, `frozen_manifest_sha256`, `settings`, `baselines`, `metrics[]`, revision,
`env_fingerprint`, `seeds`, `results`.

## 17. EnvironmentFingerprint (001)

`env_id` (hash), OS, CPU model, logical cores, threads used, RAM, Python version, package lock hash,
NumPy/SciPy versions and BLAS config, .NET SDK + cssimg commit (when reference backend present),
Piper/eSpeak NG versions (when present).

## 18. PhaseGate / EvidenceReport (001)

Schema: [contracts/gate-report.md](./contracts/gate-report.md). Fields: phase, gate definition id +
hash, criteria results (`id`, `requirement_refs`, `threshold`, `observed`, `numerator`,
`denominator`, `status`, `evidence[]`, `reason`; includes `GOV-001` for the owner decision record),
overall status, environment, revisions, manifests,
baselines, failures, `awaiting_owner` (criteria in `PENDING_OWNER`, excluded from the overall
PASS/FAIL/BLOCKED status), owner approval record (`approved_by`, `date`, `decision`) — always empty when
produced by tooling (agents cannot self-certify, FR-060).

## 19. Later-phase entities (designed in their increments)

AcousticDictionary/Index, RejectionPolicy, Prediction/Candidate (Phase 2–3); SequenceHypothesis/
Lattice (Phase 4–5); LinguisticResources, Transcription/CorrectionTrace (Phase 6). 001 reserves the
`DecodedPxrMatrix` input type and the provenance/gate schemas they will reference.

---

## Relationships

```text
AudioRecording 1─1 NormalizedAudio 1─* ConversionRecord *─1 AcousticFeatureConfig ─1 GrayscaleMapping
ConversionRecord 1─1 PXRArtifact 1─1 AcousticPxrSidecar
ConversionRecord 1─0..1 AcousticMatrix(float, baseline only)
PXRArtifact ─decode→ AcousticMatrix(decoded_pxr_u8) = DecodedPxrMatrix
GenerationManifest 1─* GenerationRun 1─* item ─0..1→ CorpusSample ─1→ AudioRecording
CorpusSample *─1 VoiceProfile ; CorpusSample *─1 RightsRecord ; CorpusSample *─0..1 Annotation
CorpusSplit/FrozenManifest *─* CorpusSample
BenchmarkRun *─1 FrozenManifest ; EvidenceReport *─* BenchmarkRun, ConversionRecord, test results
```
