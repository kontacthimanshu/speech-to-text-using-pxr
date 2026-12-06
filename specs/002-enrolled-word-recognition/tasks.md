---

description: "Task list for PARE increment 002: enrolled-speaker isolated word recognition (Phase 2)"
---

# Tasks: Enrolled-Speaker Isolated Word Recognition (PARE Phase 2)

**Input**: Design documents from `specs/002-enrolled-word-recognition/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: MANDATORY. Constitution Principle V is non-negotiable. Every test task is written and
observed **failing** before its implementation task starts (red → green → refactor).

Expected values never come from the code under test. They come from:

- the independent pure-Python reference DTW in `tests/_reference/dtw_ref.py`;
- hand-computed matrices;
- documented formulas;
- committed fixtures.

**Organization**: Tasks are grouped by user story (spec.md US1–US5). "Stage" means a group of tasks
in this file. "Phase 2" always means the research phase.

**Owner actions** (ADR 0002) are marked **[OWNER]**. They are the only tasks that wait on the
owner. Every other task proceeds without them, and dependent gate criteria report BLOCKED until
the owner tasks are done.

- **O-1**: approve the download of about 724 MB of Piper voice models (done 2026-12-05, ADR 0003).
- **O-2**: human cohort recordings.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an incomplete task)
- **[Story]**: US1–US5 from spec.md

---

## Stage 1: Setup

**Purpose**: Package skeletons, configuration slots and test scaffolding for increment 002.

- [X] T001 Create package skeletons with `__init__.py` and module docstrings: `src/pare/vocabulary/`, `src/pare/dictionary/`, `src/pare/matching/`, `src/pare/recognition/`. Create the matching test folders `tests/unit/matching/` and `tests/property/matching/`.
- [X] T002 [P] Add `vocabulary`, `dictionary`, `matching` and `recognition` to `CORE_PACKAGES` in `tools/check_coverage.py`, and add a test asserting the list in `tests/unit/test_check_coverage.py`.
- [X] T003 [P] Add `[recognition]` config (`vocabulary`, `dictionary`, `rejection_rule`, `matcher`, and limits `max_templates = 20000`, `max_dict_bytes = 536870912`, `max_input_s = 10.0`, `max_dtw_cells = 1500000000`) to the pydantic schema in `src/pare/config/` and to `pare.toml`. Add a schema test in `tests/unit/test_config_recognition.py`.
- [X] T004 [P] Register the verbs `vocab`, `dict`, `recognise`, `recognise-batch`, `reject` and `eval` in `VERBS` in `src/pare/cli/main.py`. They show "not available" until their modules exist.
- [X] T005 [P] Write the independent reference DTW (plain-Python loops, slope-2 symmetric steps, Sakoe-Chiba band, full path backtrack; no NumPy vectorisation) in `tests/_reference/dtw_ref.py`, with hand-computed 3×3 and 4×6 cases in `tests/unit/test_dtw_ref_selfcheck.py`.
- [X] T006 [P] Extend the import-graph and deny-list regression test, so that `matching`, `dictionary` and `recognition` never import `pare.corpus.providers`, `pare.cli` or any ASR/TTS package, in `tests/regression/test_forbidden_dependencies.py`.

---

## Stage 2: Foundational (blocking prerequisites)

**Purpose**: Vocabulary, the matching frontend, the dictionary format and a small recognition
fixture corpus. Every story depends on these.

**⚠️ CRITICAL**: No user-story work starts until this stage is complete.

### Tests first

- [X] T007 [P] Vocabulary tests in `tests/unit/test_vocabulary.py`: the load of `phase2-v1` has 50 words; homophone refusal (`E-VOCAB-HOMOPHONE`); unresolved confusable (`E-VOCAB-REF`); OOV overlapping a vocabulary pronunciation (`E-VOCAB-OOV`); stable `content_sha256`.
- [X] T008 [P] Frontend tests in `tests/unit/matching/test_frontend.py`:
  - dequantised dB equals the sidecar mapping;
  - endpoint trimming on synthetic matrices (known speech span);
  - `no_speech` below −70 dB or under 5 speech frames;
  - `too_short` under 15 frames;
  - gap closing of 5 frames;
  - the mean-normalised output has zero band mean over the span.
- [X] T009 [P] Dictionary format tests in `tests/unit/test_dictionary_format.py`:
  - canonical JSON;
  - offsets and blob size;
  - hash formula per contracts/dictionary-format.md;
  - `E-DICT-VERSION`, `E-DICT-HASH` after a byte flip, `E-LIMIT-DICT` checked from the header before the blob is read;
  - each block re-encodes to its `pxr_sha256`.
- [X] T010 [P] Dictionary builder tests in `tests/integration/test_dictionary_build.py`:
  - only reference-role samples are used;
  - sorted order;
  - an unfrozen split, and a frozen split marked compromised, are both refused (`E-DICT-SPLIT`);
  - a missing word is refused unless partial (`E-DICT-MISSING-WORD`);
  - a cross-word near-duplicate is refused (`E-DICT-CROSSDUP`);
  - reading touches only PXR and sidecar files (audit hook).
- [X] T011 [P] Trial builder tests in `tests/unit/test_trials.py`:
  - `build_trials(frozen_split, role)` returns `Trial` records with truth, category, source, speaker, condition and role, in deterministic order;
  - samples of fixed-role voices (FR-224) get source `synthetic_unseen`;
  - the fitting-eligible filter keeps only `validation`-role trials that are not `synthetic_unseen`;
  - a test-role request on an unfrozen split is refused.

### Implementation

- [X] T012 Write the vocabulary data `src/pare/vocabulary/data/phase2-v1.toml` (50 words, confusable groups and human sources per research R2-001) and `src/pare/vocabulary/data/lexicon-phase2.toml` (CMUdict-convention ARPAbet-39 pronunciations for the 50 words and 40 OOV words, with source notes).
- [X] T013 Implement `Vocabulary`, `VocabWord`, `load_vocabulary` and `validate_vocabulary` in `src/pare/vocabulary/model.py` and `src/pare/vocabulary/loader.py` (makes T007 pass).
- [X] T014 Implement `FrontendConfig`, `PreparedUtterance` and `prepare()` (dequantise via sidecar mapping, endpoint, normalise, flags) in `src/pare/matching/frontend.py` (makes T008 pass).
- [X] T015 Implement the `.pxrdict` writer and reader with integrity and limit checks (`DictionaryHeader`, `TemplateEntry`, `LoadedDictionary`) in `src/pare/dictionary/format.py` (makes T009 pass).
- [X] T016 Implement `build_dictionary()` with role filtering, sorting and partial handling in `src/pare/dictionary/builder.py`. The cross-word duplicate check comes later, in T054 (US3); this task makes T010 pass apart from the `E-DICT-CROSSDUP` case.
- [X] T017 Implement `Trial` and `build_trials()` (plus the fitting-eligible filter) in `src/pare/evaluation/trials.py` (makes T011 pass). Both `reject fit` (US2) and `eval run` (US4) use it.
- [X] T018 Build the committed recognition fixture corpus with a documented generator script, `tools/make_recognition_fixtures.py`:
  - 6 words (`bed bad house mouse yes no`) and 2 OOV words;
  - 4 fake-provider voices with distinct formant tracks: 3 enrolled and 1 test-only (`fixed_role = "test"`);
  - grid roles 3 reference, 1 validation and 2 test per cell;
  - 8 noise or silence clips;
  - output: PXR and sidecar files, sample records and a frozen split in `fixtures/recognition/`.

  Add a regression test that the fixture hashes are stable in `tests/regression/test_recognition_fixtures.py`.

**Checkpoint**: Vocabulary loads, utterances can be prepared and a fixture dictionary can be
built. The user stories can start.

---

## Stage 3: User Story 1, recognise a spoken word from an enrolled voice (Priority: P1) 🎯 MVP

**Goal**: `pare recognise <wav|pxr> --dict D` returns ranked candidates with raw and normalised
distances, alignment and versions, reading only PXR, sidecar and dictionary.

**Independent Test**: Build the fixture dictionary. Recognise each fixture test recording, and
check the correct word ranks first, every contract field is present, and the file trace shows only
`.pxr`, `.pxr.meta.json` and dictionary files.

### Tests for User Story 1

- [X] T019 [P] [US1] DTW correctness tests in `tests/unit/matching/test_dtw.py`:
  - the vectorised batch DTW equals `tests/_reference/dtw_ref.py` (cost and path) on 200 random cases of varied lengths;
  - hand-computed fixtures;
  - infeasible when the length ratio is above 2;
  - band radius formula;
  - chunking across templates gives identical results (`E-LIMIT-DTW` boundary).
- [X] T020 [P] [US1] DTW property tests in `tests/property/matching/test_dtw_properties.py` (Hypothesis):
  - d(a,a) = 0;
  - symmetry d(a,b) = d(b,a);
  - non-negativity;
  - the path is monotone, starts at (0,0), ends at (n−1,m−1) and uses only legal steps;
  - every path cell lies inside the band.
- [X] T021 [P] [US1] Segment-mean matcher tests in `tests/unit/matching/test_segmean.py`: 6 equal-time segments; Euclidean distance hand-computed on small matrices; matcher registry ids and params.
- [X] T022 [P] [US1] Recognition result contract tests in `tests/contract/test_recognition_result.py`. Check rules 1–7 of contracts/recognition-result.md on fixture outputs, including the banned words "probab", "likelihood", "confidence" and "%", and byte-identical canonical JSON on repeat.
- [X] T023 [P] [US1] Recognition service tests in `tests/integration/test_recognise.py`:
  - every fixture test recording of an enrolled voice ranks correctly at top-1;
  - a WAV input converts via Phase 1 and records `converted_with`;
  - a PXR without sidecar gives `timing_unknown` and `seconds` null;
  - a feature-config mismatch gives `E-DICT-CONFIG`;
  - ties are ordered by word id;
  - input over 10 s gives `E-LIMIT-INPUT`;
  - no rule means the outcome is never `recognised`.
- [X] T024 [P] [US1] Input-path audit test in `tests/integration/test_recognise_input_path.py`. A `sys.addaudithook` trace during `recognise()` of a PXR input opens only `.pxr`, sidecar and dictionary files. For a WAV input, only the conversion step opens the WAV, and the matching step opens no `.wav`, `.npy` or `.pcm16` file (SC-208).
- [X] T025 [P] [US1] CLI contract tests in `tests/contract/test_cli_recognise.py`:
  - `dict build`, `dict inspect` and `recognise` human output and `--json`;
  - exit 0 for all outcomes;
  - exit 2 on refusals;
  - `--alignment-png` writes a PNG when `viz` is installed.

### Implementation for User Story 1

- [X] T026 [P] [US1] Implement the `Matcher` protocol, `TemplateScore`, `AlignmentPath` and `get_matcher` registry in `src/pare/matching/base.py` and `src/pare/matching/registry.py`.
- [X] T027 [US1] Implement `pare-dtw-slope2-v1`:
  - row-vectorised batch DP across templates with the band mask;
  - feasibility check;
  - template chunking under `max_dtw_cells`;
  - single-pair `align()` with backtrack expanded into unit steps;
  - `dtw_distance()`;

  all in `src/pare/matching/dtw.py` (makes T019 and T020 pass).
- [X] T028 [P] [US1] Implement `pare-segmean-v1` in `src/pare/matching/segmean.py` (makes T021 pass).
- [X] T029 [P] [US1] Write the matcher config files `configs/matching/pare-dtw-slope2-v1.toml` and `configs/matching/pare-segmean-v1.toml`, and load them in the registry.
- [X] T030 [US1] Implement the `RecognitionResult` model and canonical JSON in `src/pare/recognition/result.py`.
- [X] T031 [US1] Implement `recognise()` and `recognise_batch()` in `src/pare/recognition/service.py`:
  - WAV → `pare.pipeline.convert` into a temporary directory → `pare.pxr.acoustic.read`;
  - `prepare`;
  - matcher score;
  - word aggregation (min over templates);
  - ranking;
  - top-1 alignment;
  - limits;
  - outcome without a rule = `uncertain` + `no_rejection_rule`.

  This makes T022–T024 pass.
- [X] T032 [US1] Implement the CLI verbs `dict build`, `dict inspect`, `recognise` and `recognise-batch` (with the human table, `--keep-pxr` and `--alignment-png` via `pare.viz`) in `src/pare/cli/commands/dict.py` and `src/pare/cli/commands/recognise.py` (makes T025 pass).
- [X] T033 [P] [US1] Add `render_alignment()` (cost matrix grayscale + path overlay, labelled "display only") in `src/pare/viz/alignment.py`, with a test in `tests/unit/test_viz_alignment.py`.

**Checkpoint**: US1 is fully functional on fixtures. This is the first audio-to-word command.

---

## Stage 4: User Story 2, reject what is not a known word (Priority: P1)

**Goal**: A frozen rejection rule fitted on validation only turns silence, noise, OOV words and
weak or ambiguous matches into `rejected` or `uncertain` with a reason.

**Independent Test**: Fit on the fixture validation role, then run the fixture test-role OOV,
noise, silence and in-vocabulary trials. All non-speech trials are rejected, the OOV words are
rejected, and in-vocabulary trials are recognised.

### Tests for User Story 2

- [X] T034 [P] [US2] Rejection rule unit tests in `tests/unit/test_rejection.py`:
  - order of rules: no_speech, then duration, then distance, then margin;
  - τ_distance is the 97th percentile, from hand-built score lists;
  - τ_margin is the largest margin keeping the non-recognised rate at most 3%;
  - fitting on any test-role trial is refused (`E-REJECT-SPLIT`);
  - matcher or dictionary mismatch at apply time is refused (`E-REJECT-MISMATCH`);
  - frozen rule files are read-only;
  - `fit_trials_sha256` is stable.
- [X] T035 [P] [US2] Rejection integration tests in `tests/integration/test_rejection_fixtures.py`:
  - every fixture silence and noise clip is rejected with `no_speech` or OOV and never crashes;
  - OOV fixture words are rejected;
  - a too-short clip gives `duration_out_of_range`;
  - a constructed near-tie gives `uncertain/low_margin` listing both words;
  - an exact tie at the top, with a rule loaded, gives `uncertain` with candidates ordered by word id.
- [X] T036 [P] [US2] CLI tests for `reject fit` and `reject show` in `tests/contract/test_cli_reject.py`, including the `tradeoff.csv` columns (threshold, unknown rejection, in-vocabulary false rejection).

### Implementation for User Story 2

- [X] T037 [US2] Implement `RejectionRule`, `fit_rejection()`, `apply_rule()`, the trade-off curve and freeze or read-only handling in `src/pare/recognition/rejection.py` (makes T034 pass).
- [X] T038 [US2] Wire the rule into `recognise()` (outcome, reason, margin), and load the default rule from config in `src/pare/recognition/service.py` (makes T035 pass).
- [X] T039 [US2] Implement the CLI verbs `reject fit` and `reject show` in `src/pare/cli/commands/reject.py`. `fit` takes the fitting-eligible trials from `build_trials()` (validation role, enrolled voices only) and scores them through the same `recognise` path (makes T036 pass).

**Checkpoint**: US1 + US2 give recognition with honest rejection on fixtures.

---

## Stage 5: User Story 3, build the Phase 2 corpus and a reproducible dictionary (Priority: P1)

**Goal**: The real Phase 2 corpus:

- 13 voices × 50 words × 15 grid cells;
- OOV, synthetic-noise and real-noise sets;
- Speech Commands supplementary clips;
- the cohort pathway.

It is frozen and exported as a digest-pinned bundle. The full dictionary builds reproducibly.

**Independent Test**: `corpus plan` counts meet FR-012 and FR-203–FR-205. Two dictionary builds
give the same hash. The split audit passes.

### Tests for User Story 3

- [X] T040 [P] [US3] Manifest grid tests in `tests/unit/test_manifest_grid.py`:
  - `GridCell` roles;
  - `noise_scale` and `text_forms`;
  - a grid overrides the cartesian product;
  - the role is part of the settings hash;
  - spare cells: after dedupe, the first N unique syntheses per role in grid order are kept (N = 10, 2, 3), unused spares are marked `spare_unused` and never enter a split, and a cell with fewer than N unique syntheses is reported as deficient, never padded;
  - the plan for `configs/corpus/phase2-words.manifest.toml` has ≥5,000 reference items, ≥10 reference identities, 2 engines, at most half the reference identities from any one base model (FR-203), and ≥2 validation-only and ≥2 test-only identities (FR-224).
- [X] T041 [P] [US3] Piper provider tests (fake executable) for `--speaker` and `--noise-scale` argument passing in `tests/unit/test_piper_provider.py`.
- [X] T042 [P] [US3] `grid_roles` split policy tests in `tests/unit/test_splits_grid_roles.py`:
  - the split equals the role;
  - `same_speaker_allowed` is accepted only for this policy kind;
  - source-recording, augmentation-family and duplicate-family leakage is still detected;
  - human cohort takes map to roles through the record-script plan.
- [X] T043 [P] [US3] Noise segmentation tests in `tests/unit/test_noise_segments.py`: non-overlapping 1 s segments; the first third of each file goes to validation and the remaining two thirds to test; rights are carried; deterministic ids.
- [X] T044 [P] [US3] Record-script tests in `tests/unit/test_record_script.py`:
  - 7 takes per word;
  - OOV and silence prompts;
  - seeded randomised order;
  - folder skeleton;
  - the `corpus import --kind human` layout validation reports missing and extra takes.
- [X] T045 [P] [US3] Cross-word near-duplicate check tests in `tests/unit/test_dictionary_crossdup.py`:
  - the threshold is `dup_ratio` (0.5) × the 1st percentile of same-word normalised DTW distances (data-model §3), hand-checked on a small constructed dictionary;
  - a mislabelled copy is refused (`E-DICT-CROSSDUP`), and genuine confusable pairs (`bed`/`bad` fixtures) are not;
  - q and `dup_ratio` are recorded in the build report.
- [X] T046 [P] [US3] Dictionary reproducibility test in `tests/integration/test_dictionary_reproducible.py`: two builds of the fixture split into different directories give identical bytes and hashes (SC-207).

### Implementation for User Story 3

- [X] T047 [P] [US3] Held-out voice tests in `tests/unit/test_heldout_voices.py`:
  - a voice with `fixed_role` produces only samples of that role;
  - it is refused as a reference voice, and the dictionary build excludes it;
  - the Phase 2 voice set has ≥2 validation-only and ≥2 test-only identities, disjoint from the reference voices and from each other (FR-224).
- [X] T048 [US3] Extend `Variation` with `noise_scale`, `text_forms` and `grid: list[GridCell]`, add `grid_role` to synthesis settings, and update the planner in `src/pare/corpus/manifest.py` and `src/pare/corpus/planner.py`. Implement spare-cell selection after dedupe (first N unique per role; set `SampleRecord.selection_status` to `kept`, `spare_unused` or `duplicate`; write `CellDeficiency` entries, per data-model §2) in `src/pare/corpus/dedupe.py` (makes T040 pass apart from the real manifest).
- [X] T049 [P] [US3] Extend the Piper provider with multi-speaker `--speaker` and per-item `--noise-scale` in `src/pare/corpus/providers/piper.py`, and pass eSpeak NG variant and pitch in `src/pare/corpus/providers/espeak_ng.py` (makes T041 pass).
- [X] T050 [US3] Implement the `grid_roles` split policy with `same_speaker_allowed` in `src/pare/corpus/splits.py`, and keep leakage checks in `src/pare/corpus/leakage.py` (makes T042 pass).
- [X] T051 [US3] Implement `VoiceProfile.fixed_role` in `src/pare/corpus/voices.py`, its planner support in `src/pare/corpus/planner.py`, and the exclusion of fixed-role voices from reference templates in `src/pare/dictionary/builder.py` (makes T047 pass).
- [X] T052 [P] [US3] Implement `src/pare/corpus/noise_segments.py` and the `corpus segment-noise` verb in `src/pare/cli/commands/corpus.py` (makes T043 pass).
- [X] T053 [P] [US3] Implement `src/pare/corpus/record_script.py`, the `corpus record-script` verb and cohort layout validation in `src/pare/corpus/importer.py` (makes T044 pass).
- [X] T054 [US3] Add the cross-word near-duplicate check in `src/pare/dictionary/builder.py`: the relative threshold from same-word distances, segment-mean prefilter, DTW confirm, recorded in the build report (makes T045 and T046 pass).
- [X] T055 [US3] **[OWNER] O-1** (approved 2026-12-05; models downloaded and pinned in `configs/voices/phase2-voices.lock.json`, see ADR 0003): ask the owner to approve downloading the 11 Piper voice models listed in research R2-003 (about 724 MB, into git-ignored `models/piper/`). Record the answer in `docs/decisions/0003-phase2-voice-download.md`. If declined, record the consequence: FR-203 cannot be met, and SC-201-synthetic stays BLOCKED.
- [X] T056 [US3] The voices are already downloaded (O-1). Add a check that the files in `models/piper/` match `configs/voices/phase2-voices.lock.json` to `src/pare/corpus/fetch.py`, with a test in `tests/unit/test_voice_lock.py`. Write voice profiles in `configs/voices/piper.toml` (12 reference identities plus the 4 held-out identities `piper-aru-s1`, `piper-vctk-s2` (validation only) and `piper-aru-s2`, `piper-vctk-s3` (test only), per research R2-003) and `configs/voices/espeak-ng.toml` (1 identity, `espeak-en-us`), and rights records with licence chains and `lineage_base` in `configs/rights/piper-voices-phase2.toml`.
- [X] T057 [US3] Write the manifests:
  - `configs/corpus/phase2-words.manifest.toml`: 50 words × 13 reference voices with the R2-005 grid and spare cells, plus 50 words × 4 held-out voices × 3 in their fixed role;
  - `configs/corpus/phase2-oov.manifest.toml`: 40 OOV words × 13 reference voices (role by word half), plus the held-out voices in their fixed role;
  - `configs/corpus/phase2-noise.manifest.toml`: 120 seeded white, pink and brown noise and silence clips;
  - `configs/splits/phase2.toml`: `grid_roles`.

  This makes the rest of T040 pass.
- [X] T058 [US3] Import supplementary human data. Fetch the needed Speech Commands clips (chosen from the archive listing: speaker–word pairs with ≥5 takes, assigning take 1 to reference, take 2 to validation and the remaining ≥3 to test, so FR-206 holds; words with no qualifying speaker are listed in the selection file) and the 6 background-noise files via `src/pare/corpus/fetch.py`. Register them under `configs/rights/speech-commands.toml` as `human_supplementary`, then run `corpus segment-noise`. Record the selection in `configs/corpus/phase2-speech-commands.selection.json`.
- [X] T059 [US3] Generate the corpus: `pare corpus generate` for the three manifests (resumable; about 2.5 h). Then run dedupe with spare-cell selection, quality checks, split, freeze and audit. Record the counts, any deficient cells and the held-out voice counts in `specs/002-enrolled-word-recognition/corpus-report.md`.
- [X] T060 [US3] Export the bundle `corpus-bundles/phase2-v1/` (git-ignored; add the rule to `.gitignore`). Write its digest and the frozen split hash to `benchmarks/phase2-corpus.toml`, and add a test that the gate's bundle check reads it in `tests/unit/test_phase2_corpus_pin.py`.
- [X] T061 [US3] Build the full dictionary `data/dictionaries/phase2-v1.pxrdict` twice and record `content_sha256`, the template counts and the build time in `specs/002-enrolled-word-recognition/corpus-report.md`.
- [X] T062 [US3] **[OWNER] O-2**: write `docs/recording-guide.md` (protocol R2-004, consent template `configs/rights/cohort-consent.template.toml`, privacy and retention per `docs/data-governance.md`). Give the owner the record-script commands for ≥3 speakers. Until the recordings arrive, the cohort import path is exercised only by fixture tests.

**Checkpoint**: The corpus is frozen and bundled, and the full dictionary is reproducible.

---

## Stage 6: User Story 4, compare PXR with conventional representations (Priority: P2)

**Goal**: The same trials, matcher, frontend and rejection-fitting procedure on `primary:pxr`,
`ablation:quantized-float`, `baseline:float-logmel` and `baseline:waveform`, reported side by
side.

**Independent Test**: On the fixture split, the four runs share the identical trial-set hash and
are labelled by representation. PXR equals quantised float exactly.

### Tests for User Story 4

- [X] T063 [P] [US4] Representation source tests in `tests/unit/test_representations.py`:
  - quantised float equals the PXR-decoded dB matrix bit for bit on fixtures;
  - float log-Mel reads `.logmel.npy`;
  - waveform frames (400/160) are RMS-normalised;
  - baselines are refused inside `recognise()` (type gate).
- [X] T064 [P] [US4] Evaluation runner tests in `tests/integration/test_eval_run.py`:
  - trials come from `build_trials()`, and enrolled-voice, unseen-voice (`synthetic_unseen`) and human results are reported separately;
  - every trial in `trials.jsonl` carries its recognition latency in ms;
  - `metrics.json` reports the frozen rule's operating point on the evaluated role;
  - metrics (top-1, top-3, unknown rejection, false rejection, recognised-and-correct) are hand-checked on a 10-trial synthetic result set;
  - confusion matrix;
  - per-speaker table;
  - speaker-cluster bootstrap CI is deterministic with seed 0;
  - Wilson interval matches the formula;
  - noise conditions white10db and bg10db are seeded.
- [X] T065 [P] [US4] `eval compare` tests in `tests/contract/test_cli_eval.py`: side-by-side table; differences; `E-EVAL-INCOMPARABLE` on a trial-set mismatch; a rule for another representation gives `E-REJECT-MISMATCH`.

### Implementation for User Story 4

- [X] T066 [US4] Implement the feature sources for the four representations in `src/pare/evaluation/representations.py` (makes T063 pass).
- [X] T067 [US4] Implement `run_evaluation()` in `src/pare/evaluation/recognition_eval.py` on top of `build_trials()`: the `EvalRun` files, metrics, the operating point on the evaluated role, per-trial latency, confusion, per-speaker and per-source breakdown, intervals and conditions. Reuse `src/pare/evaluation/uncertainty.py` for Wilson and add the cluster bootstrap there (makes T064 pass).
- [X] T068 [US4] Implement `compare_runs()` and the CLI verbs `eval run` and `eval compare` in `src/pare/cli/commands/eval.py`, and let `reject fit --representation` share the same path (makes T065 pass).
- [X] T069 [US4] Run the four representations on the frozen Phase 2 split: fit on validation, evaluate on test, with conditions clean, white10db and bg10db. Archive the run summaries in `specs/002-enrolled-word-recognition/representation-results.md`. Report enrolled-voice and unseen-voice results separately, whatever they show.

**Checkpoint**: The comparison exists for fixtures and for the real corpus.

---

## Stage 7: User Story 5, run the Phase 2 gate (Priority: P2)

**Goal**: `pare gate run --phase 2` evaluates SC-201–SC-208 and SC-070–SC-076, re-checks Phase 1,
and writes all evidence. Exit codes: 0 PASS, 10 FAIL, 11 BLOCKED.

**Independent Test**: Synthetic evidence fixtures designed to PASS, FAIL and BLOCK give the
correct status and exit code. `SC-201-human` is BLOCKED and names the uncovered words.

### Tests for User Story 5

- [X] T070 [P] [US5] Gate definition tests in `tests/gate/test_phase2_definition.py`:
  - `configs/gates/phase2.toml` thresholds equal the master values exactly (0.95, 0.98, 0.90, 0.05; minimum denominators 750, 450, 200);
  - Phase 1 is included;
  - SC-206 is non-gating.
- [X] T071 [P] [US5] Collector tests on synthetic evidence in `tests/gate/test_phase2_collectors.py`, one per collector (`recognition_accuracy`, `rejection`, `robustness`, `representation_comparison`, `dictionary_reproducibility`, `recognition_trace`, `recognition_latency`):
  - PASS, FAIL and BLOCKED cases;
  - the denominator rule from spec.md: recordings present but fewer evaluated trials than the minimum (for example after quarantine or crashes) give FAIL;
  - a missing bundle, or a source category with no recordings, gives BLOCKED;
  - nothing PASSes below its minimum;
  - a cohort with fewer than 3 speakers each covering every word gives BLOCKED, listing the uncovered speaker–word cells;
  - supplementary human results and unseen-voice synthetic results (FR-224) give INFO.
- [X] T072 [P] [US5] End-to-end gate tests in `tests/gate/test_phase2_gate_e2e.py`: on the fixture corpus with a test gate config (reduced denominators, clearly labelled as a fixture), the status and exit code are correct. A forced Phase 1 regression gives FAIL (exit 10).
- [X] T073 [P] [US5] Recognition benchmark tests in `tests/performance/test_bench_recognise.py`: the workload is declared; warm-up; fresh process; p50/p95 and RSS are reported.

### Implementation for User Story 5

- [X] T074 [P] [US5] Implement the `recognition_accuracy` and `rejection` collectors in `src/pare/evaluation/collectors/recognition_accuracy.py` and `src/pare/evaluation/collectors/rejection.py`.
- [X] T075 [P] [US5] Implement the `robustness` and `representation_comparison` collectors in `src/pare/evaluation/collectors/robustness.py` and `src/pare/evaluation/collectors/representation_comparison.py`, and extend SC-073 in `src/pare/evaluation/collectors/baselines.py`.
- [X] T076 [P] [US5] Implement the `dictionary_reproducibility` and `recognition_trace` collectors in `src/pare/evaluation/collectors/dictionary_reproducibility.py` and `src/pare/evaluation/collectors/recognition_trace.py` (audit-hook trace written to `recognition-trace.jsonl`).
- [X] T077 [US5] Implement `pare bench recognise` and the `recognition_latency` collector in `src/pare/bench/runner.py`, `src/pare/cli/commands/bench.py` and `src/pare/evaluation/collectors/recognition_latency.py`. Extend SC-074 in `src/pare/evaluation/collectors/environment.py` (makes T073 pass).
- [X] T078 [US5] Write `configs/gates/phase2.toml` per contracts/gate-phase2.md. Add `include` support (Phase 1 criteria re-run) to `src/pare/evaluation/gate.py`, and the `--phase 2` route in `src/pare/cli/commands/gate.py` (makes T070–T072 pass).
- [X] T079 [US5] Extend the Markdown report with confusion tables, per-speaker tables, trade-off and alignment figure links, the representation comparison and the human-coverage section in `src/pare/evaluation/render_md.py`.
- [X] T080 [US5] Run the Phase 2 gate on a clean checkout of the committed revision with the restored bundle. Archive `evidence/phase2/<rev>/` (report, env, figures, one-page README). The expected status is BLOCKED (SC-201-human) until O-2. Record the outcome honestly; no approval while anything is BLOCKED. Done: `evidence/phase2/3d62978/`, FAIL (exit 10); SC-203 FAILS, and SC-201-human and SC-202 are BLOCKED (O-2).

**Checkpoint**: The gate runs end to end. Phase 2 can PASS only after O-2.

---

## Stage 8: Polish and cross-cutting concerns

- [X] T081 [P] Measure recognition latency on the reference machine. Accept the recognition baseline in `benchmarks/reference-machine.toml` under delegation, with the measurement record.
- [X] T082 [P] Write documentation: `docs/recognition.md` (frontend, DTW, rejection, how to read a result), plus updates to `docs/provider-setup.md` (Phase 2 voices) and `docs/traceability.md` (FR-201–FR-223 and SC-201–SC-208 → tests).
- [X] T083 [P] Update `README.md` with a Phase 2 usage section and examples: build a dictionary, recognise a WAV, a silence rejection, a batch, evaluation and comparison, the gate. Add a `CHANGELOG.md` entry with decisions and known weaknesses.
- [X] T084 Run the full quality bar: `uv run ruff check`, `uv run mypy --strict src`, `uv run bandit -r src`, `uv run pip-audit`, `uv run pytest` with coverage, and `tools/check_coverage.py`. The core packages, including the new ones, must reach ≥90% line and ≥85% branch coverage, and the project ≥85% line.
- [X] T085 Validate the quickstart: run scenarios 1–7 of `specs/002-enrolled-word-recognition/quickstart.md`, and record the results in `specs/002-enrolled-word-recognition/quickstart-results.md`.

---

## Dependencies and execution order

- **Setup (T001–T006)** → **Foundational (T007–T018)** → user stories.
- **US1 (T019–T033)** depends only on Foundational. It is the MVP.
- **US2 (T034–T039)** depends on US1's `recognise()` (T031).
- **US3 (T040–T062)**:
  - T040–T054 depend only on Foundational and can run alongside US1 and US2;
  - T055 (O-1) blocks T056–T061;
  - T062 (O-2) blocks only the human cohort data.
- **US4 (T063–T069)** depends on US1 and US2. T069 also needs T061.
- **US5 (T070–T080)** depends on US1 to US4. T080 needs T060 and T061.
- **Polish (T081–T085)** comes last. T081 needs T077.

```text
Setup → Foundational → US1 → US2 ─┬→ US4 → US5 → Polish
                     └→ US3 (code) ┘      ↑
                         O-1 → corpus/dict ┘     O-2 → human cohort → SC-201-human
```

## Parallel examples

- **Setup**: T002, T003, T004, T005 and T006 together.
- **Foundational tests**: T007–T011 together. Then T013, T014 and T015 can proceed in parallel; T016 needs T015, and T017 (trial builder) needs T016's split handling.
- **US1 tests**: T019–T025 together. Then T026, T028 and T029 in parallel, then T027 → T030 → T031 → T032.
- **US3 tests**: T040–T047 together. Then T049, T052 and T053 in parallel alongside T048 → T050 → T051.
- **US5 collectors**: T074, T075 and T076 in parallel.

## Implementation strategy

1. **MVP**: Setup, Foundational and US1. This gives the first command that turns audio into a
   ranked word, on fixtures.
2. Add US2, so the engine says "unknown" honestly.
3. Ask O-1 as early as possible, because US3's corpus generation is the longest step (about 2.5 h). O-1 is already done (ADR 0003).
   Its code tasks proceed meanwhile.
4. Run US4, then US5. Evaluate the gate on a clean checkout and archive the evidence.
5. Phase 2 approval (SC-076, under delegation) is possible only after O-2 makes SC-201-human
   evaluable, and only if every criterion is PASS.
