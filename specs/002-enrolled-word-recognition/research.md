# Research: Enrolled-Speaker Isolated Word Recognition (increment 002)

Date: 2026-12-05. Measurements were taken on the Phase 1 reference machine. The decisions were taken
under owner delegation (ADR 0002); the items that need the owner are marked **OWNER**.

## R2-001 Vocabulary

**Decision**: The vocabulary has 50 words:

- all 35 Speech Commands v0.02 words: `yes no up down left right on off stop go zero one two three
  four five six seven eight nine bed bird cat dog happy house marvin sheila tree wow backward forward
  follow learn visual`;
- 15 confusable additions: `bad bet bat bit pat hat log word mouse free fine sip zip cup ten`.

The intended confusable groups are:

- bed / bad / bet
- bat / bit / bet / pat / hat / cat
- dog / log
- bird / word
- house / mouse
- tree / free / three
- five / fine / nine
- sip / zip / six
- up / cup
- ten / two

Pronunciations are taken from CMUdict conventions into a new versioned lexicon, `lexicon-phase2`.
The CMUdict revision pin still needs checking, as in Phase 1.

**Rationale**: Including every licensed human word maximises human coverage (spec FR-202). The
additions turn the vocabulary into a discrimination test rather than an easy one. There are no
homophones inside the vocabulary. Outside homophones (four/for, two/to, one/won, no/know,
right/write) are harmless, because their partners are excluded and are not used as OOV words.

**Alternatives**: The 20 "core" Speech Commands words plus 30 synthetic-only words was rejected,
because it gives less human coverage.

## R2-002 Human evidence: what Speech Commands can and cannot supply

**Measured**: The full v0.02 archive listing was streamed (105,829 clips, 35 words). For every
speaker (hashed id) and word, the number of takes was counted.

| Takes needed per word per speaker | Best single speaker covers | Best 3 speakers jointly cover |
|---|---|---|
| ≥ 5 (2 reference + 3 test) | 25 of 35 words | 24 words |
| ≥ 4 (1 reference + 3 test) | 28 of 35 words | 25 words |
| ≥ 3 | 30 of 35 words | 25 words |

**No speaker** has even 3 takes of all 35 words. Ten words (`bed bird cat dog happy house marvin
sheila tree wow`) were recorded only once or twice by nearly everyone. These were the dataset's
"auxiliary" words. Per word, at least 14 different speakers have ≥4 takes, but some words have very few speakers with ≥5 takes (`marvin` 1, `bird` 2, `cat` 2). Coverage
is therefore wide across speakers but shallow within each speaker.

**Interpretation**: The master minimum evidence reads "≥3 consented/licensed human speakers, each
with ≥3 independent held-out utterances per vocabulary item".

- *Strict reading* (adopted): the same ≥3 enrolled speakers each cover every vocabulary word.
  Speech Commands cannot satisfy this for any vocabulary containing its auxiliary words, nor for the
  15 additions.
- *Per-word reading*: ≥3 speakers per word, who may differ between words. Speech Commands would
  satisfy this for its 35 words. Adopting it to make the gate pass would reinterpret an evaluation
  population, which is a substantive matter under constitution Governance. It is therefore **not**
  a delegated decision.

**Decision**:

1. The gating human cohort is ≥3 consenting speakers who each record all 50 words. **OWNER**: only
   the owner can arrange this (see R2-004).
2. Speech Commands is still used, under its CC BY 4.0 rights record, for three purposes:
   - a *supplementary* per-word human evaluation of the 35 shared words, reported and labelled
     non-gating;
   - human reference templates for those words;
   - real-noise non-speech trials (R2-009).
3. Until the cohort exists, the human part of SC-201 is BLOCKED and names the uncovered words.

## R2-003 Synthetic reference voices

**Measured**: The Piper voice catalogue (`voices.json`) and every English model card were read. A
voice is eligible under the approved rule ("clearly allows research use; drop unclear ones") only
if both its own dataset licence and its fine-tuning parent's licence are clear.

