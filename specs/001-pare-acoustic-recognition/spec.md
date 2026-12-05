# Feature Specification: PXR Acoustic Recognition Engine (PARE)

**Feature Branch**: `001-pare-acoustic-recognition` (proposed)

**Created**: 2026-12-05

**Status**: Draft — pending project-owner approval

**Specification Version**: 1.0.0

**Input**: User description: "PXR Acoustic Recognition Engine (PARE) master feature specification —
six-phase research engine converting WAV speech to PXR acoustic matrices and deriving text from
them; implemented in Python per the project owner's requirement." Source documents: attached
`constitution.md`, PARE Constitution v1.0.0 (proposed).

**Constitution Authority**: `.specify/memory/constitution.md`. The supplied constitution remains
authoritative; this specification does not amend it. In any conflict, the constitution controls.

**Delivery Model**: Six-phase master feature specification. Phase 1 and the shared corpus/testing
capabilities necessary to validate it constitute the first implementation increment. Subsequent
phases require their own feature breakdown and plans, and may not be declared complete until
preceding gates and owner approvals are satisfied.

## Overview and Scope

PARE enables a researcher to convert digital speech into a reproducible PXR acoustic matrix and
independently derive written text from that matrix. It investigates whether the existing PXR
representation can support accurate, explainable, offline speech recognition. It is **not** a
wrapper around an external speech recognition service. The representation's accuracy, storage and
runtime trade-offs MUST be measured against conventional features, including unfavorable results.

**Primary actors**:

- **Research engineer** — converts audio, builds dictionaries and runs experiments.
- **Corpus curator** — generates, licenses, verifies and partitions speech.
- **Application developer** — uses the reusable Python library.
- **Project owner** — reviews evidence and approves progression.

English is the initial language; the engine MUST accommodate further languages, dialects, phoneme
inventories and writing systems without redesigning the core.

**In scope**: WAV ingestion; acoustic processing and approved PXR codec integration; synthetic voice
and phoneme corpus generation; independent human corpus import; template-based word recognition;
unseen-speaker recognition; phoneme recognition; continuous speech decoding; faithful linguistic
reconstruction; local library and research CLI; automated tests; reproducible evaluation and phase
release evidence.

**Out of scope**: PenPal application integration, mobile UI, printing, messaging, unrestricted
human-level comprehension, production speech recognition claims, mandatory cloud infrastructure,
and training or deploying a general-purpose foundation model. FastAPI and Angular adapters are
optional and not initial delivery requirements. External ASR or language models cannot produce
primary inference outputs.

**Research distinction**: Exact reconstruction of PXR pixels is not reversibility of WAV, and
neither guarantees correct recognition. Acoustic features and quantization are lossy
transformations. Success means passing the declared gates with transparent evidence, not proving
that PXR is inherently superior.

## User Scenarios & Testing *(mandatory)*

Priorities represent **dependency order rather than optionality**: all six phases and the shared
capabilities are mandatory overall. Each story is independently demonstrable using its prerequisite
artifacts or approved fixtures. A demonstration does not replace the complete phase gate in
Success Criteria.

### User Story 1 - Convert WAV to PXR and reconstruct the matrix (Priority: P1; Phase 1)

As a research engineer, I want to ingest WAV files, inspect their time-frequency representation,
produce an approved PXR file and recover its exact numerical matrix without needing the original
WAV, so that acoustic experiments operate on a repeatable canonical input.

**Why this priority**: All recognition depends on verified conversion and actual codec
compatibility.

**Independent Test**: Convert a fixture suite containing known signals and synthetic speech, reopen
the generated PXR independently, compare pixels, timing and metadata, and rerun with identical
configuration. No recognition algorithm is required.

**Acceptance Scenarios**:

1. **Given** a valid mono 16 kHz PCM recording, **When** it is converted using the reference
   configuration, **Then** the output contains an approved PXR matrix, timing and provenance
   metadata and reconstructible acoustic artifacts.
2. **Given** a supported stereo recording or different sample rate, **When** conversion is
   requested, **Then** normalization is performed according to recorded rules, without silently
   changing duration semantics.
3. **Given** a known sinusoid, sweep, impulse, silence or mixed signal, **When** spectral features
   are extracted, **Then** independently calculated spectral expectations and matrix dimensions are
   satisfied.
4. **Given** at least 1,000 valid randomized matrices and approved codec fixtures, **When** PXR is
   serialized and decoded, **Then** every pixel and associated required metadata round-trips
   exactly.
5. **Given** an invalid, truncated, oversized or unsupported WAV/PXR, **When** processing is
   attempted, **Then** it returns a structured failure before unsafe allocation; the input is not
   treated as a successful sample.
6. **Given** the same WAV and pinned environment/configuration, **When** conversion is repeated,
   **Then** deterministic output hashes agree; cross-platform comparisons instead use declared
   numerical tolerances.
7. **Given** only the PXR and its required metadata, **When** the matrix reconstruction operation is
   invoked, **Then** no original WAV or float feature file is read.

---

### User Story 2 - Generate and curate AI speech and phonetic test data (Priority: P1; starts Phase 1, expands through Phase 6)

As a corpus curator, I want to generate labelled WAV recordings from versioned word, phone and
sentence manifests using diverse AI voices, so that experiments and regression suites can be
expanded automatically and economically.

**Why this priority**: Automated data generation is an acceleration mechanism and must exist early,
but synthetic speech cannot replace independent human validation.

**Independent Test**: Submit a small manifest to an available synthesis adapter, validate the WAV
files and metadata, interrupt and resume the generation, rerun using cache only, import a licensed
human fixture and verify split isolation.

**Acceptance Scenarios**:

1. **Given** a manifest defining text, phonetic intent, voice identities and synthesis settings,
   **When** generation runs, **Then** it creates traceable WAV samples, verifies their audio,
   records actual provider configuration and labels each sample's source and split.
2. **Given** phoneme targets, **When** context samples are generated, **Then** they cover valid
   syllables, minimal pairs, carrier phrases and connected speech; unsupported contexts are
   documented rather than fabricated.
3. **Given** duplicate or nearly identical realizations, **When** corpus counts are computed,
   **Then** they do not inflate independent sample or speaker counts.
4. **Given** a timeout, quota exhaustion, cancellation or transient provider error, **When** the run
   resumes, **Then** valid cached samples are reused, incomplete records are recovered or
   quarantined, and budget ceilings remain enforced.
5. **Given** cached fixtures and network disabled, **When** routine tests are run, **Then** no
   synthesis calls or paid requests are made.
6. **Given** a requested pronunciation and unverified provider alignment, **When** metadata is
   registered, **Then** intended labels and estimated timings remain distinct from independently
   verified ground truth.
7. **Given** an augmented sample derived from an existing recording, **When** partitions are
   validated, **Then** it cannot cross an incompatible split from its source family.

---

### User Story 3 - Recognize words from an enrolled speaker (Priority: P2; Phase 2)

As a researcher, I want to build a multi-template acoustic dictionary and recognize an isolated word
from a previously enrolled speaker, including an explicit unknown outcome, so that I can measure
PXR-based word recognition independently.

**Why this priority**: First recognition milestone; depends on the verified Phase 1 conversion and
corpus capabilities.

**Independent Test**: Build a dictionary using only reference samples for at least 50 declared
words; run unseen recordings of enrolled voices and speakers, out-of-vocabulary words, silence and
non-speech; compute top-k and rejection metrics without test-set tuning.

**Acceptance Scenarios**:

1. **Given** enrolled PXR templates for a word and a different recording of that word, **When**
   recognition runs, **Then** it returns ranked candidates and raw/normalized distances, dictionary
   and algorithm versions and alignment information where supported.
2. **Given** differences in speaking rate, **When** constrained DTW or another declared classical
   matcher compares the matrices, **Then** alignment is evaluated without destroying frame timing or
   reading original WAV features.
3. **Given** an unknown word, silence or an uncertain match, **When** validation-fitted rejection
   rules apply, **Then** the prediction is explicitly rejected or marked uncertain rather than
   forced into a dictionary word.
