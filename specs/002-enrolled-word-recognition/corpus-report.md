# Phase 2 corpus report (T058–T061)

Built 2026-12-05/06 on the reference machine. Decisions are by Claude, under owner delegation
(ADR 0002). The rebuild path is in `docs/provider-setup.md` §6 and in quickstart scenario 3.

## 1. Pinned result

| Item | Value |
|---|---|
| Frozen split | `phase2-v3` |
| Frozen manifest hash | `sha256:4bbcd5f8c24d54b5cc7012cd5a3f9e28d7d4b7e60a631d7420b00f8a90434c94` |
| Bundle | `corpus-bundles/phase2-v3/` (git-ignored; 24,064 files, 525 MB, nothing excluded) |
| `bundle.json` digest | `sha256:9f8a6e86030864f46f0b3c0c02c886459f1c02210aa4f2192a390621eea4067a` |
| Pin | `benchmarks/phase2-corpus.toml`, checked by `tests/unit/test_phase2_corpus_pin.py` |
| Leakage audit | pass: duplicate 0, family 0, recording 0, text template 0 (speaker check: 54 shared Speech Commands speakers, allowed by FR-206's same-speaker design) |
| PXR conversion | 11,587 samples present after `corpus to-pxr` |

### Split history (no frozen set was used before it was replaced)

- **`phase2-v1`: compromised.** It failed its leakage audit straight after freezing: 108
  cross-role duplicate families and one recording (digital silence) in two roles. The cause was a
  selection bug: `select_cells` judged duplicates per cell rather than across roles. The fix keeps
  only the first member of each family in global grid order. It has a regression test
  (`test_duplicate_family_across_roles_keeps_only_its_first_member`). The split is kept, marked
  compromised, with its reason.
- **`phase2-v2`: superseded, never used.** It passed its audit, but the second engine (eSpeak
  NG) fell short of FR-203/FR-204. eSpeak is deterministic, and the rate and punctuation variants
  of the shared grid often render identically, so only about 6 of 10 unique reference
  realisations per word survived. Its dictionary was built once, never used for fitting or
  testing, and archived outside the repository.
- **`phase2-v3`: pinned.** It is re-selected from the shared manifests plus the eSpeak pitch
  extension (§2).

## 2. Generation (T059)

| Run | Manifest | Provider | Items accepted |
|---|---|---|---|
| `run_001a24776a61f4991021e8df4` | `phase2-words-v1` | Piper (12 reference voices + 4 held-out speakers) | 12,200 |
| `run_001a247f6cefa8f2ea5af13c2` | `phase2-words-v1` | eSpeak NG `en-us` | 950 |
| `run_001a247f8a7b59fa2c073ebfe` | `phase2-oov-v1` | Piper | 640 |
| `run_001a247fe938ae1a120494e59` | `phase2-oov-v1` | eSpeak NG | 40 |
| `run_001a247feabaab058931d7357` | `phase2-noise-v1` | seeded noise | 120 |
| `run_001a2481bddaca96e04ed5b3a` | `phase2-words-espeak-v1` (pitch extension) | eSpeak NG | 950 |
| `run_001a2481dbe5e7567e0865e78` | same, resumed | eSpeak NG | 0 new (resume no-op) |

Nothing was rejected by the quality checks. The main Piper run took about 2.5 h; the extension
took 2 min.

**The eSpeak pitch extension** (`configs/corpus/phase2-words-espeak.manifest.toml`) adds only
eSpeak cells, each with a non-zero pitch offset (a declared prosody control that the shared grid
never uses). Its kept counts per word are the same as the shared grid's: reference 10, validation
2, test 3. Its pitches are reference ±2/±4 × rate 0.9/1.1 plus ±3; validation −1/+1; test
−2.5/+1.5/+3.5; and spares at ±5, −6 and +6. Selection takes the first N unique syntheses of each
cell across both manifests together.

## 3. Supplementary human data and real noise (T058)

- **Speech Commands v0.02** (`configs/rights/speech-commands.toml`, `human_supplementary`):
  - The selection is recorded in `configs/corpus/phase2-speech-commands.selection.json`: speaker and
    word pairs with at least 5 takes. Take 1 goes to reference, take 2 to validation, and the
    rest to test (FR-206).
  - 505 clip files were imported, but they hold only **495 distinct recordings**, because the archive
    contains byte-identical takes:
    - speaker `c50f55b8`'s 5 `bird` takes are one recording, and so are their 5 `happy` takes;
    - speaker `893705bb` has 2 duplicated `happy` pairs.
  - Each recording is registered once, in its reference role. Words left with fewer qualifying
    takes: bird 6, cat 10, happy 9, marvin 5; every other overlapping word has 15.
  - In `phase2-v3`: reference 98, validation 98, test 299 word trials, from 104 speaker and word
    pairs.
- **Background noise:** the 6 archive files were cut by `corpus segment-noise` into 398 segments:
  131 validation and 267 test. The 267 test segments are the real-noise denominator for SC-203.
- **This is not human evidence for SC-201.** Speech Commands covers only part of the
  vocabulary and is labelled supplementary. SC-201-human stays BLOCKED until consented recordings
  are supplied (O-2).

## 4. Selection (dedupe with spare cells)

| Outcome | Count |
|---|---|
| kept | 11,120 |
| spare, unused | 4,061 (3,168 of them listed as `spare_unused` in the split) |
| duplicate (exact 251 families, near 160 families; 977 members) | 612 |

**Deficient cells** (fewer unique realisations than required, after spares). All are reported;
none was padded:

| Voice | Role | Cells | Detail |
|---|---|---|---|
| `espeak-ng:en-us` | test | 5 | cat 1/3, hat 2/3, pat 1/3, stop 2/3, two 2/3 (7 trials short) |
| `noise:seeded` | validation, test | 1 each | the generated "silence" cells: every seeded silence clip is identical digital silence, so one is kept (shortfall 11 and 12) |

No reference cell is deficient.

## 5. Contents of `phase2-v3`

| Role | Source | Kind | Count |
|---|---|---|---|
| reference | synthetic | word | 6,500 |
| reference | Speech Commands | word | 98 |
| validation | synthetic | word (incl. OOV) | 1,940 |
| validation | synthetic | non-speech | 49 |
| validation | Speech Commands | word | 98 |
| validation | real noise | non-speech | 131 |
| test | synthetic | word (incl. OOV) | 2,583 |
| test | synthetic | non-speech | 48 |
| test | Speech Commands | word | 299 |
| test | real noise | non-speech | 267 |

**Reference voices (FR-012, FR-203, FR-204):** all 13 reference voices have at least 10 kept
realisations of every one of the 50 words (500 each, 6,500 in total). They come from 2 engines:
12 Piper voices from 11 base models (two VCTK speakers, p236 and p239) and eSpeak NG. No base
model provides more than 2 of the 13 identities (FR-204's limit is half).

| Voice | Reference | Validation | Test |
|---|---|---|---|
| `espeak-ng:en-us` | 500 | 120 | 163 |
| 12 Piper reference voices (each) | 500 | 120 | 170 |
| `piper:en_GB-aru-medium#06` (held out) | 0 | 190 | 0 |
| `piper:en_GB-vctk-medium#p264` (held out) | 0 | 190 | 0 |
| `piper:en_GB-aru-medium#10` (held out) | 0 | 0 | 190 |
| `piper:en_GB-vctk-medium#p250` (held out) | 0 | 0 | 190 |

Each enrolled voice's validation and test counts include 20 OOV items. Each held-out voice has 150
in-vocabulary words and 40 OOV items (FR-224: fixed-role voices never reach the reference role, and
the dictionary builder ignores them even if one is put there).

**Trial denominators** (`build_trials`, vocabulary `phase2-v1`):

| Role | In-vocab, enrolled | In-vocab, unseen voices | In-vocab, Speech Commands | OOV synthetic | Non-speech synthetic | Real noise | Total |
|---|---|---|---|---|---|---|---|
| validation | 1,300 | 300 | 98 | 340 | 49 | 131 | 2,218 |
| test | 1,943 | 300 | 299 | 340 | 48 | 267 | 3,197 |

All synthetic unknowns (388 in the test role) and the real noise (267 in the test role) meet the
≥200 per-source minimum of SC-203.

## 6. Dictionary (T061)

`uv run pare dict build --split phase2-v3 --vocabulary phase2-v1 --id phase2-v1` was run twice,
into `data/dictionaries/` and into `out/dict-rebuild/`:

| Item | Build 1 | Build 2 |
|---|---|---|
| `content_sha256` | `sha256:11463865123786e07b8f325b2982867dc09d16e902f5753572ffb40258eb7a2c` | identical |
| `dictionary.json`, `templates.u8` | — | byte-identical (`cmp`) |
| Templates | 6,598 (6,500 synthetic + 98 Speech Commands; 130–133 per word) | same |
| Missing words, ignored samples | none, none | same |
| Size | 46 MB | same |
| Wall time | 88.2 s | 83.1 s |

**Cross-word near-duplicate check:** 260 candidates passed the segment-mean prefilter
(bound 59.54) and were compared by DTW against the threshold 17.30. That threshold is 0.5 × the
1st percentile of 429,396 same-word normalised distances. No duplicates were found.

## 7. Requirement status

| Requirement | Status |
|---|---|
| FR-012 (50 words × ≥10 voices × 10 unique realisations) | met: 13 voices × 50 × 10 |
| FR-203 (≥2 engines in reference) | met: Piper and eSpeak NG, each at full count |
| FR-204 (independent identities, ≤ half from one base model) | met: 13 identities, at most 2 from one base model |
| FR-205 (OOV and non-speech per source ≥200 in test) | met: 388 synthetic unknown, 267 real noise |
| FR-206 (Speech Commands roles by take) | met, with the duplicate takes noted in §3 |
| FR-224 (held-out voices fixed to one role) | met: 2 validation-only and 2 test-only voices |
| SC-201-human | BLOCKED, as required, until consented recordings exist (O-2) |
