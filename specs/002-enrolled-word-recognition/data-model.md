# Data Model: Enrolled-Speaker Isolated Word Recognition (increment 002)

Pydantic v2 models, `extra = "forbid"`, frozen where noted. Entities from increment 001 are reused
unchanged: `SampleRecord`, `VoiceProfile`, `RightsRecord`, `Split`, `FrozenManifest`,
`DecodedPxrMatrix`, `Sidecar`, `GateReport`. Hashes are `sha256:<hex>`.

## 1. Vocabulary (`pare.vocabulary`), frozen

| Field | Type | Rule |
|---|---|---|
| `vocabulary_id` | str | e.g. `phase2-v1` |
| `version` | str | semver |
| `lexicon` | str | lexicon id; every word must resolve |
| `words` | list[`VocabWord`] | exactly the declared count (50 for phase2-v1); unique `word_id` |
| `oov_words` | list[str] | disjoint from `words` and from their homophones |
| `content_sha256` | str | hash of canonical JSON without this field |

`VocabWord`:

| Field | Type | Rule |
|---|---|---|
| `word_id` | str | lowercase ASCII `[a-z]+` |
| `spelling` | str | |
| `pronunciations` | list[list[str]] | ≥1, ARPAbet-39 phones |
| `confusable_with` | list[str] | each must be a `word_id` in the vocabulary |
| `human_sources` | list[str] | rights-record ids that cover this word (may be empty) |

Validation:

- No two words may share a pronunciation (no homophones). Refusal: `E-VOCAB-HOMOPHONE`.
- Confusable references must resolve.
- An OOV word must not share a pronunciation with any vocabulary word.

## 2. Corpus additions (`pare.corpus`)

- `Variation` gains `noise_scale: list[float] = [0.667]` and `text_forms: list[str] = ["{w}"]`.
- A new `GridCell` (manifest) holds `role: Literal["reference","validation","test"]`, `rate`,
  `pitch_semitones`, `noise_scale` and `text_form`. `Variation.grid: list[GridCell] | None`
  overrides the cartesian product when present.
- `SampleRecord.synthesis.grid_role` records the cell's role. It is part of the sample's settings
  hash, so different roles give different samples.
- `SampleRecord.selection_status: Literal["kept","spare_unused","duplicate"]` is set after dedupe.
  Per (voice, word, role), the first N unique syntheses in declared grid order are `kept` (N = 10
  reference, 2 validation, 3 test for enrolled voices; 3 for held-out voices). Remaining unique
  spares are `spare_unused`, and members of a duplicate family other than its first are
  `duplicate`. Only `kept` samples enter a split.
- `CellDeficiency` (written to the corpus report): `voice_id`, `word_id`, `role`, `required`,
  `kept`. It is listed whenever `kept < required`. The count is never padded.
- `VoiceProfile` gains `fixed_role: Literal["validation","test"] | None`. A voice with a fixed role
  (FR-224 held-out voices) only produces samples of that role and is never a reference voice.
- `SplitPolicy` gains `kind = "grid_roles"`. The split equals `grid_role` for synthetic samples.
  For human cohort samples the take index maps to a role via the record-script plan, and for
  imported non-speech segments the role comes from `noise_segments`. The policy declares
  `same_speaker_allowed = true`, which only the Phase 2 policy may set. The leakage audit still
  enforces source-recording, augmentation-family and duplicate-family isolation.
- `NonSpeechSegment`: `source_file_sha256`, `start_s`, `end_s`, `category`
  (`real_noise|silence|synthetic_noise`) and `role`. It is materialised as a WAV sample with
  `kind = "non_speech"`.

## 3. Dictionary (`pare.dictionary`)

`DictionaryHeader`, frozen:

| Field | Type | Rule |
|---|---|---|
| `format` | `"pare-pxrdict"` | |
| `format_version` | `1` | loader refuses other versions (`E-DICT-VERSION`) |
| `dictionary_id` | str | |
| `vocabulary_id`, `vocabulary_sha256` | str | |
| `split_id`, `split_frozen_sha256` | str | the split must be frozen (`E-DICT-SPLIT`) |
| `feature_config_id` | str | e.g. `pare-logmel-ref-v1`; must equal the input's |
| `mapping_id` | str | e.g. `pare-gray-fixed-v1` |
| `template_rule` | str | `all-reference-v1` (every reference sample of the word is a template) |
| `builder_version` | str | `pare` package version |
| `n_templates`, `n_words` | int | |
| `content_sha256` | str | see contracts/dictionary-format.md |

`TemplateEntry`:

| Field | Type |
|---|---|
| `template_id` | str (`<word>/<voice>/<sample_id>`) |
| `word_id` | str |
| `voice_id`, `identity_group`, `source_type` | str |
| `sample_id` | str |
| `pxr_sha256` | str |
| `n_mels` | int (80) |
| `n_frames` | int |
| `offset` | int (byte offset in `templates.u8`) |

Invariants:

- Templates are sorted by `(word_id, voice_id, sample_id)`.
- Every template's split is `reference`.
- Every vocabulary word has ≥1 template, unless the build is marked `partial`. A partial build is
  refused for formal evaluation.
- Cross-word near-duplicates are refused with `E-DICT-CROSSDUP`. The threshold is relative to the
  dictionary itself, not an absolute constant. Let q be the 1st percentile of normalised DTW
  distances over all same-word template pairs. A pair of templates of *different* words is a
  near-duplicate if its normalised distance is below `dup_ratio` × q, with `dup_ratio = 0.5`
  (declared in the build config). Candidate pairs are pre-filtered by segment-mean distance, and
  only pairs below the prefilter bound are checked by DTW. The computation is deterministic, and q
  and `dup_ratio` are recorded in the build report.

## 4. Matching (`pare.matching`)

`FrontendConfig`, frozen:

| Field | Default |
|---|---|
| `id` | `pare-frontend-v1` |
| `endpoint_rel_db` | 35.0 |
| `endpoint_gap_frames` | 5 |
| `min_speech_frames` | 5 (`no_speech` below this) |
| `min_span_frames` | 15 (`duration_out_of_range` below this) |
| `silence_floor_db` | −70.0 |
| `mean_normalise` | true |

`PreparedUtterance`: `features: float32[T, 80]` (trimmed, normalised), `span: (start, end)` frames,
`frame_hop_s: float | None`, `flags: list[str]`, `status: ok|no_speech|too_short`.

`MatcherSpec`:

| Field | Value |
|---|---|
| `matcher_id` | `pare-dtw-slope2-v1` or `pare-segmean-v1` |
| `params` | DTW: `band_ratio = 0.25`, `max_length_ratio = 2.0`, `steps = "slope2-symmetric"`, `local = "euclidean"`, `normalisation = "n+m"`, `word_score = "min"`, `k = 1`; segmean: `segments = 6` |

`Matcher` protocol: `score(query: PreparedUtterance, dictionary: LoadedDictionary) → list[TemplateScore]`
and `align(query, template_id) → AlignmentPath`.

`TemplateScore`: `template_id`, `word_id`, `distance_raw` (accumulated cost), `distance_norm`
(cost/(n+m), or Euclidean distance for segmean), `feasible: bool`.

`AlignmentPath`: `pairs: list[(i, j)]` with monotone, slope-legal steps;
`query_frames: (start, end)`; `template_frames: (start, end)`; `seconds: list[(t_query, t_template)]
| None`.

## 5. Rejection rule (`pare.recognition.rejection`), frozen

| Field | Type | Rule |
|---|---|---|
| `rule_id` | `pare-reject-v1` | |
| `matcher_id`, `dictionary_sha256`, `frontend_id` | str | must match at apply time (`E-REJECT-MISMATCH`) |
| `representation` | str | `primary:pxr` etc. |
| `tau_distance` | float | |
| `tau_margin` | float | |
| `fit_target` | object | `{"distance_quantile": 0.97, "max_invocab_nonrecognised": 0.03}` |
| `fit_split_id`, `fit_trials_sha256` | str | the fitting trials must all be `validation` role (`E-REJECT-SPLIT`) |
| `fitted_at` | date | |
| `content_sha256` | str | |