4. **Given** the same corpus and settings, **When** the raw-waveform, floating-point and PXR
   experiments run, **Then** their evaluation results are comparable and separately labelled.
5. **Given** a similarity score that has not been independently probability-calibrated, **When** a
   result is displayed, **Then** it is not represented as a probability.

---

### User Story 4 - Recognize words from unseen voices (Priority: P3; Phase 3)

As a researcher, I want the same word dictionary to work with previously unseen speakers, accents
and acoustic conditions, so that memorizing a particular synthetic or human voice does not count as
generalization.

**Why this priority**: Generalization beyond enrolled voices; depends on Phase 2 approval.

**Independent Test**: Build the dictionary from reference speakers; freeze validation-selected
thresholds; evaluate disjoint synthetic voices, human speakers and a controlled 10 dB SNR set. Run a
separately held-out synthesis-engine experiment where possible.

**Acceptance Scenarios**:

1. **Given** a speaker-disjoint test manifest, **When** recognition executes, **Then** unseen
   synthetic and human metrics are reported separately, with no identity or augmentation leakage.
2. **Given** speech at controlled 10 dB SNR, **When** recognition runs, **Then** accuracy is
   measured against the same declared vocabulary and the noise source and seed are reproducible.
3. **Given** at least 100 clean examples in a subgroup and accuracy below 65%, **When** results are
   reviewed, **Then** the weakness receives documented analysis and remediation or an explicitly
   owner-approved scope restriction.
4. **Given** no independent second synthesis engine, **When** provider generalization is evaluated,
   **Then** that claim is BLOCKED, never inferred from multiple voice settings of one provider.
5. **Given** a larger dictionary, **When** indexed or optimized template search is used, **Then**
   candidate behavior, latency, resource use and any accuracy trade-offs are reported.

---

### User Story 5 - Identify phonemes and acoustic component sequences (Priority: P4; Phase 4)

As a researcher, I want to recognize phonetic components in multiple contexts and infer their
sequence without supplied boundaries, so that words can eventually be recognized without a memorized
recording of every word.

**Why this priority**: Enables recognition beyond memorized words; depends on Phase 3 approval.

**Independent Test**: Build a versioned phonetic corpus covering the declared inventory; evaluate
both given-boundary classification and boundary-free decoding using held-out speakers and a
novel-word-form test.

**Acceptance Scenarios**:

1. **Given** a declared phoneme inventory and dialect mappings, **When** corpus coverage is
   calculated, **Then** all declared classes appear in reference and applicable test manifests and
   unsupported contexts are documented.
2. **Given** verified context-labelled segments, **When** classification runs, **Then** per-class
   confusion and macro recall are computed independently for synthetic and human samples.
3. **Given** a continuous PXR matrix with no oracle phone boundaries, **When** sequence recognition
   runs, **Then** it emits ordered phone hypotheses, uncertain boundaries, ranked alternatives and
   insertion/deletion/substitution accounting.
4. **Given** a trusted alignment, **When** boundary quality is measured, **Then** deviations for
   correctly matched boundaries and unmatched boundaries are reported separately.
5. **Given** a novel word form containing known phonetic units, **When** decoding runs, **Then** it
   uses compositional acoustic evidence, not a memorized test-word recording.
6. **Given** a generated phoneme prompt or automatic alignment, **When** formal metrics are
   computed, **Then** labels are accepted only with the documented quality-screening and independent
   audit required by the constitution.

---

### User Story 6 - Transcribe continuous speech (Priority: P5; Phase 5)

As an application developer, I want to pass an uninterrupted WAV recording or its PXR
representation to the engine and receive an ordered word sequence, so that users are not required
to pause between words.

**Why this priority**: Continuous recognition builds on phoneme recognition; depends on Phase 4
approval.

**Independent Test**: Transcribe frozen, previously unseen sentence recordings using a versioned
lexicon of at least 500 entries and the accepted acoustic model. Do not supply reference text, word
boundaries or phone boundaries at inference.

**Acceptance Scenarios**:

1. **Given** an utterance with coarticulation and no silence between words, **When** decoding runs,
   **Then** it returns ordered words or explicit unknown tokens and ranked hypotheses rather than
   requiring pause-based segmentation.
2. **Given** a previously unenrolled word form that can be composed from known phonetic components,
   **When** recognition runs, **Then** the declared novel-word test measures the result separately,
   including unknown outcomes.
3. **Given** silence or non-speech, **When** inference runs, **Then** it rejects or marks the input
   uncertain without inventing a transcript.
4. **Given** a multi-sentence recording within configured limits, **When** processing runs,
   **Then** output ordering, timestamps and duration constraints remain consistent; oversized input
   fails safely.
5. **Given** a frozen benchmark and declared CPU environment, **When** evaluation runs, **Then** WER,
   CER, PER, exact sentence match, real-time factor and robustness metrics are emitted.
6. **Given** a hypothesis ranked partly by local language priors, **When** a user inspects the
   decoding trace, **Then** acoustic and linguistic contributions can be distinguished.

---

### User Story 7 - Reconstruct faithful written text (Priority: P6; Phase 6)

As a future PenPal application developer, I want readable text with punctuation, capitalization and
contextually plausible word choices, while preserving what was actually said and making ambiguity
visible.

**Why this priority**: Final research phase; depends on Phase 5 approval and its retained raw
hypotheses.

**Independent Test**: Run a local linguistic layer against frozen Phase 5 hypotheses, then compare
paired raw and corrected transcripts with independently established reference text and semantic
challenge annotations.

**Acceptance Scenarios**:

1. **Given** a candidate lattice with plausible homophones, **When** context disambiguation runs,
   **Then** the selected spelling is supported by the acoustic hypotheses and declared linguistic
   evidence, or ambiguity is flagged.
2. **Given** unpunctuated or uncapitalized speech hypotheses, **When** reconstruction runs, **Then**
   it produces readable text without inventing details.
3. **Given** names, amounts, dates or negation, **When** changes are proposed, **Then** critical
   spans are preserved where supported; unsupported or ambiguous alternatives are explicitly
   flagged.
4. **Given** a correction trace, **When** a user inspects or reverses a correction, **Then** the raw
   transcription can be recovered exactly and each change has a recorded rationale.
5. **Given** an ambiguous or out-of-domain recording, **When** the system cannot reliably resolve
   the content, **Then** it emits an uncertain/unsupported outcome instead of a confident
   fabricated sentence.
6. **Given** no reference transcript or network access at inference, **When** linguistic correction
   runs, **Then** it operates using local hypotheses and declared linguistic resources only.

---

### User Story 8 - Execute reproducible automated gates (Priority: P1; cross-phase)

As the project owner, I want a clean-environment command that verifies each phase against frozen
data and produces machine-readable and readable evidence, so that coding agents cannot claim
readiness solely because code was written.

**Why this priority**: Every phase's completion depends on automated, evidence-backed gates.

**Independent Test**: Execute a cached smoke test, a complete phase gate and intentionally failing
or blocked test cases; inspect reports, exit status and traceability. The harness itself can be
tested using synthetic metric fixtures without a completed recognizer.

**Acceptance Scenarios**:

1. **Given** a frozen manifest, configuration and revision, **When** a gate executes, **Then** it
   reports counts, denominators, all applicable metrics, baseline comparisons, resource
   consumption, failures and PASS/FAIL/BLOCKED.
2. **Given** missing human evidence, licence approval, codec fixtures or necessary annotations,
   **When** a dependent mandatory gate executes, **Then** the outcome is BLOCKED and the command
   returns nonzero.
3. **Given** a threshold failure or regression above the constitutional limit, **When** a gate runs,
   **Then** CI cannot silently pass; results are preserved for review.
4. **Given** a compromised test split, **When** it is detected, **Then** it is rejected for formal
   evaluation; a new frozen split is required and historic results retained.
5. **Given** a proposed phase release, **When** the evidence is inspected, **Then** all prior
   mandatory gates remain green and completion requires explicit owner approval.

### Edge Cases

