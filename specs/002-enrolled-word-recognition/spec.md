# Feature Specification: Enrolled-Speaker Isolated Word Recognition (PARE Phase 2)

**Feature Branch**: `002-enrolled-word-recognition`

**Created**: 2026-12-05

**Status**: Draft. Decisions are taken under owner delegation (`docs/decisions/0002-owner-delegation.md`).

**Input**: User description: "Increment 002: Enrolled-speaker isolated word recognition (PARE
Phase 2). Derived from the master specification `specs/001-pare-acoustic-recognition/spec.md`
(User Story 3, FR-012, FR-028–FR-033, Phase 2 gate SC-201–SC-205), building on the approved
Phase 1."

**Parent specification**: `specs/001-pare-acoustic-recognition/spec.md`. Master requirement and
success-criterion IDs (FR-012, FR-028–FR-033, SC-201–SC-205, SC-070–SC-076) are kept unchanged,
including their thresholds. Requirements added by this increment are numbered FR-201 onwards.
They refine the master requirements and never relax them.

**Predecessor**: Phase 1 approved 2026-12-05 (`evidence/phase1/add16a5/APPROVAL.md`).

## Purpose

Phase 1 turns speech into a verified PXR acoustic image. Phase 2 is the first time PARE turns
audio into a **word**. A researcher enrols voices by recording each vocabulary word several times
and building a dictionary of PXR templates. A new recording from one of those voices is then
matched against the dictionary with a transparent classical method. The engine returns a ranked
list of words with their distances and the alignment it used. When the input is not one of the
words, is silence or noise, or is too uncertain, it says so explicitly.

The phase also answers the research question for this level: how does matching on PXR compare
with matching on the raw waveform and on full-precision features, measured on the same data?
Unfavourable results are reported like any other result.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Recognise a spoken word from an enrolled voice (Priority: P1)

A researcher has a dictionary built from reference recordings of 50 declared words by a set of
enrolled voices. They give the engine a new recording of one of those words by one of those voices,
as a WAV or as a PXR with its sidecar. The engine returns the best-matching words in ranked order.
For each candidate it gives the raw distance, the normalised distance, the dictionary and algorithm
versions, and the time alignment between the input and the winning template.

**Why this priority**: This is the first audio-to-word capability and the core value of the
phase. Everything else measures or protects it.

**Independent Test**: Build a dictionary from the reference split of a small fixture vocabulary.
Recognise a held-out recording of an enrolled voice. Check that the correct word ranks first and
the result carries every required field. Open the recogniser's file-access trace and confirm that
only the PXR and its sidecar were read, never the original WAV or float features.

**Acceptance Scenarios**:

1. **Given** a dictionary with enrolled templates for a word and a different recording of that word
   by an enrolled voice, **When** recognition runs, **Then** the result lists ranked candidates
   (at least the top 3, or every word if fewer), each with raw and normalised distance, plus the
   dictionary id, format version and content hash, matcher id and version, and the alignment path for the top candidate.
2. **Given** the same word spoken faster or slower than its templates, **When** the matcher
   compares them, **Then** it aligns them within its declared constraint. The input's frame timing
   is preserved and reported in seconds, and the reported alignment maps input frames to template
   frames without resampling either matrix.
3. **Given** a WAV input, **When** recognition runs, **Then** the WAV is first converted with the
   Phase 1 reference configuration. Recognition itself reads only the resulting decoded PXR.
4. **Given** any recognition result, **When** it is displayed or saved, **Then** scores are labelled
   as distances (or uncalibrated similarities) and never as probabilities or confidence
   percentages.
5. **Given** the same dictionary, input and configuration, **When** recognition is repeated,
   **Then** the result is identical: same ranking, same distances to the stated precision, same
   alignment.

---

### User Story 2 - Reject what is not a known word (Priority: P1)

The engine must not force every input into a vocabulary word. If the input is a word outside the
vocabulary, silence, background noise, or a match too weak to trust, the result is an explicit
**rejected** or **uncertain** outcome with a reason, and the ranked candidates are still
available for inspection.

**Why this priority**: Forced matches are prohibited by the constitution. Without rejection, the
accuracy numbers are meaningless.

**Independent Test**: Fit rejection thresholds on the validation split only. Freeze them, then
run the frozen test split's out-of-vocabulary words, silence and noise trials together with the
in-vocabulary trials. Check unknown rejection and in-vocabulary false rejection.

