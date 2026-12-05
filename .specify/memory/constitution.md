<!--
SYNC IMPACT REPORT (1.1.0, 2026-12-05)
=====================================
Version change: 1.0.0 (proposed) → 1.1.0 (ratified 2026-12-05)
Bump rationale: MINOR. Added the Governance "Delegation" clause (owner decisions may be delegated
to the coding agent; see docs/decisions/0002-owner-delegation.md). No principle, gate, threshold
or evaluation population changed. Ratified under that delegation by the owner's instruction.
Resolved TODOs: TODO(RATIFICATION_DATE).

PREVIOUS SYNC IMPACT REPORT (1.0.0)
===================================
Version change: (template, unversioned) → 1.0.0
Bump rationale: Initial adoption of a concrete constitution replacing the placeholder template.

Principles (template placeholders → defined):
  - [PRINCIPLE_1_NAME] → I. PXR-First Acoustic Representation (NON-NEGOTIABLE)
  - [PRINCIPLE_2_NAME] → II. Independent, Explainable Recognition
  - [PRINCIPLE_3_NAME] → III. AI-Driven Acoustic Corpus Factory
  - [PRINCIPLE_4_NAME] → IV. Scientific Validity, Corpus Isolation and Human-Speech Validation
  - [PRINCIPLE_5_NAME] → V. Test-First Engineering and Automation (NON-NEGOTIABLE)
  - (added)            → VI. Modular, Extensible, Offline-First Architecture
  - (added)            → VII. Phonetic and Linguistic Fidelity

Added sections:
  - Project Mission and Scope
  - Development Roadmap and Mandatory Phase Acceptance Gates (Phases 1–6)
  - Required Evaluation and Reporting Standards
  - Development Workflow and Quality Gates
  ([SECTION_2_NAME] / [SECTION_3_NAME] template slots replaced by the above)

Removed sections: none (template placeholders only)

Dependent templates (read the constitution at runtime; not modified by this command):
  - .specify/templates/plan-template.md      ⚠ verify "Constitution Check" gates cover Principles I–VII
  - .specify/templates/spec-template.md      ⚠ verify traceability of requirements to principles/phase gates
  - .specify/templates/tasks-template.md     ⚠ verify tests-first ordering is mandatory (Principle V)

Deferred TODOs:
  - TODO(RATIFICATION_DATE): Constitution is proposed; ratification is pending
    project-owner approval. Set the date when the owner approves.
-->

# PXR Acoustic Recognition Engine (PARE) Constitution

## Project Mission and Scope

PARE SHALL establish, through reproducible experimentation, whether speech can be converted into
written text using acoustic representations encoded in the existing PXR format and recognition
algorithms operating on those representations.

- PARE is an independent, reusable research engine intended to support applications including
  PenPal. Its purpose is to investigate recognition, not merely to integrate an existing
  speech-to-text product.
- The initial language SHALL be English, with an architecture permitting additional languages,
  phoneme inventories, accents and writing systems.
- The project SHALL encompass six sequential research phases:
  1. WAV-to-PXR conversion;
  2. single-speaker word recognition;
  3. speaker-independent word recognition;
  4. phoneme recognition;
  5. continuous speech recognition;
  6. linguistic comprehension/text reconstruction.
- PenPal integration, printing, messaging and mobile application development are **outside** this
  constitution's current delivery scope.
- The system SHALL distinguish preservation of PXR pixels from preservation of original audio
  information and from recognition accuracy. PXR is a representation, not intrinsically a
  recognition algorithm; benefits of the representation MUST be measured, not assumed.

## Core Principles

### I. PXR-First Acoustic Representation (NON-NEGOTIABLE)

**Canonical input and codec**

- The project's canonical experimental recognition input MUST be a PXR-encoded acoustic matrix
  derived from digital speech.
- The existing approved PXR specification and codec MUST be reused; no incompatible schema, colour
  encoding, compression or file extension may be introduced without formal amendment or an
  approved compatible extension.
- If that specification is unavailable, its integration contract MUST be resolved before claiming
  compatibility.

**Conversion pipeline**

- WAV audio SHALL be decoded, validated and normalized, transformed into a time-frequency
  representation using reproducible digital signal processing, quantized and serialized to PXR.
- Reference starting configuration: mono, 16 kHz, 16-bit PCM input, 25 ms analysis windows,
  10 ms frame hops, 80 Mel bands and a fixed documented log-power-to-grayscale mapping.
- Actual window, FFT, padding, frequency range, flooring, scaling, axis orientation and
  normalization rules MUST be recorded. Changes are versioned and evaluated against the reference.

**Matrix semantics**

- Frequency bands SHALL occupy one axis and time frames the other.
- Pixel intensity SHALL encode acoustic energy according to the declared mapping;
  presentation-only palettes MUST NOT be used as numerical features.