| Case | Required outcome |
|------|------------------|
| Empty/truncated WAV, invalid headers, unsupported encoding, corrupt PXR | Structured error; no unsafe allocation or corrupted artifact counted as valid. |
| Valid silence, clipping, extremely low amplitude or non-speech | Valid conversion if permitted by input rules; explicit quality flags and rejection/uncertainty at recognition; no fabricated transcript. |
| Stereo, arbitrary sample rate or short recording near a frame boundary | Supported input follows documented normalization/padding rules; unsupported input rejected; no silent timing loss. |
| NaN/Inf, invalid intensity, dimension overflow, excessive duration | Reject invalid numeric values and enforce resource limits before processing; count quantization saturation separately. |
| Same word spoken at different pitch, speed, accent or prosody | Preserve variation, evaluate separately and use declared alignment/normalization; no guarantee of invariance. |
| Identical waveforms, duplicate TTS output, augmentation siblings, multiple settings of one voice | Deduplicate or group appropriately; do not inflate distinct speakers or independent utterances. |
| Provider unavailable, budget exhausted, interrupted generation | Resume from valid cached artifacts; mark unavailable tests BLOCKED if evidence is needed; no uncontrolled retries or charges. |
| Unsupported phonetic input or impossible phone context | Record unsupported capability, quarantine invalid output and report coverage gap. |
| Different spellings of acoustically indistinguishable words | Use context only where evidence supports it; otherwise preserve ambiguity. |
| Unknown word, low confidence, poor recording, overlapping or out-of-domain speech | Explicit unknown/uncertain/unsupported result, not forced recognition. |
| Missing PXR codec/specification | Do not invent a replacement claiming compatibility; codec gate BLOCKED. |
| Missing human corpus, uncertain rights, unverified phonetic labels | Exclude affected assets from formal evidence; relevant gates BLOCKED. |
| Missing configuration or mismatched artifact/schema/index version | Reject incompatible artifacts or require explicit supported migration; record failure. |
| Test leakage or unauthorized threshold modification | Invalidate affected evaluation and preserve old results; governance approval required for substantive changes. |

## Requirements *(mandatory)*

The following requirement IDs are stable traceability anchors. Roman numerals identify
constitutional principles; P1–P6 in phase references refer to delivery phases, not user-story
priority. All MUST requirements are mandatory in their applicable phase.

### Functional Requirements

#### WAV ingestion, acoustic processing and PXR (Principles I, V, VI; Phase 1)

- **FR-001**: The system MUST expose local single-file and batch WAV conversion, validation and
  numerical matrix reconstruction through a reusable Python library and research CLI.
- **FR-002**: It MUST decode and validate WAV, bound input bytes, duration, dimensions and estimated
  memory before expensive allocation; support documented conversion to mono 16 kHz, 16-bit PCM and
  explicit unsupported-input outcomes.
- **FR-003**: It MUST implement reproducible STFT and log-Mel extraction with reference settings of
  25 ms window, 10 ms hop and 80 Mel bands. Window type, FFT size, padding, frequency range,
  flooring, scaling, normalization and orientation MUST be versioned and recorded. Changes require
  comparison with the reference.
- **FR-004**: It MUST map frequency bands and time frames to distinct matrix axes and convert
  log-power to grayscale using a fixed, documented mapping, with equal RGB channels and fixed
  documented alpha if required. Display-only palettes MUST NOT become numerical features.
- **FR-005**: It MUST reuse the approved PXR specification and codec, preserving schema, extension,
  compression and color semantics. Any incompatible change requires formal amendment or an approved
  compatible extension. An unavailable contract blocks compatibility claims.
- **FR-006**: It MUST serialize and deserialize pixels and retain associated required metadata
  exactly using a compatible metadata mechanism or sidecar; it MUST recover duration, time origin,
  frame intervals and axis semantics without reading original audio. Resizing MUST NOT silently
  destroy alignment information.
- **FR-007**: It MUST retain or reproducibly reconstruct original WAV (subject to retention policy),
  normalized PCM, floating-point features and PXR matrix; record hashes, algorithm versions and
  parameters. Deleted personal data MUST NOT be silently regenerated or retained contrary to policy.
- **FR-008**: Primary acoustic recognition MUST consume decoded PXR, not original WAV or parallel
  float features; alternative inputs may be used solely by clearly identified benchmark paths.
  Instrumentation MUST verify that boundary.
- **FR-009**: It MUST report quantization error and saturation/clipping counts, matrix dimensions,
  frame mapping, encoded/decoded size, compression and conversion performance; nearest-integer 8-bit
  mapping is the reference quantization.
- **FR-010**: It MUST provide reproducible visualization of waveform, acoustic matrix and PXR as
  relevant, without conflating display palette or pixel fidelity with speech recognition accuracy or
  WAV reversibility.

#### AI voice and phoneme corpus factory (Principles III, IV, V, VI; Phases 1–6)

- **FR-011**: The system MUST generate labelled WAV corpora from versioned manifests through
  provider-neutral local TTS and optional cloud synthesis adapters; at least two independent engines
  are required when available for formal provider comparison. Cached fixtures MUST support offline
  routine operation.
- **FR-012**: It MUST plan for 50 English words × at least 10 distinct reference voices × 10 unique
  realizations (5,000 candidate recordings), with separate validation and test speakers; the full
  multi-speaker corpus MUST include at least 30 distinct synthetic voices and at least five held-out
  identities, plus an independent human cohort. Identical/near-identical repeats and altered
  settings of one base voice do not count as independent voices or realizations.
- **FR-013**: It MUST support versioned phonetic inventories, pronunciation variants and dialect
  mappings; an initial normalized 39-phone English inventory is permissible with documented IPA
  mapping differences. The engine MUST NOT assume one universal English inventory size.
- **FR-014**: It MUST generate and verify coverage for vowels, consonants, diphthongs,
  voiced/unvoiced pairs, plosives, fricatives, affricates, nasals, approximants, lexical stress,
  syllable positions and contextual allophones, using natural CV, VC, CVC, clusters, minimal pairs,
  carrier phrases and sentences. Bare phones may supplement, not replace, context samples.
- **FR-015**: It MUST allow explicit phoneme input, pronunciation lexicons and prosody controls where
  supported by the provider; capability limitations MUST be recorded. Intended phonetic targets
  cannot be treated as proof of actual pronunciation.
- **FR-016**: It MUST support distinct voices and accents (including Indian English where
  supported), vocal ranges, rates, pitch, stress and prosody, and bounded augmentations for gain,
  timing, noise, reverberation, microphone filtering and sample rate. Record noise types, SNR and
  seeds; invalid/unintelligible or label-altering samples MUST be quarantined or marked invalid.
- **FR-017**: Every sample MUST carry stable ID, intended and normalized text, expected phoneme
  sequence where relevant, pronunciation variants, voice/speaker ID, provider/model/version,
  synthesis settings, source type, language/accent, augmentation lineage, audio parameters,
  checksums, licence/consent and split. Timings MUST distinguish provider estimates, automatic
  alignments and independently verified annotations.
- **FR-018**: It MUST support deterministic corpus planning, resumable execution, caching, bounded
  concurrency, retry/backoff, rate limits, cost/budget ceilings, duplicate/near-duplicate detection,
  quality validation and import/export. Nondeterministic providers MUST be reproducible using cached
  assets rather than claimed byte-identical regeneration; record seeds where supported.
- **FR-019**: It MUST support licensed or consented human audio with appropriate independent
  transcripts and phonetic annotations (e.g., applicable Speech Commands vocabulary, TIMIT where
  authorized, or consented recordings). Coverage of corpus vocabulary and dialects MUST be verified,
  not presumed.
- **FR-020**: It MUST keep synthesis credentials external to source code, enforce authorized voices
  and consent, prohibit unauthorized cloning or impersonation, and document data retention,
  deletion, licensing and privacy. Logs MUST avoid raw personal speech and transcripts by default.

#### Corpus isolation and scientific evaluation (Principle IV; Phases 1–6)

- **FR-021**: The system MUST define reference/training, development/validation and final test
  partitions before fitting or tuning. Source recordings, speakers/base voices and augmentation
  families MUST NOT cross incompatible partitions; the intentional Phase 2 same-speaker experiment
  permits speaker overlap only, not recording/family overlap.