**Acceptance Scenarios**:

1. **Given** an out-of-vocabulary word, **When** recognition runs, **Then** the outcome is
   `rejected` with reason `out_of_vocabulary_or_low_similarity`, and no dictionary word is reported
   as the answer.
2. **Given** silence or a near-silent recording, **When** recognition runs, **Then** the outcome is
   `rejected` with reason `no_speech`. The engine never crashes and never fabricates a word.
3. **Given** background noise with no speech, **When** recognition runs, **Then** the outcome is
   `rejected` with reason `no_speech` or `out_of_vocabulary_or_low_similarity`.
4. **Given** two top candidates whose normalised distances are too close to separate under the
   frozen rule, **When** recognition runs, **Then** the outcome is `uncertain` and both words are
   listed.
5. **Given** thresholds fitted on validation data, **When** the frozen test split is evaluated,
   **Then** the thresholds, their fitting data hash and the fitting date are recorded. Any later
   change to them invalidates the test result and needs a new frozen test split.

---

### User Story 3 - Build the Phase 2 corpus and a reproducible dictionary (Priority: P1)

A corpus curator generates and imports the recordings Phase 2 needs. That means the 50-word
vocabulary spoken by at least 10 reference voices with 10 distinct realisations each, separate
validation and test recordings for enrolled voices, out-of-vocabulary words, silence and noise,
plus licensed human recordings. They then build the dictionary from the reference split only.
Building it twice from the same inputs produces the same dictionary, byte for byte.

**Why this priority**: Recognition cannot be measured without this corpus. Reproducibility is
how results can be trusted later.

**Independent Test**: Run the corpus plan and check the counts against FR-012 and the gate's
minimum evidence. Build the dictionary twice and compare hashes. Audit the split and confirm that
no test or validation recording, augmentation family or duplicate family contributed a template.

**Acceptance Scenarios**:

1. **Given** the Phase 2 manifest, **When** the plan is produced, **Then** it contains at least
   5,000 candidate reference recordings (50 words × at least 10 voices × 10 realisations), plus
   validation and test recordings for every enrolled voice and word, and the declared OOV and
   non-speech sets.
2. **Given** identical or near-identical realisations, **When** counts are reported, **Then**
   duplicates are grouped and do not count as separate realisations or voices.
3. **Given** a frozen split, **When** the dictionary is built twice, **Then** both builds have the
   same content hash. The dictionary records the split id, frozen split hash, feature
   configuration, template-selection rule and build tool version.
4. **Given** a dictionary file that is corrupt, from an incompatible version, or built from an
   unfrozen or compromised split, **When** it is loaded for formal evaluation, **Then** it is
   refused with a structured error.
5. **Given** fewer than 3 gating human speakers who each have reference, validation and at least
   3 test recordings of every vocabulary word, **When** the human part of the gate is evaluated,
   **Then** it is BLOCKED and names the uncovered speaker–word cells. It is never filled with
   synthetic audio, and the evaluated vocabulary is never shrunk to fit.

---

### User Story 4 - Compare PXR with conventional representations (Priority: P2)

A researcher wants to know whether the PXR representation helps or hurts. On identical splits,
with the same matcher settings and the same rejection-fitting procedure, they run the same
recognition on three representations: the raw waveform, full-precision log-Mel features and
decoded PXR. A fourth run, the quantisation ablation, separates the effect of 8-bit quantisation from everything else. The
results are labelled separately and reported side by side, with uncertainty intervals.

**Why this priority**: The constitution requires PXR's benefit to be measured, not assumed. It is
needed for the gate but does not block recognition itself.

**Independent Test**: Run the three representations plus the quantisation ablation on a small
frozen fixture split. Check that all four use identical sample lists, identical matcher settings and identical fitting procedures, and
that each result is labelled by representation.

**Acceptance Scenarios**:

1. **Given** a frozen split, **When** the comparison runs, **Then** waveform, float log-Mel and PXR
   results are produced for the same trials, labelled `baseline:waveform`, `baseline:float-logmel`
   and `primary:pxr`, plus the quantisation ablation `ablation:quantized-float`.
2. **Given** the comparison report, **When** it is read, **Then** it shows top-1 accuracy, top-3
   accuracy, unknown rejection and false rejection for each representation, plus the
   difference between PXR and float log-Mel. That difference is the quantisation and encoding
   effect.
3. **Given** a baseline path, **When** any primary recognition result is produced, **Then** the
   baseline features play no part in it. Baselines are separate, labelled experiments.