- For an RGB PXR codec, grayscale uses equal R, G and B values; if alpha is required it MUST have
  a documented fixed value.
- The original duration and frame timing MUST remain recoverable from associated metadata. Time
  resizing MUST NOT silently destroy duration or alignment information.

**Retention and provenance**

- Original WAV bytes (subject to retention policy), normalized PCM, floating-point acoustic
  features and the generated PXR matrix SHALL be retained or reproducibly reconstructible for
  experiments.
- Metadata SHALL record hashes, algorithm versions and parameters in a compatible metadata
  mechanism or sidecar.

**Recognition input integrity**

- Primary recognition MUST consume decoded PXR data, not a parallel hidden WAV or floating-point
  feature path. Alternative paths are permitted only as explicitly identified baselines.
- PXR serialization MUST round-trip every represented pixel exactly.
- Spectrogram conversion and quantization are explicitly lossy with respect to WAV; the system
  MUST NOT imply waveform reversibility or acoustic information preservation beyond measured
  results.

**Rationale**: The PoC must isolate the contribution of PXR and make the acoustic representation
inspectable, repeatable and scientifically defensible.

### II. Independent, Explainable Recognition

- Initial recognition SHALL use transparent numerical and statistical methods, including
  constrained Dynamic Time Warping (DTW), normalized distance measures, template matching,
  nearest-neighbour methods and, where justified, probabilistic sequence models such as HMMs.
- Algorithms SHALL be interchangeable behind well-defined interfaces.
- Reference matching SHALL operate on acoustic features decoded from PXR.
- Every prediction MUST expose its ranked candidates, raw and normalized matching scores,
  model/dictionary version, rejection reason if applicable and, where supported, alignment
  information.
- Similarity scores MUST NOT be presented as probabilities unless calibrated and independently
  tested.
- Unknown words, silence, noise and insufficient confidence MUST be rejected or explicitly marked
  uncertain; forced matches are prohibited.
- Pretrained ASR, speech encoders, general-purpose multimodal models and remote transcription
  services MUST NOT generate primary recognition outputs or concealed features. They MAY be used
  in separately labelled benchmarks or offline annotation assistance. Their outputs MUST NOT
  replace independent ground truth.
- AI-generated speech is permitted and required for dataset generation. It MUST remain isolated
  from inference.
- Models trained within PARE on PXR-derived input may be investigated as a separate, declared
  experiment after the classical baseline exists; they MUST NOT substitute for the mandatory
  baseline or retrospectively erase its results.
- No external language model may silently rewrite recognized speech; Phase 6 SHALL first
  establish an explainable local linguistic baseline.

**Rationale**: The experiment is about building and validating an acoustic engine, not disguising
an external recognizer behind a PXR conversion.

### III. AI-Driven Acoustic Corpus Factory

**Provider-neutral generation**

- A provider-neutral AI text-to-speech (TTS) and phoneme-synthesis subsystem MUST generate
  labelled WAV corpora automatically from versioned test manifests.
- It SHALL support local synthesis and optional cloud providers, with at least two independently
  implemented synthesis engines when available for formal evaluation.
- Credentials MUST be external to source code. Provider availability, voice rights, quotas and
  costs MUST be handled explicitly.

**Corpus targets**

- The initial isolated-word corpus SHALL target 50 English words, at least 10 distinct reference
  voices and 10 unique realizations per word per reference voice (5,000 candidate recordings),
  plus disjoint validation and test speakers.
- Repeated byte-identical or acoustically near-identical generations MUST NOT count as independent
  realizations. Variation may be produced by valid alternate contexts, pronunciation/prosody
  controls or explicitly labelled augmentation.
- The target SHALL expand to at least 30 distinct synthetic voices across the full multi-speaker
  corpus, with no fewer than five held-out synthetic voice identities and an independent human
  test cohort. Multiple settings of one base voice do not constitute multiple independent
  speakers.

**Phonetic coverage**

- The generator SHALL systematically cover vowels, consonants, diphthongs, voiced/unvoiced
  contrasts, plosives, fricatives, affricates, nasals, approximants, lexical stress, syllable
  positions and context-dependent allophones.
- The chosen English phoneme inventory, dialect-specific mappings and evaluation inventory MUST be
  versioned. An initial 39-phone normalized benchmark inventory is acceptable if differences from
  the broader supported IPA inventory are documented; no universal fixed count of English
  phonemes is assumed.
- Phoneme samples SHALL be generated in natural pronounceable contexts: CV, VC, CVC, minimal pairs,
  carrier phrases, consonant clusters and connected sentences. Bare phoneme recordings MAY
  supplement these samples, but MUST NOT replace context-dependent examples.