- **FR-022**: It MUST check near-duplicate audio and paraphrase/template leakage. Shared word targets
  are intentional in closed-vocabulary tasks; held-out sentence texts and template families are
  mandatory in sentence tests. Provider-held-out and text-held-out experiments MUST be distinct and
  labelled.
- **FR-023**: It MUST freeze and hash test manifests; prevent final test results from tuning
  thresholds; detect compromised tests, preserve historical results and require a replacement
  held-out set.
- **FR-024**: It MUST maintain versioned independent ground truth. A qualified reviewer or trusted
  annotated source MUST audit a stratified sample of phonetic labels and pronunciation variants;
  prompts and aligner estimates cannot substitute for ground truth.
- **FR-025**: It MUST compare PXR to appropriate baselines per phase, including raw waveform and
  full-precision log-Mel for word recognition, and feature-based phoneme/sequence recognition for
  later phases; MFCC may be an additional comparator. Use matched partitions, preprocessing,
  allowable resources, algorithm settings and scoring where applicable; ablate quantization,
  encoding, matching algorithm and indexing differences.
- **FR-026**: It MUST separately report seen-voice, unseen-voice, unseen-provider synthetic and human
  regimes as applicable. Synthetic success is not real-speech proof; absent licensed or consented
  evidence MUST block mandatory human gates.
- **FR-027**: It MUST report negative findings, confusion matrices including rejection,
  counts/denominators, relevant rates, per-voice/accent outcomes, uncertainty intervals where
  meaningful (speaker-aware where feasible), small-sample limitations, latency, peak memory,
  corpus/index sizes and reproducible configuration.

#### Independent word recognition (Principles I, II, IV, VII; Phases 2–3)

- **FR-028**: The system MUST build, persist and query a versioned multi-template PXR dictionary for
  at least 50 declared words, including similar-sounding pairs and distinct unknown/non-speech
  tests. Templates MUST be derived from decoded PXR.
- **FR-029**: It MUST provide interchangeable transparent numerical/statistical matchers: constrained
  DTW, normalized distances, template matching and nearest-neighbour methods; probabilistic sequence
  models such as HMMs are permitted where justified. It MUST preserve alignment semantics for
  variable durations.
- **FR-030**: Each prediction MUST expose ranked candidates, raw and normalized matching scores,
  dictionary/model and algorithm versions, rejection reason if applicable and alignment information
  where supported. Uncalibrated scores MUST NOT be called probabilities.
- **FR-031**: It MUST fit rejection thresholds on validation data, explicitly handle
  silence/noise/OOV/low-confidence samples, and separately report unknown rejection and
  in-vocabulary false rejection. No forced matches.
- **FR-032**: It MUST support unseen-speaker evaluation, declared nuisance normalization,
  accent/rate/pitch/noise variation and efficient template indexing/search. Any approximate search
  effects MUST be evaluated and reported against appropriate baseline settings.
- **FR-033**: It MUST prohibit pretrained ASR, pretrained speech encoders, multimodal models, remote
  transcription services and external language models from generating primary outputs or concealed
  features. Such tools MAY be used only in isolated labelled benchmarks or offline annotation
  assistance, not as independent ground truth. PARE-trained models using PXR may be separate
  experiments after the classical baseline; they cannot replace that baseline or erase its results.
  AI synthesis MUST remain outside runtime inference.

#### Phonetic recognition (Principles II, III, IV, VII; Phase 4)

- **FR-034**: The system MUST distinguish phones, phonemes, graphemes, words and utterances, and
  support a versioned phonetic inventory, multiple pronunciations per word, stress,
  context-dependent templates/models and coarticulation.
- **FR-035**: It MUST support both given-boundary classification and boundary-free phoneme sequence
  recognition, including boundary estimation, silence, unknown tokens, insertion, substitution,
  deletion, duration constraints and ranked hypotheses. Boundary-free tests MUST NOT use oracle
  boundaries.
- **FR-036**: It MUST measure per-phone confusion, macro recall, PER, matched boundary deviations and
  unmatched boundaries, and evaluate held-out novel word forms from unseen speakers. An invariant
  single image per phone is not assumed.

#### Continuous speech (Principles II, IV, VII; Phase 5)

- **FR-037**: The system MUST accept uninterrupted WAV or corresponding PXR and produce ordered word
  hypotheses through phonetic and lexical evidence. It MUST NOT require known word boundaries or
  reference transcripts, or assume all words are separated by silence.
- **FR-038**: It MUST maintain a versioned pronunciation lexicon of at least 500 common entries,
  including alternative pronunciations and explicit unknown handling. The initial domain is everyday
  greetings, family messages, descriptions, simple questions and statements.
- **FR-039**: It MUST decode variable-duration sequences with segmentation uncertainty,
  coarticulation, contractions, multiple sentences, pauses and previously unenrolled word forms.
  Transparent sequence decoding such as Viterbi or beam search is permissible. Local statistical
  language priors are optional; acoustic and language scores MUST remain separable.
- **FR-040**: It MUST emit raw word/phone hypotheses and alignment or timing information where
  supported, ranked alternatives and uncertainty/unknown outcomes; evaluate WER, CER, PER, exact
  sentence match, novel-word and out-of-domain outcomes and unknown detection. Silence/non-speech
  MUST NOT yield invented text.
- **FR-041**: It MUST enforce explicit long-input limits and measure p95 real-time factor on the
  pinned reference CPU, excluding and separately reporting one-time initialization.

#### Linguistic reconstruction (Principles II, IV, VII; Phase 6)

- **FR-042**: The system MUST implement an explainable local linguistic baseline using candidate
  lattices, lexicons, grammar rules and statistical context models. It MUST support contextual
  homophones, contractions, punctuation and capitalization; no ground truth or external ASR outputs
  may be accessed at inference.
- **FR-043**: It MUST protect proper names, amounts, numbers, dates, negation and speaker intent. It
  MUST NOT silently invent facts or reverse meaning. Ambiguous or out-of-domain content MUST be
  flagged or marked unsupported.
- **FR-044**: It MUST expose raw and corrected transcription, uncertainty spans, alternatives and
  reversible correction traces; trace each change to declared acoustic/linguistic evidence or rule.
  No silent external language-model rewriting.
- **FR-045**: It MUST measure paired raw/corrected WER, contextual homophone accuracy, punctuation
  F1, capitalization accuracy, critical-span preservation and unresolved ambiguity detection;
  automated metrics MUST be supplemented by stratified human semantic review.

#### Library, CLI and configuration (Principle VI; all phases)

- **FR-046**: The system MUST provide a reusable Python library and research CLI with independently
  testable WAV normalization, acoustic extraction, codec adapter, TTS/corpus orchestration,
  registry/split, dictionary/index, word matching, phoneme recognition, sequence decoding,
  lexicon/language, evaluation/reporting and public adapters. Core algorithms MUST be independent of
  provider, storage and UI details.
- **FR-047**: Configuration MUST control audio settings, language/inventory, vocabulary, dictionary
  versions, algorithms, thresholds, test partitions, providers, quotas and benchmark environments.
  No hard-coded credentials, absolute paths or hidden experimental settings.
- **FR-048**: Runtime recognition MUST be local/offline; network synthesis, dataset downloads and
  external benchmarks MUST be separate and disabled by default in offline testing. No mandatory
  UI/cloud infrastructure; future mobile/desktop/service consumers MUST NOT be coupled to PenPal.
- **FR-049**: The project MUST use Python with NumPy/SciPy and suitable audio/DSP libraries, pinned
  dependencies and a declared repeatable execution environment. FastAPI and Angular are not
  mandatory; if separately selected, they MUST remain adapters and have contract tests.

#### Automated verification, reporting and governance (Principles I–VII; all phases)

- **FR-050**: Each feature MUST define machine-verifiable tests before implementation; bug fixes MUST
  add reproducing tests; development follows red/green/refactor. Expected results MUST be based on
  independent fixtures, reference algorithms or documented mathematics, not copied from code under
  test.