| Voice (model) | Speakers used | Dataset licence | Parent model | Eligible |
|---|---|---|---|---|
| en_US-ljspeech-medium | 1 | public domain | trained from scratch | yes |
| en_US-kristin-medium | 1 | public domain | from scratch | yes |
| en_US-norman-medium | 1 | public domain | from scratch | yes |
| en_US-john-medium | 1 | public domain | kristin (PD) | yes |
| en_US-joe-medium | 1 | CC0 | rdh (CC0) | yes |
| en_US-mike-medium | 1 | CC0 | rdh (CC0) | yes |
| en_US-sam-medium | 1 | Apache-2.0 | rdh (CC0) | yes |
| en_US-hifi_tts_92-medium | 1 | CC BY 4.0 | from scratch | yes |
| en_GB-vctk-medium | 2 of 109 | CC BY 4.0 | hifi_tts_92 | yes |
| en_GB-aru-medium | 1 of 12 | CC BY 4.0 | hifi_tts_92 | yes |
| en_GB-northern_english_male-medium | 1 | CC BY-SA 4.0 | rdh (CC0) | yes |
| en_US-libritts_r-medium (installed) | – | CC BY 4.0 | lessac (research-only) | eligible but **not used** in Phase 2, to keep the reference set unencumbered |
| amy, danny, kusal, jenny_dioco | – | "See URL" | – | **dropped** (unclear) |
| en_GB-alan | – | all rights reserved | – | **dropped** |
| bryce | – | public domain | unreleased base | **dropped** (unclear parent) |
| hfc_*, semaine, ryan, l2arctic | – | CC BY-NC(-SA) / lessac | – | eligible (research-only), **not used** |

eSpeak NG adds a second, independent engine. Its `+m3`/`+f2` variants are setting overlays on one
synthesiser, so under the master identity rule they count as **one** voice identity
(`espeak-en-us`), unlike in the Phase 1 smoke corpus.

**Decision**: 12 Piper identities from 11 models plus 1 eSpeak NG identity give **13 reference
voices** across 2 engines (≥10 required). No model provides more than 2 identities (cap: half). US
and GB accents are both present. Each voice gets a rights record carrying the licence chain. The
shared fine-tuning ancestry (`hifi_tts_92`, `rdh`) is recorded as `lineage_base`, for Phase 3's
independence analysis.

**Held-out voices (FR-224)**: 4 more identities from speakers of the downloaded multi-speaker
models, used only outside the reference role:

| Identity | Role | Model |
|---|---|---|
| `piper-aru-s1` | validation only | en_GB-aru-medium, speaker 1 |
| `piper-vctk-s2` | validation only | en_GB-vctk-medium, speaker 2 |
| `piper-aru-s2` | test only | en_GB-aru-medium, speaker 2 |
| `piper-vctk-s3` | test only | en_GB-vctk-medium, speaker 3 |

They are distinct trained speaker identities, need no extra download, and leave the reference cap
unchanged because they are not reference voices. Their results are labelled
`unseen-voice synthetic` and are non-gating in Phase 2.

**OWNER (download size)**: 11 more voice models, about 724 MB in total, go into git-ignored
`models/piper/`. **Approved and done on 2026-12-05** (ADR 0003; pins in
`configs/voices/phase2-voices.lock.json`).

## R2-004 Human cohort recording protocol (for the owner)

**Decision**: Each consenting speaker records each of the 50 words **7 times** (2 reference,
1 validation, 3 test, 1 spare). They also record 10 out-of-vocabulary words (twice each) and
10 s of room silence. That is about 370 short clips, roughly 20–25 minutes per speaker.

Any phone or computer recorder producing WAV is fine. The `pare corpus record-script` command
prints a randomised prompt list and the expected folder layout, `<speaker>/<word>/<take>.wav`.
Consent is captured in a `kind = "consent"` rights record per speaker (template in
`docs/recording-guide.md`). Speaker ids are pseudonymous. Retention follows
`docs/data-governance.md`.

**Rationale**: 5 takes are needed per word and enrolled speaker (2 reference, 3 test); validation
and a spare guard against bad takes. Randomised prompt order avoids drift effects in the takes.

## R2-005 Realisation grid for isolated synthetic words

**Decision**: Each (voice, word) cell gets **15 distinct syntheses**: 10 reference, 2 validation and
3 test. They come from a declared grid:

- *Piper*:
  - length scale (rate) ∈ {0.86, 0.93, 1.00, 1.07, 1.15};
  - text form ∈ {`{w}.`, `{w}?`}: 10 reference cells;
  - validation: rates {0.90, 1.10} with form `{w}!` (enrolled voices);
  - test: rates {0.96, 1.04, 1.12} with noise scale 0.5 and form `{w}.`.
- *eSpeak NG*: rate (words per minute) × pitch over the same counts, with variants `+m3`/`+f2`
  inside the single identity.

The manifest's `Variation` gains `noise_scale` and `text_forms`, and every grid cell carries an
explicit `role`. Duplicate detection (Phase 1) still runs, and a duplicate is never counted twice.