---

### User Story 5 - Run the Phase 2 gate (Priority: P2)

The project owner (or the agent under delegation) runs one command on a clean checkout. It
evaluates every Phase 2 criterion on the frozen test split and writes machine-readable and
human-readable evidence: confusion matrices, per-speaker scores, alignment examples, rejection
trade-off curves, the representation comparison (three representations plus the quantisation ablation), dictionary reproducibility and offline end-to-end
results. The status is PASS, FAIL or BLOCKED, and the exit code is nonzero unless the status is
PASS. Every Phase 1 criterion is re-checked too.

**Why this priority**: It is the formal acceptance of the phase, but it depends on Stories 1–4.

**Independent Test**: Run the gate against synthetic evidence fixtures designed to PASS, FAIL and
BLOCK, and check the status and exit code for each.

**Acceptance Scenarios**:

1. **Given** complete evidence, **When** the gate runs, **Then** it reports SC-201–SC-205 and
   SC-070–SC-076 with numerators, denominators, uncertainty intervals and status. SC-201 is
   reported separately for synthetic and human recordings.
2. **Given** fewer than 3 gating human speakers covering every vocabulary word, **When** the gate
   runs, **Then** the human part of SC-201 is BLOCKED and names the uncovered speaker–word cells. The overall status is
   BLOCKED, even if every synthetic result passes.
3. **Given** a regression in a Phase 1 criterion, **When** the Phase 2 gate runs, **Then** the
   overall status is FAIL.

---

### Edge Cases

- **Input far shorter or longer than every template** (a speech span under 0.15 s, or more than
  2× longer or shorter than every template): the alignment constraint makes a match impossible.
  The outcome is `rejected` with reason `duration_out_of_range`, never an error or a forced match.
  This applies to inputs within the declared resource limits. An input longer than the recognition
  input limit (10 s) is refused with a structured error before processing (FR-216); that is a
  refusal, not a recognition outcome.
- **Clipped, very quiet or DC-offset recordings**: accepted if Phase 1 validation accepts them.
  The Phase 1 quality flags are carried into the result. The Phase 2 rejection rule does not use
  them.
- **An empty dictionary, or a dictionary missing a declared word**: refused at load time for
  formal evaluation. Ad hoc use reports which words are missing.
- **A homophone or acoustically identical pair in the vocabulary**: not allowed in the declared
  vocabulary (an isolated-word matcher cannot separate them). The vocabulary validator refuses it.
- **Two templates of different words that are nearly identical** (for example a duplicate
  mislabelled during import): the dictionary build flags cross-word near-duplicates and refuses to
  build until they are resolved.
- **A test recording from the same source recording or augmentation family as a template**: the
  split audit fails and formal evaluation refuses to run.
- **A PXR input without a sidecar** (timing unknown): recognition still runs on the matrix. The
  result is marked `timing_unknown`, and alignment is reported in frames only.
- **PXR with a different feature configuration from the dictionary**: refused with a structured
  error. Templates and inputs must share one feature configuration.
- **Ties in distance**: broken deterministically by word id, then template id. If the tie is at the
  top, the outcome is `uncertain`.
- **Very large dictionaries or long inputs**: bounded by declared resource limits. If the limit is
  exceeded, the run fails safely with a structured error before memory is allocated.

## Requirements *(mandatory)*

### Master requirements carried unchanged

- **FR-012**: It MUST plan for 50 English words × at least 10 distinct reference voices × 10 unique
  realizations (5,000 candidate recordings), with separate validation and test speakers. *(In this
  increment the separate validation and test speakers are provided by FR-224. The full
  multi-speaker part of FR-012, with at least 30 voices, belongs to increment 003.)*
- **FR-028**: Build, persist and query a versioned multi-template PXR dictionary for at least 50
  declared words, including similar-sounding pairs and distinct unknown/non-speech tests. Templates
  MUST be derived from decoded PXR.
- **FR-029**: Provide interchangeable transparent numerical matchers (constrained DTW, normalised
  distances, template matching, nearest-neighbour), preserving alignment semantics for variable
  durations.
- **FR-030**: Each prediction MUST expose ranked candidates, raw and normalised matching scores,
  dictionary/model and algorithm versions, rejection reason if applicable and alignment
  information where supported. Uncalibrated scores MUST NOT be called probabilities.