- Providers supporting explicit phonetic input, phoneme controls or pronunciation lexicons SHALL
  be preferred where useful. Requested phoneme strings are intended labels, not proof that the
  engine produced those sounds.

**Diversity and augmentation**

- Generated material SHALL include distinct voice identities, accents (including Indian English
  where supported), vocal ranges, rates, pitch, stress, prosody and recording conditions.
- Augmentation SHALL include bounded gain, timing changes, background noise, reverberation,
  microphone filtering and sample-rate changes. Noise SNR levels and seeds MUST be recorded.
- Augmentation MUST preserve the intended label or mark the sample invalid. Distorted or
  unintelligible generations MUST be quarantined.

**Sample metadata**

- Every sample MUST carry a stable ID, intended text, normalized text, expected phoneme sequence
  where relevant, pronunciation variants, speaker/voice ID, provider/model/version, prompt or
  synthesis settings, source type, language/accent, augmentation lineage, audio parameters,
  checksums, licence/consent metadata and split assignment.
- Phoneme timings MUST carry provenance and distinguish provider alignments, automatic estimates
  and human-verified labels. No inferred alignment may be represented as measured ground truth.

**Operational requirements**

- The subsystem SHALL support deterministic corpus planning, resumable generation, caching,
  bounded concurrency, retry/backoff, rate limiting, budget ceilings, duplicate detection, quality
  validation and export/import.
- Cached fixtures MUST allow routine tests without paid or network-dependent TTS calls.
- Seeds MUST be recorded where supported; nondeterministic providers SHALL be reproducible through
  cached generated assets rather than promises of byte-identical regeneration.

**Ethics and privacy**

- Voice generation MUST use appropriately licensed synthetic voices or consented voice models.
  Unauthorized impersonation and voice cloning are prohibited.
- Human speech and transcripts MUST be protected as personal data.

**Rationale**: Automated corpus creation accelerates experimentation, but quantity alone cannot
establish acoustic diversity, phonetic accuracy or real-world generalization.

### IV. Scientific Validity, Corpus Isolation and Human-Speech Validation

**Partitioning and leakage**

- Training/reference, development/validation and final test partitions MUST be defined before
  fitting or threshold tuning.
- The same source recording, speaker (except the intentional same-speaker Phase 2 experiment),
  synthetic base voice or augmentation family MUST NOT cross incompatible partitions.
- Near-duplicate audio and paraphrase/template leakage MUST be checked.
- Provider-held-out and text-held-out experiments SHALL be distinct, explicitly labelled evaluation
  regimes. Shared lexical targets are intentional in closed-vocabulary experiments; sentence test
  texts MUST be held out.

**Baselines and ablation**

- Every phase SHALL compare PXR against suitable non-PXR baselines: raw waveform matching and
  full-precision log-Mel matching for word recognition; feature-based phoneme/sequence recognition
  for later phases. MFCC or alternative features MAY provide additional controls.
- Comparisons MUST use the same partitions, allowable resources, preprocessing, algorithm settings
  and scoring rules where applicable.
- Differences due to quantization, encoding, algorithm or indexing MUST be isolated by ablation.

**Evaluation regimes**

- Evaluation MUST separately report seen-voice synthetic, unseen-voice synthetic, unseen-provider
  synthetic, and human-speech results as applicable.
- Synthetic success is an acceleration milestone only; it MUST NOT be described as proof of
  human-speech performance. Formal completion of recognition Phases 2–6 requires the human
  evidence specified in the phase gates.

**Human corpora**

- Human corpus inputs SHALL include appropriately licensed public datasets (e.g., Speech Commands
  for applicable isolated words, an authorized phonetic corpus such as TIMIT where licensed, or
  consented recordings).
- Continuous-speech evaluation SHALL use suitably transcribed human recordings.
- Corpus vocabulary and dialect coverage MUST be verified rather than assumed.
- If licensed or consented material is unavailable, the affected human gate MUST remain BLOCKED,
  not silently replaced by synthetic audio.

**Ground truth and frozen tests**

- Ground truth SHALL be versioned and independently established; phonetic labels and pronunciation
  variants MUST be audited against a stratified sample by a qualified reviewer or a trusted
  annotated source. Generation prompts and aligner outputs are not independently verified labels.
- Test manifests SHALL be frozen and hashed; test scores MUST NOT be used to tune thresholds.
- If a frozen set is compromised, create a new held-out set and preserve the old results.

**Reporting**

- Results SHALL report denominators, confusion matrices, relevant error rates, per-voice and
  per-accent breakdowns, rejection behavior, uncertainty intervals where meaningful, latency, peak
  memory, corpus and index sizes, and reproducible configuration.
