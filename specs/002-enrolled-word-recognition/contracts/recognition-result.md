# Contract: Recognition result (`pare-recognition-result/1`)

This is the JSON object returned by `pare recognise --json`, `pare.recognition.recognise()`
(`.model_dump(mode="json")`) and each line of `recognise-batch`. Field definitions are in
[data-model.md §6](../data-model.md).

```json
{
  "schema": "pare-recognition-result/1",
  "input": {"kind": "wav", "sha256": "sha256:…", "pxr_sha256": "sha256:…", "sidecar": true,
            "duration_s": 0.84, "converted_with": "pare-logmel-ref-v1"},
  "outcome": "recognised",
  "word": "house",
  "reason": null,
  "margin": 0.183,
  "candidates": [
    {"rank": 1, "word": "house", "distance_raw": 61.3, "distance_norm": 0.412,
     "best_template_id": "house/piper-norman/…"},
    {"rank": 2, "word": "mouse", "distance_raw": 70.8, "distance_norm": 0.488, "best_template_id": "…"},
    {"rank": 3, "word": "hat", "distance_raw": 77.0, "distance_norm": 0.523, "best_template_id": "…"}
  ],
  "alignment": {"pairs": [[0, 0], [1, 1], [2, 3]], "query_frames": [12, 96],
                "template_frames": [8, 81], "seconds": [[0.12, 0.08]]},
  "versions": {"pare": "0.2.0", "dictionary_id": "phase2-v1", "dictionary_format_version": 1,
               "dictionary_sha256": "sha256:…",
               "matcher_id": "pare-dtw-slope2-v1", "frontend_id": "pare-frontend-v1",
               "rejection_rule_id": "pare-reject-v1", "feature_config_id": "pare-logmel-ref-v1"},
  "quality_flags": [],
  "score_semantics": "distance: lower is closer; not a probability"
}
```

## Rules (tested by contract tests)

1. `word` is non-null **iff** `outcome == "recognised"`, and then equals `candidates[0].word`.
2. `reason` is null **iff** `outcome == "recognised"`. The exception is `uncertain` without a
   rule, where `quality_flags` contains `no_rejection_rule`.
3. `candidates` is sorted by `(distance_norm, word)`, has length `min(top, n_words)` (≥3 by
   default), and `rank` runs 1..k. Only words with at least one length-feasible template (R2-007)
   have a distance, so the list is shorter when fewer words are feasible (clarified during
   implementation, 2026-12-05). For `no_speech` and `duration_out_of_range` the candidates list
   is empty.
4. No key or string value contains `probab`, `likelihood`, `confidence` or `%`, except
   `score_semantics`, which contains "not a probability".
5. `alignment.pairs` is monotone non-decreasing in both coordinates, starts at (0, 0), ends at
   (n−1, m−1) of the trimmed spans, and each step is one of (1,1), (1,2), (2,1). Steps of the slope
   pattern are expanded into their unit cells, so consecutive pairs differ by (1,1), (0,1) or
   (1,0).
6. `alignment.seconds` is null when the input has no sidecar (`timing_unknown` in
   `quality_flags`).
7. The same input, dictionary, matcher and rule give an identical object (byte-identical
   canonical JSON).
8. `input.kind` is `wav`, `m4a` or `pxr`. For `m4a`, `input.sha256` is the hash of the `.m4a`
   file itself, and `input.decoder` names the codec and decoder (for example
   `"aac via pyav 19.0.2 (libavcodec 63.1.102)"`). `input.decoder` is null for WAV and PXR
   (optional field, added 2026-12-06; results without it remain valid).
