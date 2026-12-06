# Contract: Acoustic dictionary format (`pare-pxrdict` v1)

A dictionary is a directory `<dictionary_id>.pxrdict/` with exactly two files.

## `dictionary.json`

UTF-8 canonical JSON: sorted keys, separators `(",", ":")`, LF line ending, and no timestamps (the
build date lives in the build report, not here).

```json
{
  "header": { "format": "pare-pxrdict", "format_version": 1, "dictionary_id": "…",
              "vocabulary_id": "phase2-v1", "vocabulary_sha256": "sha256:…",
              "split_id": "phase2", "split_frozen_sha256": "sha256:…",
              "feature_config_id": "pare-logmel-ref-v1", "mapping_id": "pare-gray-fixed-v1",
              "template_rule": "all-reference-v1", "builder_version": "0.2.0",
              "n_templates": 6500, "n_words": 50, "partial": false,
              "content_sha256": "sha256:…" },
  "templates": [ { "template_id": "bad/espeak-en-us/s-…", "word_id": "bad", "voice_id": "…",
                   "identity_group": "…", "source_type": "synthetic", "sample_id": "s-…",
                   "pxr_sha256": "sha256:…", "n_mels": 80, "n_frames": 71, "offset": 0 } ]
}
```

## `templates.u8`

The templates are concatenated in `templates` order. Each one is the decoded PXR gray matrix as
uint8, C-order, with shape `(n_mels, n_frames)`, rows = Mel bands as in the acoustic profile. It
is **identical to the decoded PXR**: `sha256(PXR encode of block) == pxr_sha256` is checked in
tests. Block `k` starts at `offset_k`, and `offset_{k+1} = offset_k + n_mels·n_frames`.

## Hash

`content_sha256 = sha256( canonical_json(dictionary with header.content_sha256 = "") || templates.u8 )`

## Loading rules

1. Unknown `format` or `format_version` → `E-DICT-VERSION`.
2. Hash mismatch or a blob size ≠ Σ blocks → `E-DICT-HASH`.
3. For formal evaluation: the split must be frozen and not compromised, `partial` must be false,
   and `vocabulary_sha256` must equal the configured vocabulary → `E-DICT-SPLIT` or
   `E-DICT-MISSING-WORD`.
4. Size limits are checked from the header *before* reading the blob (`E-LIMIT-DICT`).