State: `fitted` → `frozen`. Freezing happens on the first formal test evaluation; afterwards the
`.json` is read-only and is recorded in the frozen manifest. Refitting needs a new `rule_id`
suffix and a new frozen test split (spec US2 scenario 5).

## 6. Recognition result (`pare.recognition.result`)

| Field | Type |
|---|---|
| `schema` | `"pare-recognition-result/1"` |
| `input` | `{kind: wav\|m4a\|pxr, sha256, pxr_sha256, sidecar: bool, duration_s \| null, converted_with: feature_config_id \| null, decoder: str \| null}` |
| `outcome` | `recognised \| uncertain \| rejected` |
| `word` | str \| null (set only when `recognised`) |
| `reason` | `null \| no_speech \| duration_out_of_range \| out_of_vocabulary_or_low_similarity \| low_margin` |
| `candidates` | list of `{rank, word, distance_raw, distance_norm, best_template_id}`, at least min(3, n_words), sorted by `(distance_norm, word)` |
| `margin` | float \| null, relative margin (d₂−d₁)/d₁ |
| `alignment` | `AlignmentPath` for rank 1 \| null |
| `versions` | `{pare, dictionary_id, dictionary_format_version, dictionary_sha256, matcher_id, frontend_id, rejection_rule_id \| null, feature_config_id}` |
| `quality_flags` | list[str] (Phase 1 flags + frontend flags such as `timing_unknown`) |
| `score_semantics` | constant `"distance: lower is closer; not a probability"` |

With no rejection rule loaded (ad hoc use), the outcome is never `recognised`. It is
`uncertain` with reason `null` and the note `no_rejection_rule`, so that no forced match is ever
produced.

## 7. Evaluation (`pare.evaluation.recognition_eval`)

`Trial` (built by `pare.evaluation.trials.build_trials(frozen_split, role)`, shared by
`reject fit` and `eval run`): `sample_id`, `truth` (word_id, or `__oov__` / `__nonspeech__`),
`category` (`invocab|oov|nonspeech`), `source`
(`synthetic|synthetic_unseen|human_cohort|human_supplementary|real_noise`), `speaker`,
`condition` (`clean|white10db|bg10db`) and `role`. Rejection fitting uses only `validation`-role
trials whose source is not `synthetic_unseen`.

`TrialResult`: `Trial` + `RecognitionResult` (compact: outcome, top-3, distances).

`EvalRun`, written to `data/eval/<run_id>/`:

- `run.json`: run id, split frozen hash, dictionary hash, matcher, rule hash, representation,
  env hash;
- `trials.jsonl` (each line includes the per-trial recognition latency in ms);
- `metrics.json` (including the frozen rule's operating point measured on this role: unknown
  rejection and in-vocabulary false rejection at τ_distance and τ_margin);
- `confusion.csv`;
- `per_speaker.csv`;
- `tradeoff.csv`;
- `alignments/*.png|json`.

`Metric`: `name`, `numerator`, `denominator`, `value`, `ci95` (speaker-cluster bootstrap, 2,000
resamples, seed 0) and `ci95_wilson`.

## 8. Gate additions

These are criterion collectors with the Phase 1 harness semantics. The criteria are listed in
contracts/gate-phase2.md. New evidence entries go into `gate-report.json` →
`criteria[*].evidence`, keeping the existing schema.

## Relationships

```text
Vocabulary 1─* VocabWord ── pronunciations → Lexicon
GenerationManifest(grid) → SampleRecord(grid_role) → Split(grid_roles) ─frozen→ FrozenManifest
FrozenManifest(reference) → Dictionary 1─* TemplateEntry → PXR(sha256)
FrozenManifest(validation) + Dictionary + Matcher → RejectionRule
Input(WAV→convert→PXR) + Dictionary + Matcher + RejectionRule → RecognitionResult
FrozenManifest(test) × Representation → EvalRun → Gate collectors → GateReport
```
