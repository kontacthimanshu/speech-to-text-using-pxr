# Contract: Corpus Generation Manifest and Sample Record

**Feature**: `001-pare-acoustic-recognition` | **Status**: Normative for increment 001 |
**Schema version**: 1

## 1. Generation manifest (`*.manifest.toml`)

```toml
schema_version = 1
manifest_id = "smoke-words-v1"
manifest_version = "1.0.0"
language = "en-US"
phone_inventory = "en-US-arpabet39-v1"

[budget]
max_requests = 500          # hard ceiling across resumes
max_cost_units = 0          # local providers cost 0; cloud adapters price per request
max_wall_s = 1800

[execution]
concurrency = 2             # 1..8
timeout_s = 30
max_attempts = 3            # exponential backoff 1s,2s,4s with seeded jitter
max_requests_per_s = 5      # token-bucket rate limit per provider
seed = 20261205

[[voices]]
voice_id = "piper:en_US-libritts_r-medium#spk0012"
identity_group = "libritts_r-spk0012"

[[voices]]
voice_id = "espeak-ng:en-us+m3"
identity_group = "espeak-en-us-m3"

[[targets]]
target_id = "w-yes"
kind = "word"                       # word | phone_context | sentence
text = "yes"
expected_phones = ["Y", "EH", "S"]  # optional for words
context_type = "bare"               # CV|VC|CVC|cluster|minimal_pair|carrier|sentence|bare
carriers = ["say {w} again", "{w}"] # alternative contexts → distinct realisations

[[targets]]
target_id = "pc-cvc-b-ae-t"
kind = "phone_context"
text = "bat"
expected_phones = ["B", "AE", "T"]
context_type = "CVC"

[[targets]]
target_id = "pc-unsupported-initial-ng"
kind = "phone_context"
text = "[[Nap]]"                     # word-initial NG: phonotactically impossible in English
expected_phones = ["NG", "AE", "P"]
context_type = "CV"
expect_unsupported = true           # reported under unsupported_contexts; never counted as evidence

[variation]
realizations_per_target_voice = 3
rate = [0.9, 1.0, 1.1]              # mapped to provider-native controls; unsupported → recorded
pitch_semitones = [-2, 0, 2]

[[augmentations]]
kind = "noise"                      # gain | noise (001); reverb | mic_filter | resample | time (later)
noise_source = "white"              # or fixture id
snr_db = [20, 10]
seed = 7
```

### Validation rules

- Every `voice_id` must resolve to a `VoiceProfile` with `rights_status = "approved"`.
- `text` normalised by the frozen normaliser `pare-textnorm-v1` (NFC, lowercase, strip punctuation
  except apostrophes, collapse whitespace) into `normalized_text`.
- `expected_phones` symbols must belong to the declared inventory.
- Plan expansion order: targets (manifest order) × voices × carriers × variation grid × realization
  index, truncated to `realizations_per_target_voice` distinct settings; `item_key = sha256(canonical
  request JSON)`.
- Unsupported provider controls are recorded on the item (`unsupported: ["pitch"]`) and the item is
  still generated only if remaining variation keeps it distinct; otherwise it is skipped with reason
  `not_distinct`.

## 2. Sample record (`samples/<sample_id>.json`)

Carries every FR-017 field (see [data-model.md §11](../data-model.md)). Example:

```json
{
  "schema_version": 1,
  "sample_id": "smp_01J…",
  "recording_id": "rec_01J…",
  "intended_text": "yes",
  "normalized_text": "yes",
  "expected_phones": ["Y", "EH", "S"],
  "pronunciation_variants": [["Y", "EH", "S"]],
  "voice_id": "piper:en_US-libritts_r-medium#spk0012",
  "identity_group": "libritts_r-spk0012",
  "provider": "piper",
  "provider_model": "en_US-libritts_r-medium",
  "provider_version": "piper 1.x (recorded from --version)",
  "synthesis_settings": {"request": {"...": "..."}, "engine_args": ["--length-scale", "1.1"]},
  "seed": null,
  "source_type": "synthetic",
  "language": "en-US",
  "accent": "en-US",
  "augmentation_lineage": {"parent_sample_id": null, "family_id": "fam_…", "ops": []},
  "audio_params": {"sample_rate_hz": 22050, "channels": 1, "bits_per_sample": 16, "duration_s": "0.612"},
  "checksums": {"wav": "sha256:…", "pcm16": "sha256:…"},
  "rights_ref": "rights_piper_libritts_r",
  "split": "unassigned",
  "duplicate_family_id": null,
  "quality_disposition": "accepted",
  "timings": []
}
```

## 3. Quality validation (accept / quarantine)

A generated WAV is **quarantined** (kept, excluded from counts and evidence) when: refused by audio
validation; duration < 0.1 s or > limit; RMS below −60 dBFS (silent output); > 1% clipped samples;
provider reported an error; or an augmentation changed duration beyond its declared bound.
Intelligibility verification against the label is **not** performed by any ASR (prohibited as
ground truth); the spec's independent audit applies in later phases.

## 4. Rights file (`rights/*.toml`)

```toml
rights_id = "rights_speech_commands_v002"
kind = "dataset_licence"
licence_id = "CC-BY-4.0"
attribution = "Warden, P. (2018). Speech Commands: A Dataset for Limited-Vocabulary Speech Recognition."
source_url = "https://www.tensorflow.org/datasets/catalog/speech_commands"
retention_policy = "retain"
```