- Confidence intervals SHALL account for repeated utterances per speaker where feasible. Small
  samples MUST be clearly flagged.
- Report negative findings and failure cases without cherry-picking.

**Rationale**: A system which recognizes synthetic voices or memorized templates may fail on real
conversations. Held-out evaluation is mandatory to establish generalization.

### V. Test-First Engineering and Automation (NON-NEGOTIABLE)

**Test-first discipline**

- Each feature MUST define machine-verifiable acceptance tests before implementation; bug fixes
  MUST introduce reproducing tests.
- The development cycle SHALL follow red, green, refactor.
- Test expectations MUST come from independent fixtures, reference algorithms or documented
  mathematics, not from the same implementation under test.

**Required suites**

- Automated suites MUST include unit, property-based, golden-vector, codec compatibility,
  integration, contract, end-to-end, data-integrity, adversarial-input, performance and regression
  tests.
- AI-generated audio MUST be integrated as versioned fixtures and as scheduled corpus-expansion
  workloads; generation itself is not a substitute for assertions.
- Unit/property suites SHALL cover malformed or truncated WAV/PXR, empty input, silence, clipping,
  stereo conversion, unsupported encodings, arbitrary sample rates, NaN/Inf rejection, FFT/STFT
  invariants, quantization boundaries, PXR dimensions, frame alignment, distance symmetry where
  applicable, DTW boundary conditions and edit-distance accounting.
- PXR tests SHALL include randomized matrices, known codec fixtures and corruption detection where
  supported by the existing codec.
- Integration suites MUST exercise the full WAV-to-PXR-to-prediction path, dataset generation and
  validation, dictionary/index build, held-out recognition, API/CLI contracts, persistence,
  cancellation and recovery from failed provider calls.
- Test instrumentation MUST prove that no forbidden ASR service or alternate input path produces
  primary predictions.

**Continuous integration**

- CI SHALL run linting, type checks, dependency/security scanning, unit tests and a cached
  end-to-end smoke corpus on each pull request.
- Scheduled or explicitly triggered workflows SHALL execute full frozen benchmarks, robustness
  suites and controlled TTS generation with spending limits.
- Every phase gate SHALL execute through a repeatable command in a clean, declared environment and
  emit machine-readable results. A failed mandatory test or acceptance threshold MUST return a
  nonzero status.
- Flaky tests MUST be investigated, never made permanently optional to achieve green CI.

**Coverage**

- Core recognition, PXR integration and evaluation modules MUST attain at least 90% line and 85%
  branch coverage; project-wide first-party code MUST attain at least 85% line coverage. Generated
  and third-party code are excluded.
- Coverage is supplementary to behavioral correctness. All required deterministic tests MUST pass;
  assertions MUST NOT be weakened to meet coverage or metric targets.

**Performance**

- Performance SHALL be measured on a pinned reference CPU configuration, thread count, dataset and
  software environment, reporting p50/p95 latency, real-time factor, peak RAM and storage.
- Once accepted, a benchmark regression exceeding 10% in latency or peak memory MUST be explained
  and approved with evidence; it MUST NOT silently pass.
- Formal phase benchmarks MUST use versioned fixtures, fixed split hashes and declared seeds.

**Rationale**: Automated testing is a central deliverable and the mechanism for accelerating
research without compromising confidence.

### VI. Modular, Extensible, Offline-First Architecture

**Technology baseline**

- The initial implementation SHALL use Python, with NumPy/SciPy and suitable audio/DSP libraries.
  Dependency versions MUST be pinned.
- A research CLI and reusable Python library are mandatory.
- REST endpoints (FastAPI) and a research dashboard (Angular) are optional adapters unless
  explicitly selected in a feature specification.
- No UI or cloud infrastructure may be required to execute the core tests.

**Separable responsibilities**

The following responsibilities MUST be independently testable and separable:

- WAV ingestion/normalization
- acoustic feature extraction
- PXR codec adapter
- corpus/TTS orchestration
- dataset registry and splitting
- acoustic dictionary and index
- word matcher
- phoneme recognizer
- sequence decoder
- lexicon and language processing
- evaluation/reporting
- public API/CLI adapters

Dependency direction SHALL keep algorithms independent of provider, storage and UI details.

**Configuration**

- Configuration SHALL control audio features, phoneme inventory, language, vocabulary, dictionary
  versions, algorithms, confidence thresholds, test partitions, providers, quotas and benchmark
  environments.
- No hard-coded provider credentials, fixed absolute paths, or hidden experimental settings are
  permitted.

**Offline-first runtime**

- Runtime recognition MUST operate locally without internet access.
- Optional network TTS, dataset downloads or external benchmark tools SHALL be separate from
  runtime and disabled by default in offline test mode.
