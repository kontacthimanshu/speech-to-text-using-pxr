# Recognition: how PARE turns a PXR into a word (increment 002)

This page explains the Phase 2 recogniser: what it reads, how it compares, when it refuses to
answer, and how to read its result. The design decisions behind each step are in
`specs/002-enrolled-word-recognition/research.md` (R2-006 to R2-013). Everything here is a
transparent, classical method: no trained model and no pretrained speech component is involved
(FR-033).

## 1. What recognition reads

Recognition reads **only decoded PXR**:

- the input's `.pxr` file and its sidecar;
- the dictionary, which holds templates decoded from the PXR of reference-role samples.

A WAV input is first converted by the Phase 1 pipeline (`pare convert`). The PXR it produces is
then decoded and recognised, exactly like a `.pxr` input. Use `--keep-pxr DIR` to keep that PXR.
An `.m4a` input (AAC or ALAC, optional `m4a` extra) is first decoded by `pare.audio.compressed`
into a float WAV at its own sample rate and channel count, and from then on is a WAV input. The
result records the `.m4a` file's hash and the decoder (`input.decoder`).

The gate checks this claim on every formal result (SC-208): `recognition-trace.jsonl` lists the
files each recognition opened, and anything other than the input's PXR and sidecar fails the
criterion.

## 2. Frontend `pare-frontend-v1`

1. **Dequantise.** Map grayscale back to dB with the sidecar's declared mapping (80 Mel bands,
   10 ms frames).
2. **Endpoint.** Compute the mean dB of each frame. A frame is active if it is within 35 dB of
   the loudest frame. Gaps of up to 5 frames are closed. Runs shorter than 5 frames are dropped.
   The span runs from the first active run to the last one.
   - No frame above −70 dB, or no active run, gives `no_speech`.
   - A span shorter than 15 frames (0.15 s) gives `too_short`.
3. **Normalise.** Subtract the per-band mean over the span (cepstral-mean style), so that a
   constant gain or channel colouring cancels out.

The same frontend prepares the dictionary templates when the dictionary is loaded.

## 3. Matching

### Primary matcher: `pare-dtw-slope2-v1`

This is constrained dynamic time warping, with parameters in
`configs/matching/pare-dtw-slope2-v1.toml`:

- **Local distance.** Euclidean distance between the 80-dimensional frames.
- **Steps.** Symmetric slope-constrained steps (1,1), (1,2) and (2,1). A diagonal step costs
  2·d. A slope step also adds the cost of the cell it skips. Every complete path therefore has
  total weight n + m, so `distance_norm = distance_raw / (n + m)` is comparable across
  lengths.
- **Band.** A Sakoe–Chiba band of radius `max(ceil(0.25 · max(n, m)), |n − m|)`.
- **Feasibility.** The pair is infeasible when one utterance is more than twice as long as the
  other.
- **Word score.** The minimum normalised distance over the word's templates. The best template
  is reported as `best_template_id`.

**Distances are not probabilities**, and they are never called or scaled to look like them.
Every result says `"score_semantics": "distance: lower is closer; not a probability"`.

### Comparison matcher: `pare-segmean-v1`

This matcher cuts the trimmed utterance into 6 equal-time segments and compares the
concatenated segment means (480 values) by Euclidean distance. It exists to show what time
alignment adds. Select it with `--matcher pare-segmean-v1`.

## 4. Deciding: recognised, rejected or uncertain

The rejection rule `pare-reject-v1` is fitted on **validation trials only**. It is frozen the
first time it is used on test trials and is never refitted on test. Rules are applied in this
order:

| Order | Condition | Outcome | `reason` |
|---|---|---|---|
| 1 | the frontend found no speech | `rejected` | `no_speech` |
| 2 | the span is too short or too long | `rejected` | `duration_out_of_range` |
| 3 | best distance `d1 > τ_distance` | `rejected` | `out_of_vocabulary_or_low_similarity` |
| 4 | relative margin `(d2 − d1) / d1 ≤ 0` (exact tie) or `< τ_margin` | `uncertain` | `low_margin` |
| 5 | otherwise | `recognised` | null |