**Spare cells**: so that a quarantined duplicate cannot leave a (voice, word) cell short of its
count, the grid declares spares: 2 extra reference cells (rates 0.89 and 1.11 with form `{w}.`),
1 extra validation cell and 1 extra test cell. After dedupe, the first *N* unique syntheses per role
in declared grid order are kept (*N* = 10, 2, 3). Unused spares are recorded as `spare_unused`
and never enter a split. A cell with fewer than *N* unique syntheses is reported as deficient in
the corpus report, and FR-203/FR-204 are then reported as not met. The count is never padded.

The per-cell roles define the split (`grid_roles` split policy). Augmentation families inherit
their source's role.

**Rationale**: Phase 2 is an enrolled-voice experiment, so a random speaker-level split is wrong
here. The roles must be fixed by design, so that test recordings are distinct syntheses with
settings the dictionary never saw.

**Held-out voices**: each gets 3 syntheses per word in its single role, plus 1 spare:

- test-only voices use the 3 test cells (rates 0.96, 1.04 and 1.12, noise scale 0.5, form `{w}.`),
  with spare rate 1.00;
- validation-only voices use rates 0.90, 1.00 and 1.10 with form `{w}!`, with spare rate 1.05;
- eSpeak NG has no held-out identity.

**Volume**: 13 voices × 50 words × 19 (15 + 4 spares) = 12,350, plus 4 held-out voices × 50 × 4
(3 + 1 spare) = 800, giving **13,150** syntheses, plus OOV and non-speech items (R2-009). At the Phase 1 rate (about
0.7 s per Piper call, including process start) that is about 2.5 hours of one-time generation. The cache is about 0.5–1 GB and is not committed (R2-010).

## R2-006 Matching features and nuisance normalisation

**Decision**:

- **Input to every matcher**: the decoded PXR gray matrix, dequantised to dB through the sidecar
  mapping (80 × T).
- **Endpoint detection**: frames whose band-mean dB is within 35 dB of the utterance's loudest
  frame, with gaps under 5 frames closed, give the speech span. Leading and trailing frames are
  trimmed.
- **No-speech rule**: a loudest frame below −70 dB, or fewer than 5 speech frames, gives
  `no_speech`.
- **Duration rule**: a speech span shorter than 15 frames (0.15 s) gives `duration_out_of_range`
  (spec Edge Cases), as does a span with no feasible template (R2-007).
- **Cepstral-mean-style normalisation**: the per-utterance mean over speech frames is subtracted
  per band (declared nuisance normalisation, FR-032).
- **Local distance**: Euclidean distance between 80-band frame vectors.

**Rationale**: These are simple, transparent and standard for template DTW. Trimming keeps DTW from
aligning silences. Mean subtraction removes level and channel offsets.

**Alternatives**: MFCCs were rejected for the primary path (they would no longer be "PXR matching";
they may appear later as an extra control). Per-frame z-scoring was rejected, because it over-boosts
quiet frames.

## R2-007 DTW matcher

**Decision**: Symmetric slope-constrained DTW, `pare-dtw-slope2-v1`:

- **Steps**: (1,1), (1,2) and (2,1), with the intermediate cell's cost added. This allows
  local rate ratios between 0.5 and 2.
- **Global constraint**: a Sakoe-Chiba band around the length-scaled diagonal, of radius
  r = max(⌈0.25 · max(n, m)⌉, |n − m|), applied as a mask on top of the slope constraint. Both
  parameters are declared in the matcher id's parameter record. Cell (i, j), and the intermediate
  cell of a slope step, is inside the band iff |j·(n−1) − i·(m−1)| ≤ r·max(n−1, m−1), so the band
  (and therefore the distance) is symmetric in query and template (clarified during
  implementation, 2026-12-05).
- **Weights**: diagonal step 2·d(i,j); step (1,2) 2·d(i,j−1) + d(i,j); step (2,1)
  2·d(i−1,j) + d(i,j); start 2·d(0,0). Every complete path then has total weight n + m, which is
  the normalisation below. Ties are broken in the order diagonal, (1,2), (2,1).
- **Boundaries**: both ends are anchored after trimming.
- **Normalisation**: the cost is divided by (n + m), the path-length normalisation.
- **Feasibility**: if the trimmed lengths differ by more than 2×, the pair is infeasible. If every
  template is infeasible, the outcome is `rejected` with reason `duration_out_of_range`.
- **Scoring**: the word score is the minimum normalised distance over that word's templates
  (1-nearest-template). A `k`-mean variant (k = 3) is available by configuration.