- **FR-051**: The system MUST supply unit, property-based, golden-vector, codec compatibility,
  integration, contract, end-to-end, data-integrity, adversarial-input, performance and regression
  suites. AI-generated audio MUST be versioned fixtures and used in scheduled corpus-expansion
  workloads with assertions.
- **FR-052**: Unit/property suites MUST cover malformed/truncated WAV/PXR, empty input, silence,
  clipping, stereo, unsupported encodings, arbitrary sample rates, NaN/Inf, FFT/STFT invariants,
  quantization boundaries, dimensions, timing, applicable distance symmetry, DTW boundaries and
  edit-distance accounting. Codec suites MUST include random matrices, approved golden fixtures and
  corruption checks where supported.
- **FR-053**: Integration suites MUST verify WAV→PXR→prediction, corpus generation/validation,
  dictionary/index build, held-out recognition, API/CLI contracts, persistence, cancellation and
  provider-failure recovery. Instrumentation MUST demonstrate that prohibited ASR and alternate
  feature paths cannot produce primary predictions.
- **FR-054**: Every pull request MUST execute linting, type checks, dependency/security scanning,
  unit tests and cached end-to-end smoke tests; required tests and documentation/lineage updates are
  mandatory. Scheduled or explicitly triggered jobs MUST execute full frozen benchmarks, robustness
  suites and controlled budget-limited TTS generation. Flakiness MUST be investigated, not
  permanently waived.
- **FR-055**: Every phase gate MUST execute using a repeatable clean-environment command, emit JSON
  and readable Markdown or HTML, return nonzero on mandatory failure or blockage, and distinguish
  PASS/FAIL/BLOCKED. All prior mandatory gates MUST remain green for formal progression.
- **FR-056**: Core recognition, PXR integration and evaluation MUST achieve at least 90% line and 85%
  branch coverage; overall first-party line coverage MUST be at least 85%. Generated and third-party
  code excluded. All deterministic tests MUST pass; assertions may not be weakened to achieve
  coverage.
- **FR-057**: Performance benchmarks MUST pin CPU configuration, thread count, data/split hashes,
  seeds and software environment; report p50/p95 latency, real-time factor, peak RAM and storage.
  Accepted latency or peak memory regressions exceeding 10% MUST be explained and approved with
  evidence, not silently passed.
- **FR-058**: Each phase report MUST include frozen dataset manifest/hashes, revision,
  configuration, test counts and denominators, applicable uncertainty estimates, CPU and resource
  measurements, baseline/ablation results, weaknesses, failures, gate status and
  requirement/test/evidence links. Plots MUST derive from recorded data; disadvantages MUST NOT be
  suppressed.
- **FR-059**: Gate configurations and manifests MUST be versioned and protected against ad hoc
  changes, reviewed in pull requests and linked to release records. Accepted evidence MUST be
  preserved. A failed gate requires investigation; lowering a threshold or changing eligible
  populations requires an explicit versioned governance decision, owner approval and fresh
  evaluation.
- **FR-060**: Before each phase is formally complete, the project owner MUST approve recorded
  evidence; a coding agent MUST NOT self-certify. Constitution checks are mandatory at
  specification, plan, tasks, implementation and release boundaries. Earlier gates MUST remain
  green, and no downstream integration readiness may be claimed without applicable real-speech
  gates.

### Non-Functional Requirements

| ID | Quality attribute | Required behavior / verification |
|----|-------------------|----------------------------------|
| **NFR-001** | Offline operability | Conversion, recognition, reconstruction and cached test runs execute without internet; synthesis/network clients are separate. Test with network disabled. |
| **NFR-002** | Reproducibility | Pinned environment, versioned configuration, manifests, seeds where supported, artifact checksums, cached nondeterministic outputs; same-environment deterministic conversion hashes and declared cross-platform tolerance. |
| **NFR-003** | Explainability | Ranked outputs, score provenance, alignment where supported, rejection reasons, separated acoustic/language scores and reversible corrections. |
| **NFR-004** | Reliability and recovery | Valid persisted artifacts survive cancellation and provider failure; incomplete/invalid artifacts cannot contaminate corpus or acceptance reports. |
| **NFR-005** | Resource safety | Enforce configured size, duration, dimensions, memory and provider budgets before costly work; structured errors without uncontrolled retry or allocation. |
| **NFR-006** | Privacy/security | Authorized voice use, protected human speech and transcripts, external secrets, minimal logging, documented retention/deletion and dependency scans. |
| **NFR-007** | Extensibility | Independently replaceable algorithms, codecs through approved adapter, TTS providers, languages, inventories, storage and future interfaces. |
| **NFR-008** | Performance | Phase 5 p95 real-time factor ≤1.0 under defined conditions; all phases report resource metrics and control >10% accepted benchmark regressions. |
| **NFR-009** | Scientific validity | Partition isolation, independent ground truth, fair baselines, frozen tests, human validation and truthful limitations are release conditions. |
| **NFR-010** | Maintainability | Python, pinned dependencies, documented public contracts, automated test coverage and requirement-to-evidence traceability. |

### Key Entities *(include if feature involves data)*

These are logical contracts, not mandated storage schemas. Actual Python types and formats are
established during planning without altering the approved PXR format.

| Entity | Responsibilities and key attributes |
|--------|-------------------------------------|
| **AudioRecording** | Stable ID, source, WAV checksum, encoding, sample rate, channels, duration, quality status, consent/licence and retention. |
| **NormalizedAudio** | Source link, normalized PCM, resampling/channel/gain/padding rules and duration. |
| **AcousticFeatureConfig** | Version, STFT/window/FFT/hop, Mel bands/range, log floor, scaling, orientation and quantization mapping. |
| **AcousticMatrix** | Float or decoded pixel matrix, shape, frequency/time axes, mapping and timing metadata; representation kind is explicit. |
| **PXRArtifact** | Approved codec version, encoded file/hash, associated metadata/hash, original sample lineage, quantization statistics. |
| **VoiceProfile** | Stable base-voice identity, provider/model/version, language/accent, supported phonetic and prosody controls, rights. |
| **GenerationManifest / Run** | Versioned targets, voice assignments, planned contexts, controls, seeds, quotas, progress, errors, cache and generation provenance. |
| **CorpusSample** | Recording, expected/normalized text, phone targets/variants, voice, source type, synthesis settings, augmentation family, split, rights, checksums and quality disposition. |
| **PhonemeInventory / Pronunciation** | Versioned phone and phoneme mappings, language/dialect, IPA/normalized labels, variants, stress and phonetic contexts. |
| **Annotation** | Ground truth, labelled spans, timing boundaries, provenance class, reviewer/source, audit status and uncertainty. |
| **CorpusSplit / FrozenManifest** | Reference/validation/test roles, eligible samples, identity/family constraints, hashes and leakage audit. |
| **AcousticDictionary / Index** | Vocabulary, PXR template references, model/algorithm version, feature config, split provenance, index configuration and checksum. |
| **RejectionPolicy** | Validation-derived thresholds, score meaning, calibration evidence if applicable, unknown/silence rules and version. |
| **Prediction / Candidate** | Ranked alternatives, word/phone units, raw/normalized scores, timing/alignment, version, status and rejection reason. |
| **SequenceHypothesis / Lattice** | Ordered units, durations, segmentation alternatives, separate acoustic and linguistic scores, unknown/silence tokens. |
| **LinguisticResources** | Versioned lexicon, pronunciation variants, grammar rules, local context model, training/split lineage and supported domain. |
| **Transcription / CorrectionTrace** | Raw and reconstructed text, uncertainty spans, alternatives, reversible edits, evidence and protected critical spans. |
| **BenchmarkDefinition / Run** | Regime, frozen input manifest, settings, baselines, metrics/scoring, revision, environment, seeds and results. |
| **PhaseGate / EvidenceReport** | Applicable requirements, assertions, thresholds, observed values, denominators, failures, PASS/FAIL/BLOCKED, artifacts and owner approval record. |

### Public Capability Contracts