- **FR-031**: Fit rejection thresholds on validation data, explicitly handle
  silence/noise/OOV/low-confidence samples, and separately report unknown rejection and
  in-vocabulary false rejection. No forced matches.
- **FR-032** *(Phase 2 portion)*: declared nuisance normalisation and rate variation. Unseen-speaker
  evaluation, efficient indexing and approximate-search evaluation belong to increment 003.
- **FR-033**: No pretrained ASR, pretrained speech encoders, multimodal models, remote transcription
  or external language models in primary outputs or features. Speech synthesis stays outside
  inference.

### Corpus and vocabulary

- **FR-201**: The system MUST hold a declared, versioned 50-word vocabulary. It MUST include
  confusable minimal pairs, MUST NOT contain homophones, and MUST record for each word its spelling,
  pronunciation(s) and whether licensed human recordings exist for it.
- **FR-202**: The vocabulary MUST include every word of the licensed human dataset in use
  (Speech Commands v0.02: 35 words) so that human coverage is as large as possible. The remaining
  words are chosen to form confusable pairs with them.
- **FR-203**: The Phase 2 manifest MUST yield at least 10 distinct reference voices from at least
  2 independent synthesis engines, with 10 unique realisations per word per reference voice. Voice
  identities follow the master rule: altered settings of one base voice are not separate voices.
  No single base model may provide more than half of the reference voices.
- **FR-204**: For every enrolled voice and word, the corpus MUST contain separate validation
  recordings and at least 3 held-out test recordings. These come from different source recordings
  than the reference templates.
- **FR-205**: The corpus MUST include out-of-vocabulary words, silence and noise trials, with at
  least 200 trials per source category: synthetic, and human/real-noise. They are split into
  validation and test parts.
- **FR-206**: Human recordings MUST come only from licensed or consented sources with approved
  rights records. Each human enrolled speaker needs reference, validation and at least 3 held-out
  test utterances per covered word. Words without such recordings MUST be reported as uncovered.
- **FR-207**: Splits for Phase 2 MUST keep whole source recordings, augmentation families and
  duplicate families inside one split. Splitting by speaker is not required in this phase, which
  is an enrolled-speaker experiment. The test split MUST be frozen before any threshold is fitted.
- **FR-224**: Besides the enrolled reference voices, the corpus MUST contain at least 2 synthetic
  voice identities used **only for validation** and at least 2 used **only for test**, so the
  validation and test speaker sets are disjoint from each other and from the reference voices.
  Each has at least 3 recordings per vocabulary word plus OOV recordings. They never contribute
  templates and are never used to fit thresholds. Their results are reported separately as
  *unseen-voice synthetic* results; in Phase 2 they are reported but do not gate.

### Dictionary

- **FR-208**: A dictionary MUST be built only from decoded PXR of reference-split samples. It MUST
  record its vocabulary version, split id and frozen hash, feature configuration, template-selection
  rule, build version and a content hash.
- **FR-209**: Building a dictionary twice from the same inputs MUST produce identical content
  hashes.
- **FR-210**: Loading a dictionary MUST check its integrity and version, and refuse corrupt,
  incompatible or unfrozen-split dictionaries for formal evaluation, with structured errors.
- **FR-211**: Dictionary building MUST detect near-duplicate templates across different words and
  refuse to build until they are resolved.

### Recognition

- **FR-212**: The primary matcher MUST be constrained dynamic time warping with a declared global
  constraint, a declared step pattern, a declared local distance and path-length normalisation. A
  second, simpler matcher (nearest-template distance on a fixed-length summary) MUST be available
  behind the same interface. Matchers are selected by configuration and identified by id and
  version in every result.
- **FR-213**: A result MUST contain:
  - an outcome: `recognised`, `uncertain` or `rejected`;
  - the top word, when recognised;
  - a ranked list of candidate words, each with raw distance, normalised distance and its best
    template id;
  - a rejection or uncertainty reason;
  - the alignment path for the top candidate, in frames and in seconds when timing is known;
  - the dictionary, matcher, rejection-rule and feature-configuration ids and versions;
  - the Phase 1 quality flags of the input.
- **FR-214**: Recognition MUST read only decoded PXR and its sidecar. A WAV input MUST first be
  converted with the Phase 1 pipeline, and that conversion is recorded in the result.
- **FR-215**: Recognition MUST be deterministic for a given dictionary, input and configuration.
- **FR-216**: Recognition MUST enforce resource limits (input duration, dictionary size, alignment
  cost) before allocating large buffers, and fail safely with structured errors.