The thresholds are fitted as follows:

- **τ_distance** is the 97th percentile of `d1` over correctly ranked in-vocabulary validation
  trials of enrolled voices.
- **τ_margin** is then the largest margin threshold that keeps in-vocabulary validation trials
  not recognised (by either threshold) at or below 3%; it is 0 when τ_distance alone already uses
  the allowance.

The 3% fitting target is deliberately stricter than SC-203's 5% limit. `pare reject fit` writes
the rule and its full trade-off curve (`<rule>.tradeoff.csv`, also as a figure in the gate
report).

Without a rule, PARE never claims a word. Every speech result is then `uncertain` with the
quality flag `no_rejection_rule`, but the ranked candidates are still shown.

## 5. Reading a result

```text
recognised: "house"   (distance 18.402, margin 12.6% over "mouse")
rank  word        distance  best template
1     house       18.402    house/piper:en_US-amy-medium/<sample id>
2     mouse       20.713    mouse/piper:en_US-kristin-medium/<sample id>
3     how         22.950    how/espeak-ng:en-us/<sample id>
```

(Illustrative figures. Template ids are `<word>/<voice>/<sample id>`.) The margin is relative:
`(d2 − d1) / d1`, the gap to the best *other* word.

With `--json`, the result follows `contracts/recognition-result.md`
(`pare-recognition-result/1`). It includes:

- `outcome`, `word`, `reason` and `margin`;
- `candidates`: rank, word, raw and normalised distance, best template;
- `alignment`: the DTW path of the best candidate, in frames and seconds;
- `versions`: PARE, dictionary id and format, matcher, frontend, rejection rule and feature
  configuration;
- `quality_flags`.

To render the alignment as a picture, add `--alignment-png FILE`. This needs the `viz` extra.

How to interpret a result:

- A small relative margin means two words were nearly equally close. Treat `uncertain` as "ask again".
- A large `d1` with a confident margin is still rejected when `d1 > τ_distance`: the input is
  far from every enrolled word.

## 6. Evaluation and the four representations

`pare eval run` scores every trial of a frozen split's role, using the same trial definition as
`reject fit`. Results are written separately for each:

- **source**: enrolled synthetic voices, held-out synthetic voices (FR-224), the human cohort,
  Speech Commands, and real noise;
- **condition**: clean, and white or real background noise at 10 dB SNR, seeded.

The same procedure runs on four representations of the same trials (R2-012):

| Label | What it isolates |
|---|---|
| `primary:pxr` | the system under test |
| `ablation:quantized-float` | serialisation: it must equal `primary:pxr` exactly |
| `baseline:float-logmel` | quantisation (float vs 8-bit) |
| `baseline:waveform` | what the time-frequency representation buys |

Each representation has its own rule, fitted on the same validation trials.
`pare eval compare` puts the runs side by side with Wilson and speaker-cluster bootstrap
intervals. It refuses runs whose trial sets differ (`E-EVAL-INCOMPARABLE`).

## 7. Limits (FR-216)

Every limit is checked before work is allocated:

| Limit | Code | Configuration key |
|---|---|---|
| input duration | `E-LIMIT-INPUT` | `[recognition.limits] max_input_s` |
| dictionary templates and bytes | `E-LIMIT-DICT` | `max_templates`, `max_dict_bytes` |
| total DTW cells per query | `E-LIMIT-DTW` | `max_dtw_cells` |

## 8. Known weaknesses

- Templates come from the same speakers as the test trials. This is the enrolled-speaker
  experiment by design. Unseen-voice results (FR-224) show how much that matters. They are
  reported, never pooled.
- DTW against every template costs time linear in the dictionary size. SC-206 reports the
  measured latency and is not a gate criterion.
- Human evidence for SC-201 needs the consented cohort (`docs/recording-guide.md`). Until then
  the human part of the gate is BLOCKED, and synthetic results are never presented as evidence of
  human-speech performance.
