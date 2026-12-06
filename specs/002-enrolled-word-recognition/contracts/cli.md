# Contract: `pare` CLI additions (increment 002)

**Feature**: `002-enrolled-word-recognition` | **Status**: Normative for increment 002

Global options, streams, refusal format and exit codes are unchanged from
`specs/001-pare-acoustic-recognition/contracts/cli.md`. Every verb is a thin adapter over the
library ([python-api.md](./python-api.md)), and every verb supports `--json` (one object on stdout).

## 1. Vocabulary

### `pare vocab show [ID]`
Prints the words, pronunciations, confusable groups and human coverage per word. The default ID
comes from config `recognition.vocabulary`.

### `pare vocab validate <file.toml>`
Checks homophones, OOV disjointness, lexicon resolution and confusable references. Exit 0 or 2
(`E-VOCAB-*`).

## 2. Corpus additions

### `pare corpus record-script --speaker S --out DIR [--vocabulary ID] [--seed N]`
Writes `DIR/S/prompts.txt` (randomised order, 7 takes per word, plus OOV words and a silence
prompt), the empty `DIR/S/<word>/` folders and `DIR/S/README.md`. It records nothing.

### `pare corpus segment-noise <dir> --rights <rights.toml> [--seconds 1.0]`
Cuts long noise recordings into non-overlapping segments. The first third of each file gets the
validation role and the remaining two thirds the test role. They are registered as `non_speech`
samples.

The existing `corpus plan|generate|import|split|freeze|audit|export` verbs accept the Phase 2
manifests and the `grid_roles` split policy. `corpus import --kind human` validates the cohort
layout and reports missing takes per speaker and word.

## 3. Dictionary

### `pare dict build --split ID [--vocabulary ID] [--id DICT_ID] [--out DIR] [--partial]`
Builds `<DIR>/<DICT_ID>.pxrdict/` from the reference-role samples of a frozen split, reading
decoded PXR only. Voices with a fixed validation or test role (FR-224) never contribute. Prints `dictionary_id`, `content_sha256`, `n_templates` and the per-word template
counts. Refusals:

- `E-DICT-SPLIT`: split not frozen, or compromised;
- `E-DICT-MISSING-WORD`: a vocabulary word has no template, unless `--partial`;
- `E-DICT-CROSSDUP`: near-duplicate templates of different words;
- `E-LIMIT-*`: resource limits exceeded.

### `pare dict inspect <dict>`
Shows the header, counts per word, voice and source, and verifies integrity (`E-DICT-HASH`,
`E-DICT-VERSION`).

## 4. Recognition: audio to word

### `pare recognise <wav|m4a|pxr> --dict <dict> [--rule <rule.json>] [--matcher ID] [--sidecar FILE] [--top N] [--alignment-png FILE]`
- **WAV input**: converted with the Phase 1 pipeline into a temporary output directory (or
  `--keep-pxr DIR`). Recognition then reads only the PXR and sidecar.
- **M4A input** (AAC or ALAC; needs the optional `m4a` extra, `uv sync --extra m4a`): decoded once
  to a float WAV at its own rate and channel count, then handled exactly like a WAV input. The
  container is forced to MP4, other codecs are refused (`E-AUDIO-UNSUPPORTED-FORMAT`), a corrupt
  file is refused (`E-AUDIO-DECODE`) and a missing extra is a configuration error
  (`E-AUDIO-DECODER-MISSING`, exit 4). Added during implementation, 2026-12-06.
- **PXR input**: the sidecar is optional. Without it, the result is flagged `timing_unknown`.
- **Output**: the RecognitionResult ([recognition-result.md](./recognition-result.md)). The human
  output shows the outcome line first, then the ranked table:

```text
recognised: "house"   (distance 0.412, margin 18.3% over "mouse")
rank  word    distance  best template
1     house   0.412     house/piper-norman/…
2     mouse   0.488     mouse/piper-joe/…
3     hat     0.523     hat/piper-mike/…
```

`--rule` defaults to config `recognition.rejection_rule`. Without a rule, the outcome is never
`recognised` (data-model §6). `recognised`, `uncertain` and `rejected` all exit 0. Invalid input
exits 2.

### `pare recognise-batch <list.jsonl|dir> --dict <dict> [--rule FILE] [--out results.jsonl] [--jobs N]`
Processes inputs in a deterministic order and writes one result per line. Exit 0 only when every
item produced a result.

## 5. Rejection

### `pare reject fit --split ID --dict <dict> [--vocabulary V] [--matcher ID] [--representation primary:pxr] [--out rule.json] [--jobs N]`
Fits τ_distance and τ_margin on the **validation** role only (research R2-008), and writes the
rule and the trade-off curve next to it as `<rule-stem>.tradeoff.csv`, with columns `threshold`,
`unknown_rejection` and `invocab_false_rejection`. The stem prefix keeps two rules in one folder
from overwriting each other's curves (clarified during implementation, 2026-12-05). The default
`--out` is `<data_root>/rules/<split>.<matcher>.<representation>.json`. Refuses any trial from the
test role (`E-REJECT-SPLIT`). `--jobs N` scores the trials in N worker processes; the rule is
identical whatever N is (added during implementation, 2026-12-06).

### `pare reject show <rule.json>`
Shows thresholds, fitting target, data hash and state (`fitted` or `frozen`).

## 6. Evaluation

### `pare eval run --split ID --dict <dict> --rule <rule.json> [--role test|validation] [--representation R] [--conditions clean,white10db,bg10db] [--out-dir DIR]`
Runs every trial of the role and writes the EvalRun files (data-model §7). The representation is
one of:

- `primary:pxr` (default)
- `ablation:quantized-float`
- `baseline:float-logmel`
- `baseline:waveform`

Baselines need their own fitted rule (same procedure, same validation trials). A rule for a
different representation gives `E-REJECT-MISMATCH`.

### `pare eval compare <run-dir>...`
Shows a side-by-side table of the representations, with differences and intervals. Refuses runs
whose split hash or trial set differ (`E-EVAL-INCOMPARABLE`).

## 7. Benchmark and gate

### `pare bench recognise [--dict <dict>] [--repeat N]`
Measures WAV-to-result latency (warm-up 1, default repeat 20, fresh process) on the declared
workload, reported as p50/p95 and peak RSS.

### `pare gate run --phase 2 [--gate-config configs/gates/phase2.toml] [--out-dir DIR]`
Exit codes as in Phase 1: 0 PASS, 10 FAIL, 11 BLOCKED.

## 8. New refusal codes

| Code | Meaning |
|---|---|
| `E-VOCAB-HOMOPHONE`, `E-VOCAB-REF`, `E-VOCAB-OOV` | Vocabulary validation |
| `E-DICT-SPLIT`, `E-DICT-MISSING-WORD`, `E-DICT-CROSSDUP`, `E-DICT-HASH`, `E-DICT-VERSION`, `E-DICT-CONFIG` | Dictionary build and load (`E-DICT-CONFIG`: feature config of input ≠ dictionary) |
| `E-REJECT-SPLIT`, `E-REJECT-MISMATCH` | Rejection rule fitting and application |
| `E-EVAL-INCOMPARABLE` | Comparison of runs with different trials |
| `E-LIMIT-DICT`, `E-LIMIT-INPUT`, `E-LIMIT-DTW` | Resource limits (FR-216) |