### Rejection

- **FR-217**: Rejection MUST combine a declared no-speech rule, a distance threshold and a
  margin rule between the top two candidates. The no-speech rule uses declared, fixed constants.
  The distance and margin thresholds are fitted on the validation split only, using a declared
  target operating point, and are frozen with the hash of their fitting data.
- **FR-218**: The system MUST report the full rejection trade-off on validation data: unknown
  rejection against in-vocabulary false rejection across thresholds. It MUST report the chosen
  operating point on test data.

### Baselines and comparison

- **FR-219**: On identical frozen splits, the system MUST run the same recognition and rejection
  procedure on three representations (raw waveform, full-precision float log-Mel, decoded PXR),
  plus the quantisation ablation of FR-220.
  Results are labelled by representation and the baselines never feed primary results.
- **FR-220**: The comparison MUST isolate the effect of quantisation by also evaluating
  float log-Mel values that have been quantised and then dequantised with the PXR mapping.

### Interfaces and evaluation

- **FR-221**: The library and the `pare` command line MUST support:
  - building a dictionary;
  - inspecting a dictionary;
  - recognising one WAV or PXR file into a result as in FR-213;
  - recognising a batch;
  - evaluating a frozen split.
  Every command offers single-object JSON output. Exit codes follow the existing contract, with
  recognition outcomes (`recognised`, `uncertain`, `rejected`) all exiting 0.
- **FR-222**: Evaluation MUST produce:
  - top-1 and top-3 accuracy;
  - unknown rejection and in-vocabulary false rejection;
  - word confusion matrices;
  - per-speaker and per-source breakdowns (enrolled synthetic, unseen-voice synthetic, human),
    with denominators and 95% intervals;
  - the chosen rejection operating point measured on test data;
  - rejection trade-off curves;
  - DTW alignment examples;
  - noise-condition results;
  - latency per recognition.
- **FR-223**: A Phase 2 gate configuration MUST evaluate SC-201–SC-205 together with SC-070–SC-076.
  It MUST re-check every Phase 1 criterion.

### Key Entities

- **Vocabulary**: a versioned set of words, each with spelling, pronunciations, confusable partners
  and human-coverage status.
- **Enrolled voice**: a synthetic voice identity (engine, base model, speaker) or a human speaker
  (hashed dataset id), with rights reference and role (`reference`, also used for held-out
  recordings in this phase).
- **Template**: one decoded PXR matrix from a reference-split sample, with its word, voice, sample
  id and hashes.
- **Dictionary**: a versioned collection of templates per word, with its build provenance and
  content hash.
- **Matcher**: a named, versioned distance method with declared parameters (constraint, step
  pattern, local distance, normalisation).
- **Rejection rule**: a declared no-speech rule plus frozen distance and margin thresholds, their
  target operating point and the hash of the validation data they were fitted on.
- **Recognition result**: the outcome, ranked candidates, distances, reason, alignment, versions and
  quality flags for one input.
- **Evaluation run**: a frozen split, dictionary, matcher, rejection rule and representation, with
  metrics, breakdowns and artifacts.

## Success Criteria *(mandatory)*

### Phase 2 gate (master criteria, unchanged)

- **SC-201**: Top-1 accuracy ≥95% on held-out synthetic recordings of enrolled voices and ≥95% on
  held-out human recordings of enrolled speakers, reported independently.
- **SC-202**: Top-3 accuracy ≥98%.
- **SC-203**: Unknown rejection ≥90% and in-vocabulary false rejection ≤5% on the declared open-set
  test.
- **SC-204**: No crash on silence or non-speech. Moderate-noise accuracy is measured and reported.
- **SC-205**: Test outputs include ranked candidates, dictionary versions and rejection behaviour.
  Offline end-to-end tests and dictionary reproducibility tests pass.

**Minimum evidence** (master, unchanged): at least 5 enrolled synthetic voices and at least 3
consented or licensed human speakers, each with at least 3 independent held-out utterances per
vocabulary item; at least 200 OOV/non-speech trials per source category (synthetic, and
human/real-noise); distinct validation data.