- Interfaces SHALL permit future consumption by mobile, desktop or service applications without
  coupling to PenPal or printing.

**Safety, privacy and data handling**

- Untrusted files MUST be validated against size, duration, dimension and memory limits before
  allocating large buffers or executing transforms.
- Data retention, deletion, consent, licensing and secrets handling MUST be documented; logs SHALL
  avoid raw personal speech and transcripts by default.

**Rationale**: Research artifacts should become reusable engineering components without
sacrificing simplicity, inspectability or offline operation.

### VII. Phonetic and Linguistic Fidelity

**Phonetic modelling**

- The recognizer SHALL distinguish acoustic phones, abstract phonemes, graphemes, words and
  utterances.
- It MUST support multiple pronunciations per word, phonetic context, stress and coarticulation.
  A phoneme need not have a unique invariant pixel image.
- No assumption that words in continuous speech are separated by silence is permitted.

**Sequence decoding**

- The sequence decoder SHALL support insertion, substitution, deletion, silence and unknown tokens,
  duration constraints, segmentation uncertainty and ranked hypotheses.
- Lexical and language scores SHALL be separable from acoustic scores.
- Acoustic recognition SHALL be evaluated before and after linguistic correction.

**Linguistic processing**

- Linguistic processing SHALL resolve plausible homophones through context, reconstruct
  punctuation and capitalization, and handle grammar without inventing facts.
- Proper names, dates, numbers, negation and sender intent MUST be protected; ambiguous content
  MUST be flagged rather than confidently fabricated.
- The system SHALL expose raw transcription, corrected transcription, uncertainty spans and a trace
  of changes. Corrections MUST be reversible and auditable.
- Initial linguistic comprehension means context-based decoding and limited semantic consistency
  within a declared domain; it MUST NOT be described as unrestricted human-level comprehension.
- The engine SHALL support an explicit unsupported/uncertain outcome for out-of-domain or ambiguous
  utterances.

**Rationale**: A successful word matcher is not yet a continuous speech recognizer or a faithful
letter transcription engine.

## Development Roadmap and Mandatory Phase Acceptance Gates

**General rules for all gates**

- All numeric thresholds below are initial research targets, not demonstrated performance. They
  are minimum gates, evaluated on frozen manifests with stated sample counts and scoring
  definitions.
- Unless stated otherwise, **accuracy** means top-1 correct classifications divided by all eligible
  in-vocabulary items, including rejected items as errors.
- Unknown rejection and in-vocabulary false rejection SHALL be reported separately.
- A phase MUST pass all mandatory gates before it is declared complete. Work on future phases may
  be scaffolded, but completion and formal progression require earlier gate approval.

### Phase 1 — WAV-to-PXR Acoustic Representation

**Required outcome**: A reproducible offline conversion pipeline and testable acoustic PXR codec
adapter.

**Deliverables**: WAV validation, normalization, STFT and log-Mel extraction, grayscale mapping,
PXR serialization/deserialization, metadata, visualization and batch conversion. A command that
reconstructs the numerical matrix from PXR without original audio. Independent synthetic signal
fixtures (tones, sweeps, impulses, silence, mixed frequencies) and generated speech from multiple
voices.

**Acceptance**:

- 100% exact pixel/metadata round-trip across at least 1,000 randomized valid matrices plus
  approved codec golden fixtures.
- 100% successful conversion of the declared valid WAV fixture suite and rejection of declared
  malformed/oversized inputs.
- Known tone localization within the expected STFT bin tolerance on unambiguous test tones.
- Matching dimensions/time mapping for all fixtures.
- Deterministic output hashes for repeated conversions on the pinned environment.

**Quantization acceptance**:

- For in-range normalized intensities and nearest-integer 8-bit mapping, decoded normalized
  intensity error MUST be at most 0.5/255 (within documented numerical tolerance).
- Clipped values MUST be counted separately.
- Report quantization error, saturation, floating-point vs PXR size, compression and speed.
- Cross-platform numerical tests SHALL use declared tolerance, not assume byte-identical
  floating-point calculations.

**Gate evidence**: codec conformance suite, reference spectral comparison, corpus generation smoke
run, pipeline end-to-end tests, configuration and resource report.

### Phase 2 — Single-Speaker Isolated Word Recognition

**Required outcome**: A word-level acoustic dictionary and deterministic recognition engine.

**Deliverables**: Support at least 50 declared English words, including similar-sounding pairs, a
separate out-of-vocabulary set, silence and non-speech. Build and query multi-template PXR
dictionaries with DTW, nearest-neighbour matching, candidate ranking and calibrated rejection
thresholds. Use separate recordings of the same voice for reference and test, not duplicated
samples.

**Acceptance**:

- Top-1 accuracy ≥95% on held-out synthetic recordings of enrolled voices and ≥95% on held-out
  human recordings of enrolled speakers, each reported independently.
- Top-3 accuracy ≥98%.
- Unknown rejection ≥90% and in-vocabulary false rejection ≤5% on the declared open-set test.
- No crash on silence or non-speech.
- Moderate-noise accuracy SHALL be measured and reported.

**Minimum evidence**: ≥5 enrolled synthetic voices and ≥3 consented or licensed human speakers,
with ≥3 independent held-out utterances per vocabulary item per evaluated speaker; ≥200
out-of-vocabulary/non-speech trials per source category (synthetic and human/real-noise); separate
validation data. The full corpus factory remains governed by Principle III.

**Gate evidence**: word confusion matrices, per-speaker scores, DTW alignment examples, rejection
trade-off, waveform vs float vs PXR benchmark, dictionary reproducibility and offline E2E tests.

### Phase 3 — Multiple-Speaker and Unseen-Voice Word Recognition

**Required outcome**: Recognition of the same vocabulary from voices not enrolled in the acoustic
dictionary.

**Deliverables**: Expand the voice corpus, normalize nuisance variations, implement efficient
template search, test accent/rate/pitch/noise variations and prevent voice identity leakage. Run
independently held-out provider evaluations where a second provider is available; if not
available, report that test BLOCKED and do not claim provider generalization.

**Acceptance**:

- ≥90% top-1 accuracy on unseen synthetic voices.
- ≥85% on unseen human speakers in clean speech.
- ≥75% on unseen human speech at moderate noise (defined as controlled 10 dB SNR with documented
  noise types).
- ≥90% unknown rejection with ≤10% false rejection in clean tests.
- Report top-3 accuracy and subgroup errors; any subgroup with at least 100 items falling below
  65% clean accuracy MUST receive documented analysis and remediation or a formally approved scope
  restriction.

**Minimum evidence**: ≥30 synthetic voices across the corpus with ≥5 held-out voices, plus ≥10
held-out human speakers and ≥2 independent test recordings per word per test speaker; ≥200 unknown
trials per clean source category. Report unseen-provider performance separately. A second
independent synthesis engine is required for that specific claim, not a substitute for human
testing.

**Gate evidence**: speaker-disjoint manifests, leakage audit, robustness report, subgroup results,
rejection metrics, index performance, baseline/ablation comparison and frozen regression suite.

### Phase 4 — Phoneme and Acoustic Component Recognition

**Required outcome**: A reusable phonetic dictionary and sequence recognizer supporting recognition
beyond memorized words.

**Deliverables**: Implement the declared phoneme inventory, phoneme-context templates or
statistical models, pronunciation variants, boundary estimation and phoneme sequence decoding.
Generate all inventory classes in varied contexts using the corpus factory, including minimal pairs
and voiced/unvoiced distinctions. Test both given-boundary classification and boundary-free
sequence recognition; the latter MUST NOT receive oracle test boundaries.

**Acceptance**:

- 100% of declared phoneme classes represented in reference and applicable test manifests.
- ≥85% macro recall for isolated/context-labelled phoneme classification on held-out synthetic
  voices and ≥75% on held-out human samples.
- Boundary-free sequence PER ≤20% synthetic and ≤25% human.
- Report per-phoneme confusion, substitution/insertion/deletion counts, and boundary errors against
  trusted alignments (target median absolute boundary deviation ≤30 ms for correctly matched
  boundaries; unmatched boundaries reported separately).

**Minimum evidence**: ≥100 verified or quality-screened reference instances per declared phone
across ≥10 voices and ≥3 contexts where linguistically possible; ≥20 held-out labelled test
instances per phone in each source category for classification; ≥2,000 reference phonemes in each
sequence test category; unseen speakers and held-out word forms for the novel-word experiment.
Document phonotactically impossible contexts instead of fabricating examples.

**Gate evidence**: coverage matrix, alignment provenance audit, minimal-pair tests, PER report,
held-out novel-word phoneme tests and float-feature baseline comparison. The dataset's phonetic
label quality MUST pass independent audit.

### Phase 5 — Continuous Speech and Sentence Recognition

**Required outcome**: A system that accepts uninterrupted WAV utterances and emits ordered word
sequences without supplied word boundaries or reference transcripts.

**Deliverables**: Integrate phoneme and word evidence, pronunciation lexicon, sequence decoding
(e.g., Viterbi/beam search), silence/noise handling, context-dependent acoustic units and optional
local statistical language priors. Declare a correspondence-oriented domain (everyday greetings,
family messages, descriptions, simple questions and statements) and expand a versioned lexicon to
at least 500 common word entries plus explicit unknown handling. Test variable lengths, natural
coarticulation, pauses, contractions, unseen sentence combinations and previously unenrolled word
forms composed from known phonemes.