The library and CLI MUST expose the following operations as their respective phases are introduced.
Names below describe behavior and are not a mandate for exact command syntax or Python signatures.
Every operation MUST expose documented inputs, outputs, configuration versions and failure modes;
machine-readable output MUST be available for automation.

| Operation | Input → output |
|-----------|----------------|
| Validate / convert / batch convert | WAV + config → PXR, provenance, quality and feature artifacts or explicit failure |
| Decode / inspect / visualize | PXR + required metadata → decoded matrix, dimensions, time mapping, numerical or visual report |
| Plan / generate / resume corpus | Manifest + provider configuration + limits → planned/generated/cached/quarantined samples and status |
| Import / audit / freeze corpus | Licensed assets and labels + split policy → validated registry, partition manifests and leakage audit |
| Build / inspect dictionary | Reference manifest + algorithm/feature configuration → versioned dictionary/index |
| Recognize word / phonemes | Canonical PXR + accepted resources → ranked hypotheses, alignment if supported, uncertainty/rejection |
| Transcribe | WAV via canonical conversion or PXR + resources → raw sequence/transcript and trace |
| Reconstruct text | Raw hypotheses/lattice + local linguistic resources → corrected text, alternatives and reversible changes |
| Benchmark / gate / report | Frozen manifest + evaluation config → metrics, comparative evidence, exit status and report |

### Automated Testing & Evaluation Requirements

#### Test organization and minimum coverage

Tests SHALL be identified by phase, requirement ID and suite type. Test fixtures MUST record source,
independent expected result, version, provenance and applicable tolerances. The following is the
minimum test matrix; the full quantitative gates are listed under Success Criteria.

| Suite | Mandatory test coverage | Typical phase |
|-------|-------------------------|---------------|
| Unit / property | WAV validation and conversion; numerical finite checks; spectral properties; mapping boundaries; timing; distance symmetry where applicable; DTW path boundaries; edit-distance accounting | 1–6 |
| Golden vectors | Independent tones, sweeps, impulses, silence, frequency mixtures; trusted codec fixtures; manually verified small distance/edit examples | 1–6 |
| Codec conformance | ≥1,000 randomized valid matrices, exact pixel and associated metadata recovery, supported corruption tests, round-trip timing and dimensions | 1 onward |
| Corpus provider contract | Provider capability negotiation, labelled samples, cached/offline replay, timeout/retry, quota, cancellation, resume, no secret leakage | 1–6 |
| Corpus integrity | Audio/hash/near-duplicate checks, stable voice identity, augmentation lineage, split isolation, phonetic provenance, text/template leakage, rights checks | 1–6 |
| Integration / E2E | WAV→PXR→recognition, index build/query, persistence, CLI/library contracts, no hidden feature path, offline execution, failure recovery | 1–6 |
| Acoustic recognition | Isolated words, confusion pairs, unknowns, noise, seen/unseen voices and providers; given-boundary and boundary-free phones | 2–4 |
| Continuous speech | No oracle inputs, coarticulation, contractions, novel words, sentence/text holdouts, long/multi-sentence inputs, silence and unknowns | 5 |
| Linguistic fidelity | Homophones, punctuation/capitalization, names/numbers/dates/negation, ambiguity, reversibility, unsupported additions and critical fact reversals | 6 |
| Adversarial / robustness | Corrupt files, excessive resource requests, clipping, reverberation, filtering, sample rate, 10 dB SNR, OOV and non-speech | 1–6 |
| Performance / regression | Repeated reproducible benchmark; p50/p95, peak RAM, storage, real-time factor; prior gates retained; regressions compared against accepted artifacts | 1–6 |

#### Automation workflows

- **PR checks**: lint, static type checks, dependency/security checks, required deterministic tests,
  coverage gates and a versioned cached E2E smoke corpus; changes to gate definitions or manifest
  hashes reviewed. No network or paid synthesis required for routine tests.
- **Scheduled/explicit research runs**: frozen benchmarks, robustness suites, controlled synthesis
  and corpus expansion, duplicate/leakage checks and recorded costs. Newly generated material cannot
  silently alter the frozen evaluation set.
- **Phase-release runs**: clean pinned environment; all current and earlier applicable mandatory
  gates; independently audited annotations and required human evidence; archived JSON and
  Markdown/HTML reports; explicit owner decision.
  - Missing evidence returns nonzero with **BLOCKED** status.
  - Actual threshold or required-test failure returns nonzero with **FAIL** status.
  - An optional unavailable unseen-provider experiment is explicitly BLOCKED for that claim and
    cannot imply generalization; mandatory human gates remain mandatory.

Use of a synthetic dataset for rapid iteration is encouraged, but no human gate may be substituted
by TTS. No test-set tuning, fabricated metrics or assertions weakened to turn a failed gate green.

#### Metric definitions and scoring contract

| Metric | Definition / constraint |
|--------|-------------------------|
| Top-1 / top-3 | Correct class among first one / first three accepted candidates divided by all eligible in-vocabulary items; rejected in-vocabulary items are errors. |
| Unknown rejection | Rejected unknown items / all unknown items. |
| False rejection | Rejected in-vocabulary items / all in-vocabulary items. |
| Macro recall | Unweighted mean of recall across declared phoneme classes, with required class coverage verified. |
| WER / PER / CER | (Substitutions + deletions + insertions) / reference word, phone or character count respectively. Values can exceed 100%; zero-reference silence/non-speech is assessed separately. |
| Boundary deviation | Median absolute timing error on correctly matched boundaries; unmatched boundaries separately reported. |
| Punctuation F1 | Declared aligned scoring scheme and averaging, frozen before evaluation. |
| Capitalization | Correctly capitalized aligned units / eligible reference units under declared scheme. |
| Critical span preservation | Normalized exact preservation of annotated critical spans / eligible spans. |
| Relative WER reduction | (Raw WER − corrected WER) / raw WER for positive raw WER; no-degradation rule applies when raw WER ≤5%. |
| Real-time factor | Inference elapsed time / audio duration, with initialization excluded for Phase 5 gate and reported separately. |
| Quantization error | Absolute difference between normalized in-range intensity and decoded normalized nearest-integer 8-bit value; clipped values excluded from bound and counted separately. |

Freeze tokenization, text normalization, punctuation exclusions, alternative-reference rules and
phonetic mappings across comparable experiments. Declare averaging and eligible denominators before
testing. Report precision/recall, confusion matrices (including rejection), exact sentence match,
subgroup breakdowns and appropriate confidence intervals with repeated speaker observations
accounted for where feasible.

## Success Criteria *(mandatory)*

### Measurable Outcomes

All numeric targets below come from the supplied constitution. They are **minimum research
acceptance targets, not measured results or guarantees**. Formal evaluation uses frozen manifests
and declared eligible populations. Every applicable mandatory condition must pass; missing required
evidence is BLOCKED. A gate passing does not imply PXR outperforms its baselines. All phases also
require their applicable common gates SC-070–SC-076 and previous-phase approvals.

#### Phase 1 — WAV-to-PXR Acoustic Representation

**Entry**: Resolve the existing PXR codec integration contract before claiming compatibility;
establish independent signal and codec fixtures, test harness and initial TTS provider/cached
fixture workflow.

- **SC-101**: 100% exact pixel and associated metadata round-trip across ≥1,000 randomized valid
  matrices and approved codec golden fixtures.
- **SC-102**: 100% successful conversion of declared valid WAV fixtures; rejection of all declared
  malformed and oversized inputs.
- **SC-103**: Known tone localization within the expected STFT bin tolerance on unambiguous test
  tones.
- **SC-104**: Correct dimensions and time mapping for all fixtures; decoded numerical matrix
  reconstructible without original WAV.
- **SC-105**: Deterministic repeated output hashes in the pinned environment; cross-platform
  numerical tests use declared tolerances.
- **SC-106**: In-range normalized nearest-integer 8-bit intensity absolute error ≤0.5/255 within
  documented numerical tolerance. Count clipped values separately.
- **SC-107**: Report quantization error, saturation, float vs PXR sizes, compression and speed; pass
  corpus-generation smoke run and codec/pipeline integration suites.