**Denominator rule** (applies to every Phase 2 criterion; consistent with the Phase 1 gate rule
"BLOCKED = missing prerequisite" and the constitution's "the affected human gate MUST remain
BLOCKED"):

- If the **required recordings do not exist**, the criterion is **BLOCKED**. Examples: the corpus
  bundle is absent, the consented cohort has not been recorded, or a source category has no data.
  The report names what is missing (for example the uncovered speaker–word cells).
- If the **recordings exist but the evaluated denominator is below the minimum**, the criterion
  **FAILS**. Examples: trials lost to quality quarantine, duplicates, crashes or limit refusals.
- A criterion never PASSes below its minimum.

**Common gates** SC-070–SC-076 apply as in the master specification. For SC-073 this means the
three-way comparison and the quantisation ablation. For SC-074 it means recognition latency is
added to the benchmark.

### Additional measurable outcomes for this increment

These are checked by tests and reported by the gate. They are targets of this increment, not
master gate criteria. Missing SC-206 is reported as a known weakness with measurements; it does
not FAIL the phase.

- **SC-206**: A researcher can turn a single recording into a ranked word result with one command.
  On the reference machine, the time from WAV to result is at most 2 seconds for a 1-second
  recording with the full Phase 2 dictionary (95th percentile).
- **SC-207**: For the same inputs, 100% of repeated dictionary builds and repeated recognitions
  give identical hashes and results.
- **SC-208**: 100% of formal recognition results open only the input's PXR and sidecar plus
  the dictionary, as shown by file-access tracing during the gate.

## Assumptions

Decisions taken under owner delegation (ADR 0002) and recorded here as defaults:

- **Vocabulary**: all 35 Speech Commands v0.02 words (`yes no up down left right on off stop go`,
  `zero` to `nine`, `bed bird cat dog happy house marvin sheila tree wow backward forward follow
  learn visual`), plus 15 words chosen to form confusable pairs with them or with each other:
  `bad bet bat bit pat hat log word mouse free fine sip zip cup ten`. There are no homophones; for
  example `won` (with `one`) and `two`/`to` are deliberately excluded. The final list is validated
  for homophones at plan time.
- **Human coverage** (checked against the full Speech Commands v0.02 index at plan time, research
  R2-002): no Speech Commands speaker has even 3 takes of all 35 of its words, and the 15 added
  words have no licensed human source at all. The gating human evidence therefore comes from a
  **consented cohort** of at least 3 speakers who each record all 50 words (research R2-004). The
  human part of SC-201 is **BLOCKED** until that cohort exists. This is the one practical blocker
  that needs the project owner. Narrowing the evaluated vocabulary, or counting different speakers
  per word, would change the evaluation population: a substantive amendment, not a delegated
  decision.
- **Speech Commands as supplementary data**: speakers with at least 5 takes of a word (1 reference,
  1 validation, at least 3 test, satisfying FR-206) give a per-word human result for the 35 shared
  words. It is labelled supplementary and does not gate.
- **Real noise**: the human/real-noise non-speech category uses segments cut from the Speech
  Commands background-noise recordings (CC BY 4.0) plus recorded silence.
- **Synthetic voices**: reference voices come from several Piper voice models and speakers plus
  eSpeak NG voices. Each Piper model is licence-checked under the rule approved on 2026-12-05
  (clearly allows research use; unclear licences are dropped). Speakers of one multi-speaker model
  count as distinct identities but share one base model, so the FR-203 cap applies.
- **Phase 2 is an enrolled-speaker experiment**: the same voices supply reference, validation and
  test recordings, but never the same source recording. In addition, FR-224's held-out validation
  and test voices give a first, non-gating unseen-voice measurement. Full unseen-voice evaluation
  (at least 30 voices) is increment 003.
- **Rejection operating point**: thresholds are fitted on the enrolled voices' validation trials
  to keep in-vocabulary non-recognition at or below **3%** while maximising unknown rejection. The
  3% fitting target is deliberately stricter than SC-203's 5% limit, leaving room for sampling
  error on test.
- **Moderate noise** for SC-204 means additive white and background noise at 10 dB SNR with recorded
  seeds, the same regime as the Phase 1 augmentation.
- **Out of scope for this increment**: full, gating unseen-speaker evaluation (only the
  non-gating FR-224 measurement is in scope), the 30-voice corpus, indexed or
  approximate search, phoneme recognition and continuous speech (increments 003–005); trained
  (learned) models; any REST or graphical interface.
- **Dependencies**: the approved Phase 1 pipeline, codec, corpus factory and gate harness;
  installed Piper and eSpeak NG; network access only for one-time voice-model and dataset
  downloads (approved for this project).