- **Ordering**: candidates are sorted by score, ties broken by word id. The top candidate's
  alignment path is returned.
- **Implementation**: the DP is vectorised across all templates and template frames, one query row
  at a time. It is exact: no pruning or approximation, so FR-032's approximate-search evaluation
  is not triggered.

**Measured** (prototype, 1 BLAS thread, random 80-dim data, query 90 frames, templates 50–110
frames):

| Variant | 5,000 templates |
|---|---|
| Standard symmetric (with horizontal step; needs a sequential inner loop) | 1.8–2.3 s |
| Slope-constrained (row-vectorised) | **1.1–1.2 s** (local distances 0.5 s + DP 0.6 s) |

Phase 2 has about 6,500 synthetic templates plus human templates, so the expected time is about
1.5–1.7 s, under the SC-206 2 s target. If it is not met, exact lower-bound pruning (an LB_Keogh
style envelope bound) is the reserved remedy. It changes speed only, never results.

**Second matcher**: `pare-segmean-v1`. It splits the trimmed utterance into 6 equal-time segments
and represents it as the concatenation of the 6 segment-mean vectors (480 dimensions). The
distance is Euclidean, the decision rule nearest-template. It is cheap and transparent, and serves
as an interchangeable second matcher (FR-029).

## R2-008 Rejection rule

**Decision** (`pare-reject-v1`): applied in order.

1. **No speech**: R2-006 rule → `rejected/no_speech`.
2. **Duration**: span under 0.15 s or no feasible template → `rejected/duration_out_of_range`.
3. **Distance**: top score > τ_d → `rejected/out_of_vocabulary_or_low_similarity`.
4. **Margin**: (d₂ − d₁)/d₁ < τ_m, where d₂ is the best *other* word → `uncertain/low_margin`.
5. Otherwise the outcome is `recognised`.

**Fitting on validation only**:

- τ_d is the 97th percentile of top-1 scores of correctly ranked in-vocabulary validation trials
  of the **enrolled voices only**. Trials of FR-224 held-out voices (`synthetic_unseen`) never
  enter fitting.
- τ_m is then the largest margin keeping the combined validation in-vocabulary non-recognised rate
  ≤ 3%.
- The 3% fitting target, below SC-203's 5% limit, leaves room for sampling error on test.
- The rule is frozen with τ values, the fitting data hash and the date.

**Metric definitions** (written into the gate):

- *Top-1 accuracy (SC-201)*: in-vocabulary test trials whose top-ranked candidate is correct
  (closed-set ranking).
- *Top-3 (SC-202)*: the same, using the first three ranked candidates.
- *In-vocabulary false rejection (SC-203)*: in-vocabulary test trials whose outcome is not
  `recognised`.
- *Unknown rejection (SC-203)*: OOV and non-speech test trials whose outcome is not `recognised`.

The end-to-end "recognised and correct" rate is reported alongside, so the closed-set figure cannot
hide rejection behaviour.

## R2-009 Out-of-vocabulary and non-speech sets

**Decision**:

- **Synthetic category**:
  - 40 OOV words (`lexicon-phase2` `oov` group, e.g. `table orange window simple paper`), none
    confusable-by-design or homophonous with the vocabulary, × 13 enrolled voices × 1 = 520
    trials;
  - the same 40 OOV words × 4 held-out voices × 1 = 160 trials, each in its voice's fixed role
    (80 validation, 80 test). They are reported only in the unseen-voice results and are never used
    for fitting or for SC-203;
  - 120 generated noise and silence clips (white, pink and brown noise, digital silence and
    near-silence, seeded).

  For the enrolled voices and the noise clips, half go to validation and half to test (split by
  word for OOV), giving 320 test trials for SC-203 (≥200).
- **Human/real-noise category**:
  - the 6 Speech Commands background-noise recordings, cut into non-overlapping 1 s segments
    (about 380 segments): the first third of each file for validation, the remaining two thirds
    for test, giving about 250 test trials (≥200) and about 125 validation trials;
  - the cohort's OOV words and room silence (3 speakers × 10 words × 2 takes + silence) add ≥60
    test trials when the cohort exists.

  The real-noise segments alone meet the 200-trial minimum for non-speech. Human OOV-word
  rejection is reported once the cohort exists.
- **Moderate noise (SC-204)**: every in-vocabulary test recording is also evaluated with additive
  white noise and with real background noise at 10 dB SNR (seeded). These copies are augmentation
  family members of test recordings, so they stay in test.