**Minimum evidence**: Independent tones, sweeps, impulses, silence, mixed-frequency fixtures;
generated speech from multiple voices; approved codec golden fixtures; randomized matrix suite;
reference spectral comparison; full conversion end-to-end tests; recorded mapping, provenance,
configuration and resource report.

**Exit deliverable**: Offline Python conversion/reconstruction library and CLI, compatible PXR
adapter, batch conversion, visualization, initial corpus factory and acceptance automation. It need
not perform word recognition yet.

#### Phase 2 — Single-Speaker Isolated Word Recognition

**Entry**: Phase 1 approved; independent reference/validation/test recordings for enrolled voices;
declared 50-word vocabulary, confusable pairs, OOV and non-speech sets. Thresholds fitted on
validation only.

- **SC-201**: Top-1 accuracy ≥95% on held-out synthetic recordings of enrolled voices and ≥95% on
  held-out human recordings of enrolled speakers, reported independently.
- **SC-202**: Top-3 accuracy ≥98%.
- **SC-203**: Unknown rejection ≥90% and in-vocabulary false rejection ≤5% on the declared open-set
  test.
- **SC-204**: No crash on silence or non-speech; moderate-noise accuracy measured and reported.
- **SC-205**: Test outputs include ranked candidates, dictionary versions and rejection behavior;
  offline end-to-end and dictionary reproducibility tests pass.

**Minimum evidence**: ≥5 enrolled synthetic voices and ≥3 consented/licensed human speakers, each
with ≥3 independent held-out utterances per vocabulary item; ≥200 OOV/non-speech trials per source
category (synthetic and human/real-noise); distinct validation data. The complete initial corpus
target remains 5,000 candidate reference recordings under FR-012, not a substitute for the separate
gate minimum.

**Required report**: Word confusion matrices, per-speaker scores, DTW alignment examples, rejection
trade-off, matched waveform vs float vs PXR comparison, dictionary reproducibility and offline E2E
results.

#### Phase 3 — Multiple-Speaker and Unseen-Voice Word Recognition

**Entry**: Phase 2 approved; full speaker-disjoint corpus, held-out voices and human speakers, fixed
noise and clean regimes, declared provider-held-out experiment.

- **SC-301**: Top-1 accuracy ≥90% on unseen synthetic voices.
- **SC-302**: Top-1 accuracy ≥85% on clean unseen human speech.
- **SC-303**: Top-1 accuracy ≥75% on unseen human speech at controlled moderate noise (10 dB SNR
  with documented noise types).
- **SC-304**: Unknown rejection ≥90% and false rejection ≤10% in clean tests.
- **SC-305**: Report top-3 and subgroup errors; any subgroup with ≥100 items and <65% clean accuracy
  requires documented analysis and remediation or formally approved scope restriction.
- **SC-306**: Separate unseen-provider performance report where a second independent synthesis
  engine is available; otherwise that test is BLOCKED and no provider-generalization claim is
  allowed.

**Minimum evidence**: ≥30 synthetic voices across the corpus including ≥5 held-out voice
identities; ≥10 held-out human speakers with ≥2 independent test recordings per word per test
speaker; ≥200 unknown trials per clean source category. Report unseen-provider evaluation
separately. Second independent synthesis engine required for provider-generalization claim, not a
substitute for human testing.

**Required report**: Speaker-disjoint manifests, leakage audit, robustness report, subgroup results,
rejection metrics, index performance, matched baselines and ablations, frozen regression suite.

#### Phase 4 — Phoneme and Acoustic Component Recognition

**Entry**: Phase 3 approved; versioned declared English phone inventory, validated mappings and
context coverage, independently audited label provenance.

- **SC-401**: 100% of declared phoneme classes represented in reference and applicable test
  manifests.
- **SC-402**: Given-boundary isolated/context-labelled phoneme classification macro recall ≥85% on
  held-out synthetic voices and ≥75% on held-out human samples.
- **SC-403**: Boundary-free sequence PER ≤20% synthetic and ≤25% human; no oracle test boundaries.
- **SC-404**: Report per-phone confusion and insertion/deletion/substitution counts, and errors
  against trusted boundaries; target median absolute deviation ≤30 ms for correctly matched
  boundaries. Report unmatched boundaries separately.
- **SC-405**: Independent phonetic label-quality audit passes; novel-word-form phoneme tests and
  float-feature baseline comparisons reported.

**Minimum evidence**: ≥100 verified or quality-screened reference instances per declared phone
across ≥10 voices and ≥3 contexts where linguistically possible; ≥20 held-out labelled
classification instances per phone in each source category; ≥2,000 reference phonemes in each
sequence test category; unseen speakers and held-out word forms for novel-word experiment. Document
phonotactically impossible contexts.

**Required report**: Coverage matrix, label and alignment provenance audit, minimal-pair results,
PER, held-out novel-word phoneme tests, matched float-feature baseline.

#### Phase 5 — Continuous Speech and Sentence Recognition

**Entry**: Phase 4 approved; versioned correspondence-domain pronunciation lexicon of ≥500 common
word entries plus explicit unknown handling; frozen sentence texts and template families; held-out
speaker data; reference CPU/configuration declared before testing.

- **SC-501**: WER ≤20% on held-out synthetic sentences and ≤25% on clean held-out human sentences
  within the declared domain.
- **SC-502**: WER ≤35% on the human controlled 10 dB SNR robustness set.
- **SC-503**: ≥90% rejection of silence/non-speech trials with no invented transcript.
- **SC-504**: Report WER separately for previously unseen word forms and out-of-domain speech,
  unknown-word detection, PER and exact sentence match.
- **SC-505**: p95 real-time factor ≤1.0 on the declared reference CPU and frozen sentence benchmark,
  excluding one-time initialization; report initialization separately.
- **SC-506**: End-to-end decoding works without supplied reference transcripts or oracle word/phone
  boundaries; report WER/CER breakdown, decoding traces, performance and comparative evidence.

**Minimum evidence**: ≥1,000 distinct held-out synthetic sentences; ≥300 held-out human utterances
from ≥10 unseen human speakers containing ≥2,000 reference human words; separate ≥100-sentence
novel-word test; ≥200 silence/non-speech trials; held-out texts and template families. Include
multi-sentence utterances and pauses and explicitly declare long-input resource limits.

**Required report**: No-oracle end-to-end tests, WER/CER breakdown, decoding traces,
robustness/latency, comparable sequence baseline and failure analysis.

#### Phase 6 — Linguistic Comprehension and Faithful Text Reconstruction

**Entry**: Phase 5 approved; same raw hypotheses retained for paired comparison; independently
labelled homophone, punctuation, capitalization, critical-span and ambiguity benchmarks; no
reference transcript or external ASR access in correction.

- **SC-601**: Corrected WER ≤15% on clean in-domain held-out human speech and ≤12% on synthetic
  speech.
- **SC-602**: Paired relative WER reduction ≥10% from the same Phase 5 raw hypotheses unless raw WER
  ≤5%; then no degradation is permitted.
- **SC-603**: Contextual homophone resolution ≥90% on independently labelled unambiguous cases.
- **SC-604**: Punctuation F1 ≥85% and capitalization accuracy ≥95% on declared benchmark.
- **SC-605**: Normalized exact preservation of annotated critical spans (names, numbers, dates,
  negation) ≥95% across E2E benchmark.
- **SC-606**: Zero unflagged unsupported additions or reversals of critical facts in frozen
  ≥200-utterance challenge set audited against recording and reference.
- **SC-607**: Detection/flagging of annotated unresolved ambiguities ≥90%.
- **SC-608**: 100% of corrections traceable and reversible.
- **SC-609**: No unflagged fabricated text on silence; stratified human semantic review supplements
  automated assertions.

**Minimum evidence**: ≥300 held-out human utterances and ≥1,000 held-out synthetic utterances from
disjoint speakers and sentence/template families; ≥200 contextual homophone cases; ≥200
critical-span cases with balanced categories; ≥100 intentionally ambiguous cases. Benchmark must
include novel combinations and avoid training/test text leakage. A critical-facts challenge set of
≥200 utterances is required as specified in SC-606; overlap between test categories must be
declared, not used to inflate denominators.