**Acceptance**:

- WER ≤20% on held-out synthetic sentences and ≤25% on clean held-out human sentences within the
  declared domain.
- WER ≤35% on the human 10 dB SNR robustness set.
- ≥90% rejection of silence/non-speech trials with no invented transcript.
- Report WER separately for unseen word forms and out-of-domain speech, unknown-word detection, PER
  and exact sentence match.
- Real-time factor ≤1.0 at p95 for the declared CPU reference on the frozen sentence benchmark,
  excluding one-time initialization and reporting it separately.

**Minimum evidence**: ≥1,000 distinct held-out synthetic sentences and ≥300 held-out human
utterances from ≥10 unseen human speakers, with ≥2,000 reference human words; a separate
≥100-sentence novel-word test; ≥200 silence/non-speech trials; held-out sentence texts and template
families. Test recordings SHALL include multi-sentence utterances and pauses; long-input resource
limits MUST be explicit.

**Gate evidence**: end-to-end no-oracle sentence tests, WER/CER breakdown, decoding traces,
robustness and latency reports, comparative baseline and failure analysis.

### Phase 6 — Linguistic Comprehension and Faithful Text Reconstruction

**Required outcome**: Readable, context-aware written text suitable for eventual use by
applications such as PenPal, while preserving the speaker's intended message.

**Deliverables**: Build a local configurable linguistic layer using lexicons, grammar rules,
statistical context models and candidate lattices. Resolve homophones (e.g., right/write),
contractions and contextual ambiguities; restore punctuation and capitalization; preserve proper
nouns, amounts, dates and negation. Provide raw/corrected alternatives, confidence or uncertainty
spans and correction trace. A linguistic layer SHALL NOT access the ground-truth transcript or
external ASR outputs at inference.

**Acceptance**:

- Corrected WER ≤15% on clean in-domain held-out human speech and ≤12% on synthetic speech.
- Paired comparison MUST show at least 10% relative WER reduction from the same Phase 5 raw
  hypotheses, unless raw WER is already ≤5%, in which case no degradation is permitted.
- ≥90% contextual homophone resolution on independently labelled unambiguous cases.
- Punctuation F1 ≥85% and capitalization accuracy ≥95% on the declared benchmark.
- ≥95% normalized exact preservation of annotated critical spans (names, numbers, dates, negation)
  across the end-to-end benchmark.

**Safety/fidelity gates**:

- Zero unflagged unsupported additions or reversals of critical facts in a frozen challenge set of
  ≥200 utterances audited against the recording and reference.
- ≥90% detection/flagging of annotated unresolved ambiguities.
- 100% of corrections traceable and reversible.
- No unflagged fabricated text on silence.
- Automated assertions SHALL be supplemented by stratified human semantic review. These metrics
  constrain the benchmark only and do not guarantee absence of errors in production.

**Minimum evidence**: ≥300 held-out human utterances and ≥1,000 held-out synthetic utterances from
disjoint speakers and sentence/template families; ≥200 contextual homophone cases; ≥200
critical-span cases with balanced categories; ≥100 intentionally ambiguous cases. The linguistic
benchmark MUST include novel combinations and avoid training/test text contamination.

**Gate evidence**: paired raw/corrected WER report, punctuation/capitalization scoring,
critical-span and homophone results, ambiguity tests, human audit, correction trace and full
six-phase regression run.

## Required Evaluation and Reporting Standards

**Metric definitions**

- **WER** = (word substitutions + deletions + insertions) / reference word count. **PER** and
  **CER** use the corresponding token units (phonemes, characters). Rates may exceed 100% with
  insertions.
- Text normalization, tokenization, pronunciation mapping, punctuation exclusions and
  alternative-reference handling MUST be frozen and shared across compared systems.
  Punctuation/capitalization SHALL also be evaluated separately on aligned reference text.
- **Unknown rejection** = rejected unknown items / all unknown items.
- **False rejection** = rejected in-vocabulary items / all in-vocabulary items.
- Report precision/recall and confusion matrices, including rejected predictions.
- **Punctuation F1** uses a declared alignment and averaged scoring scheme.
- **Relative WER reduction** = (raw WER − corrected WER) / raw WER, when raw WER is positive.
- **Real-time factor** = elapsed inference time / audio duration.

**Phase reports**

- Every phase MUST publish the dataset manifest and hashes, code revision, configuration, test
  counts, metric values with denominators, applicable uncertainty estimates, CPU environment,
  measured resource consumption, baseline results, known weaknesses, failed gates and explicit
  PASS/FAIL/BLOCKED status.