## R2-010 Where the Phase 2 corpus lives (clean-checkout reproducibility)

**Decision**: The synthesis cache, about 15k WAVs (about 1–1.5 GB), is **not committed**. Piper is not
byte-deterministic, so the corpus cannot be regenerated identically. Instead the corpus is
exported once as a hash-verified bundle, using the Phase 1 `corpus export`:
`corpus-bundles/phase2-v1/` (git-ignored, like `models/` and `external/`). The repository commits:

- the manifests;
- the frozen split manifests and their hashes;
- the bundle's `bundle.json` digest (`benchmarks/phase2-corpus.toml`).

On a clean checkout, `pare corpus import --bundle` restores the bundle, and the gate checks its
digest. A missing or mismatched bundle makes the dependent criteria BLOCKED, never PASS. Small
fake-provider fixtures for the test suite *are* committed.

**Alternatives**:

- Git LFS was rejected: it needs a hosted LFS quota, and nothing is pushed yet.
- Committing PXR-only copies (about 70 MB) was rejected: the waveform baseline needs the PCM.

## R2-011 Dictionary format

**Decision**: A dictionary is a directory `<id>.pxrdict/` containing:

- `dictionary.json`: canonical JSON with sorted keys. It holds the header (id, version, vocabulary
  id and hash, split id and frozen hash, feature config id, matcher-independent template rule,
  build tool version) and a template index (word, voice, sample id, PXR sha256, frame count, byte
  offset).
- `templates.u8`: the decoded gray matrices concatenated, each stored C-order as uint8 with shape
  80 × T.

The content hash is SHA-256 over the canonical JSON (without the hash field) followed by the blob.
Building is deterministic: templates are sorted by (word, voice, sample id). Loading verifies the
hash and the format version, and checks that the split is frozen and not compromised when the
dictionary is used for formal evaluation.

**Rationale**: It is byte-reproducible (numpy `.npz` embeds zip timestamps) and inspectable. It
stores the decoded PXR values, so templates are by construction "derived from decoded PXR"
(FR-028).

## R2-012 Baselines and the quantisation ablation

**Decision**: The same trimming, normalisation, DTW, scoring and rejection-fitting procedure runs
on four representations of the same frozen trials:

| Label | Input | Source |
|---|---|---|
| `primary:pxr` | decoded PXR → dB | `.pxr` + sidecar |
| `ablation:quantized-float` | float log-Mel → PXR mapping → uint8 → dB, never serialised | `.logmel.npy` |
| `baseline:float-logmel` | float log-Mel dB | `.logmel.npy` |
| `baseline:waveform` | framed normalised PCM (400-sample frames, hop 160), each frame RMS-normalised; Euclidean local distance | `data/pcm/*.pcm16` |

- *float vs quantized-float* isolates quantisation.
- *quantized-float vs pxr* isolates serialisation, which should be exactly zero given SC-101.
- *waveform* shows what the time-frequency representation buys.

Baselines never feed primary results. They run as separate labelled evaluations through the same
matcher interface.

## R2-013 Phase 2 gate

**Decision**: `configs/gates/phase2.toml`, gate version 1:

- includes every Phase 1 criterion, so a regression FAILs Phase 2;
- SC-201 is split into `SC-201-synthetic` (min denominator 750 = 5 × 50 × 3) and `SC-201-human`
  (min 450 = 3 × 50 × 3, BLOCKED until the cohort exists);
- SC-202 to SC-205 and SC-206 to SC-208 (SC-206 non-gating);
- unseen-voice synthetic results (FR-224) and Speech Commands supplementary results as INFO;
- SC-070 to SC-076.

Evidence is written by new collectors under `pare.evaluation.collectors`:

- `recognition_accuracy`
- `rejection`
- `robustness`
- `representation_comparison`
- `dictionary_reproducibility`
- `recognition_trace`
- `recognition_latency`

The report adds confusion matrices (CSV and Markdown), per-speaker tables, 6 alignment-path
examples rendered as PNG, and rejection trade-off curves.

## R2-014 Recording guide tooling (no microphone dependency)

**Decision**: PARE does not capture audio itself. Adding a microphone dependency would bring native
audio libraries and platform-specific problems. `pare corpus record-script --speaker S --out DIR`
writes:

- a randomised prompt list;
- empty folder skeletons;
- a README for the speaker.

The speaker records with any device. `pare corpus import DIR --kind human --rights <consent.toml>`
validates names, takes and audio (Phase 1 validation), and reports missing or extra takes.