**Required report**: Paired raw/corrected WER; punctuation/capitalization; homophone, critical-span
and ambiguity metrics; human semantic audit; reversible correction trace; full six-phase regression
run. These finite benchmarks do not guarantee error-free production correspondence.

#### Common acceptance gates (applicable to every phase)

- **SC-070**: All required deterministic tests pass; core recognition, codec integration and
  evaluation line coverage ≥90% and branch coverage ≥85%; first-party project line coverage ≥85%,
  excluding generated/third-party code. Apply to modules delivered by the phase.
- **SC-071**: Primary inference uses decoded PXR only, operates offline, and cannot invoke
  external/pretrained ASR or concealed alternate features; TTS and separate benchmarks cannot
  generate primary results.
- **SC-072**: Declared datasets, rights, independent annotations, split isolation, hashes,
  duplicate/near-duplicate audits and frozen test manifests meet applicable requirements; any
  required absent evidence is BLOCKED.
- **SC-073**: Appropriate baseline and ablation comparisons include quantization,
  storage/compression and runtime trade-offs; report unfavorable results and all applicable regimes.
- **SC-074**: Pinned CPU, thread count, corpus and software configuration; p50/p95 latency,
  real-time factor, peak RAM and storage reported. >10% regression in accepted latency or peak
  memory requires documented explanation and approval.
- **SC-075**: Repeatable gate command emits JSON and Markdown/HTML with metrics, denominators, test
  counts, applicable uncertainty, environment, versions, manifests, baseline data, failures,
  explicit status and nonzero exit on mandatory failure/blockage.
- **SC-076**: Required PR/CI checks pass, current and prior mandatory gates remain green, release
  evidence is linked to requirements and tests, and project owner explicitly approves formal phase
  completion.

### Constitutional Traceability

| Principle | Requirements | Primary verification / acceptance |
|-----------|--------------|-----------------------------------|
| I. PXR-First Acoustic Representation | FR-001–010, 028, 033, 053 | SC-101–107, 071, 073; codec fixtures, input-path instrumentation, exact pixel round-trip and quantization tests |
| II. Independent, Explainable Recognition | FR-028–044, 048, 053 | SC-201–205, 301–306, 401–405, 501–506, 601–609, 071; ranked outputs, no-ASR tests and separated scores |
| III. AI-Driven Acoustic Corpus Factory | FR-011–020, 051, 054 | SC-107 and phase-specific corpus minima, SC-072; provider, corpus, phoneme coverage and provenance tests |
| IV. Scientific Validity, Corpus Isolation and Human-Speech Validation | FR-019, 021–027, 031–032, 036, 040, 045, 058–060 | SC-201–609 applicable human and synthetic gates, SC-072–076; frozen benchmarks, audits and fair controls |
| V. Test-First Engineering and Automation | FR-050–060 | SC-070–076 and every phase gate; red/green/refactor, coverage, PR, scheduled and clean-environment acceptance workflows |
| VI. Modular, Extensible, Offline-First Architecture | FR-001–002, 018–020, 046–049 | SC-102, 105, 205, 071, 074–075; CLI/library contracts, offline and resource safety tests |
| VII. Phonetic and Linguistic Fidelity | FR-013–017, 034–045 | SC-401–405, 501–506, 601–609; novel-word, no-oracle, semantic fidelity and correction audit |

Every later `plan.md`, `tasks.md`, test manifest and release record SHALL reference the applicable
FR/NFR/SC identifiers. Coverage matrices MUST link actual test cases and generated evidence to these
requirements. Traceability is not satisfied by listing IDs without passing evidence.

## Assumptions

### Assumptions, Dependencies and Open Inputs

- **Existing PXR codec**: The approved PXR specification, codec implementation or authoritative
  integration interface and golden fixtures were not included with the supplied constitution. They
  are mandatory inputs for Phase 1 compatibility. Obtain them before implementing the final adapter
  or declaring a passing codec gate. Do not devise a substitute file schema or falsely claim
  conformance. Work on independent DSP, tests and corpus interfaces may proceed using explicitly
  labelled temporary test doubles.
- **Initial language/domain**: English, with a declared inventory and versioned dialect mapping; the
  Phase 5/6 correspondence domain is limited to the constitution's everyday messages. Exact word
  list, phone mapping and domain corpus texts are planning/configuration decisions to freeze prior
  to evaluation; no expansion of the constitutional accuracy population is implied.
- **Synthesis providers**: No particular commercial/local AI voice provider was mandated. Select
  licensed providers, verify their actual voice/phoneme/prosody capabilities and budget constraints
  during planning. The initial factory should support the local and optional cloud contracts; the
  second-engine comparison is conditional on availability as specified. Mock responses exercise
  provider contracts but do not count as generated-speech evidence.
- **Human evidence**: Public datasets must be checked for rights, actual coverage and annotations;
  missing word/phoneme/sentence material needs licensed or consented recordings. A human gate
  remains BLOCKED until its required evidence exists. Qualified reviewers or trusted annotated
  sources are dependencies for formal phonetic/semantic validation.
- **Reference CPU and numerical tolerances**: The constitution does not fix hardware, FFT size,
  window type, log-power bounds, padding, quantization floor, long-input limits, TTS budgets or
  specific operating system. Record and freeze these in the implementation plan/configuration before
  benchmark execution. No fabricated benchmark claims or default target changes.
- **Python environment**: Python is mandatory (project-owner requirement and Constitution Principle
  VI); exact supported version, dependency versions, test tooling and packaging choices belong to
  the technical plan and lockfile. NumPy/SciPy and appropriate audio/DSP libraries are the mandated
  baseline. Optional REST/dashboard work is excluded unless explicitly scoped separately.
- **Ratification**: The attached constitution is proposed v1.0.0, pending owner ratification. This
  specification does not ratify or modify it. All phase approvals and substantive scope/metric
  amendments remain owner decisions.

### Implementation Scope Boundaries for Spec Kit

This section defines incremental feature scope, not an implementation plan or task list. Future
feature names/branch numbers are proposed identifiers and may be adjusted without changing
requirements.

| Increment | Feature boundary | Required predecessor |
|-----------|------------------|----------------------|
| **001** — WAV-to-PXR and research foundations | FR-001–010; initial FR-011, 013–024; applicable library, configuration, CI, provenance, benchmark/reporting and safety requirements. Phase 1 signals, multi-voice smoke corpus, adapter and conversion evidence. | Codec contract resolved for conformance; owner-approved scope |
| **002** — Enrolled-speaker word recognition | Complete initial word corpus target and dictionary, DTW/classical matching, rejection, baseline comparison and independent enrolled-speaker tests. | Phase 1 approved |
| **003** — Speaker-independent recognition | Expanded corpus, independent identities/provider regime, human and noise tests, efficient search and subgroup analyses. | Phase 2 approved |
| **004** — Phoneme recognition | Inventory/context coverage, verified labels, given-boundary and boundary-free decoding, novel-word evaluation. | Phase 3 approved |
| **005** — Continuous speech | Pronunciation lexicon, sequence hypotheses, no-oracle sentence decoding, WER and resource benchmarks. | Phase 4 approved |
| **006** — Linguistic reconstruction | Local language layer, protected facts, ambiguity, correction trace, paired benchmarks and final regression. | Phase 5 approved |

The first `/speckit-plan` cycle SHALL cover increment 001 only, with shared interfaces designed for
later use. Corpus preparation and scaffolding may overlap where safe, but a later phase cannot be
certified ahead of earlier gates. Each subsequent feature SHALL preserve the master FR/SC
references, define failing acceptance tests before implementation, and deliver measurable reports
and owner approval. Do not execute a monolithic all-six-phase coding task.

### Source of Authority

PARE Constitution v1.0.0 (proposed), last amended 2026-12-05, installed at
`.specify/memory/constitution.md`. In any conflict, the constitution controls. No acceptance result
is asserted by this document. Project-level readiness items (owner ratification, PXR contract
acquisition, Phase 1 configuration freeze, evidence generation) are tracked in
`checklists/requirements.md`.