- Reports SHALL be emitted in machine-readable JSON and human-readable Markdown or HTML;
  visualizations SHALL be generated from recorded metrics rather than manually invented numbers.

**PXR-specific evaluation**

- PXR research evaluation MUST include 8-bit quantization sensitivity, storage/compression and
  runtime trade-offs versus float features; a measured PXR disadvantage MUST NOT be suppressed.
- No claim of superior accuracy, speed or storage efficiency may be made without supporting
  comparative evidence.
- A phase may meet its research performance threshold even if a conventional baseline is better,
  but continuation decisions MUST acknowledge the result.

## Development Workflow and Quality Gates

**Feature decomposition**

- Each phase SHALL be delivered through one or more Spec Kit features with an explicit dependency
  on its preceding phase.
- The feature specification MUST trace user-facing behavior, requirements and acceptance tests to
  this constitution.
- Do not attempt all six phases as a single untestable implementation.

**Planning and tasks**

- Before planning, define data contracts, algorithms under test, expected fixtures, split design,
  reference machine, metrics and acceptance thresholds.
- The plan's Constitution Check MUST evaluate all applicable principles.
- Tasks MUST include failing tests first, implementation, evaluation and reporting; they MUST NOT
  defer automated testing to a later phase.

**Gate protection**

- Automated acceptance gates SHALL be configuration-backed but versioned and protected from ad hoc
  threshold changes.
- Dataset generation may run in parallel, and cached fixtures MAY accelerate iteration, but final
  tests MUST use the frozen evaluation set.
- Pull-request checks MUST verify changes to gate configuration and manifests.
- A phase gate MUST fail on missing evidence; unavailable TTS, annotations or datasets are BLOCKED
  rather than PASS.

**Pull requests and releases**

- Every pull request MUST pass required CI checks, include relevant tests and update documentation,
  experimental configuration and data lineage as needed.
- Accepted benchmark artifacts SHALL be preserved for regression comparisons.
- The release record SHALL link each phase requirement to its tests and evidence.
- Phase completion requires all prior mandatory gates to remain green.

**Unattainable gates**

- If a research gate is unattainable, preserve the failed results, investigate causes, compare
  alternatives and revise the implementation.
- Scope restrictions or target changes require an explicit, versioned governance decision and a
  fresh evaluation; neither lower thresholds nor synthetic-only substitutes may be silently
  introduced.
- No downstream product integration may claim readiness until the relevant real-speech gates pass.

## Governance

**Supremacy**

- This constitution supersedes conflicting specifications, implementation plans, tasks and
  code-generation instructions for PARE.
- All feature authors and coding agents MUST consult it before proposing or implementing changes.
- A violation of a MUST or SHALL requirement is a blocking finding unless the constitution has been
  formally amended.

**Amendment procedure**

- Amendments require a written proposal identifying the affected principle or gate, rationale,
  supporting experimental evidence where relevant, impact on existing datasets/tests/interfaces,
  migration plan and explicit project-owner approval.
- Previous versions and benchmark records MUST remain available.

**Versioning policy** (semantic versioning):

- **MAJOR**: incompatible principle or governance changes.
- **MINOR**: new principles or materially expanded obligations.
- **PATCH**: clarifications that do not change obligations.
- A change to an acceptance metric, threshold or eligible evaluation population is substantive and
  MUST NOT be classified as a wording-only patch.

**Compliance review**

- Constitution compliance SHALL be reviewed at specification, plan, task, implementation and
  phase-release boundaries.
- Requirements and acceptance tests MUST be traceable to principles.
- The project owner SHALL approve formal phase completion on the basis of recorded evidence; a
  coding agent MUST NOT self-certify a phase without its artifacts and test outcomes.

**Delegation**

- The project owner MAY delegate owner decisions, including formal phase approval, to the coding
  agent in a written decision record (docs/decisions/0002-owner-delegation.md). The owner may
  revoke or narrow it at any time.
- A delegated decision MUST be recorded as made by the agent under delegation, never as the
  owner's own signature.
- A delegated phase approval requires a PASS gate on every other criterion, run on a committed
  revision from a clean checkout, with archived evidence. It MUST NOT be given for a BLOCKED or
  FAIL gate.
- Changing an acceptance metric, threshold or eligible evaluation population is never a
  delegated decision. It follows the amendment procedure with the owner.

**Initial direction**

- The initial constitution deliberately establishes research targets, not claims of feasibility at
  production accuracy.
- The first implementation specification SHALL begin with Phase 1 and the shared
  corpus-generation/testing infrastructure needed to validate it.
- Later specifications SHALL retain all six phases as the project direction, while implementing
  them incrementally.

**Version**: 1.1.0 | **Ratified**: 2026-12-05 (under owner delegation, ADR 0002) | **Last Amended**: 2026-12-05
