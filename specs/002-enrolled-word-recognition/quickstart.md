# Quickstart: validate increment 002 (enrolled-speaker word recognition)

This is a validation guide: each scenario proves part of the spec. Commands follow
[contracts/cli.md](./contracts/cli.md). Expected outputs refer to
[contracts/recognition-result.md](./contracts/recognition-result.md) and
[contracts/gate-phase2.md](./contracts/gate-phase2.md).

## Prerequisites

- The increment 001 setup: `uv sync --frozen --all-extras`, and the pinned cssimg checkout
  (`tools/fetch_cssimg.py --verify`).
- For scenarios 3 to 7: Piper, eSpeak NG and the Phase 2 voice models in `models/piper/`
  (see `docs/provider-setup.md`), **or** the restored corpus bundle:

  ```bash
  pare corpus import --bundle corpus-bundles/phase2-v3
  ```

- For the human part of the gate: the cohort recordings (`docs/recording-guide.md`).

## 1. Test suite (offline, committed fixtures only)

```bash
uv run pytest -q
```

Expected: everything passes. The recognition tests use `fixtures/recognition/` (6 words ×
3 fake-provider voices), so neither Piper nor the network is needed.

## 2. Vocabulary

```bash
uv run pare vocab validate src/pare/vocabulary/data/phase2-v1.toml
uv run pare vocab show phase2-v1 --json
```

Expected:

- exit 0;
- 50 words;
- `human_sources` lists Speech Commands for 35 words and is empty for the 15 additions;
- adding a homophone (for example `four` and `for`) to a copy gives exit 2 with
  `E-VOCAB-HOMOPHONE`.

## 3. Build the corpus and freeze the split

```bash
uv run pare corpus plan configs/corpus/phase2-words.manifest.toml --json      # >= 5,000 reference items
for p in piper espeak-ng; do
  uv run pare corpus generate configs/corpus/phase2-words.manifest.toml --provider $p   # resumable
  uv run pare corpus generate configs/corpus/phase2-oov.manifest.toml   --provider $p
done
uv run pare corpus generate configs/corpus/phase2-noise.manifest.toml --provider noise
uv run pare corpus generate configs/corpus/phase2-words-espeak.manifest.toml --provider espeak-ng
uv run pare corpus import external/speech-commands-phase2 --kind human \
    --rights configs/rights/speech-commands.toml \
    --roles configs/corpus/phase2-speech-commands.selection.roles.json
uv run pare corpus segment-noise external/speech-commands-phase2/_background_noise_/*.wav \
    --rights configs/rights/speech-commands.toml
uv run pare corpus dedupe
uv run pare corpus validate
uv run pare corpus split --policy configs/splits/phase2.toml --id phase2-v3
uv run pare corpus freeze --split phase2-v3
uv run pare corpus audit --frozen phase2-v3
uv run pare corpus to-pxr --split phase2-v3
```

Expected:

- the plan has >= 5,000 reference items, >= 10 reference voices and 2 engines, plus 2
  validation-only and 2 test-only voices;
- after dedupe, every (voice, word) cell has 10 reference, 2 validation and 3 test syntheses, with
  unused spares marked `spare_unused`;
- duplicates are reported and not counted, and any cell left short is listed, never padded;
- the audit passes: no source recording, augmentation family or duplicate family crosses roles.

## 4. Build the dictionary twice (reproducibility)

```bash
uv run pare dict build --split phase2-v3 --id phase2-v1 --out data/dictionaries --json
uv run pare dict build --split phase2-v3 --id phase2-v1 --out out/dict-rebuild --json
uv run pare dict inspect data/dictionaries/phase2-v1.pxrdict
```

Expected:

- both builds print the same `content_sha256`;
- `inspect` verifies integrity;
- flipping one byte of `templates.u8` gives `E-DICT-HASH` (exit 2).

## 5. Fit the rejection rule on validation, then recognise one file

```bash
uv run pare reject fit --split phase2-v3 --dict data/dictionaries/phase2-v1.pxrdict --out data/rejection/pxr.json
uv run pare recognise path/to/house.wav --dict data/dictionaries/phase2-v1.pxrdict --rule data/rejection/pxr.json
uv run pare recognise fixtures/signals/silence-1s.wav --dict data/dictionaries/phase2-v1.pxrdict --rule data/rejection/pxr.json --json
```

Expected:

- `fit` uses only validation trials;
- the first `recognise` prints `recognised: "house"` with a ranked table and alignment;
- the silence input gives `"outcome": "rejected", "reason": "no_speech"`, exit 0;
- no output field mentions probability.

## 6. Evaluate and compare representations

```bash
for r in primary:pxr ablation:quantized-float baseline:float-logmel baseline:waveform; do
  uv run pare reject fit --split phase2-v3 --dict data/dictionaries/phase2-v1.pxrdict --representation $r --jobs 8 --out data/rejection/${r//:/-}.json
  uv run pare eval run --split phase2-v3 --dict data/dictionaries/phase2-v1.pxrdict --rule data/rejection/${r//:/-}.json \
      --role test --representation $r --conditions clean,white10db,bg10db --jobs 8 --out-dir out/eval/${r//:/-}
done
uv run pare eval compare out/eval/*/*/      # each run is in <out-dir>/<run_id>/
```

Expected:

- four labelled runs on the same trial set, each reporting enrolled-voice and unseen-voice
  results separately;
- the comparison shows top-1, top-3, unknown rejection and false rejection with intervals;
- PXR and quantised float make the same decision on every clean trial (serialisation adds no
  loss). Distances can differ in the last digits, because the ablation quantises the float32
  `.logmel.npy` cache: see `representation-results.md` §3.

## 7. Phase 2 gate

```bash
uv run pare gate run --phase 2 --out-dir out/gate-phase2
```

Expected:

- Phase 1 criteria re-checked and PASS;
- `SC-201-synthetic`, SC-202 to SC-205, SC-207 and SC-208 evaluated;
- `SC-201-human` is **BLOCKED** (exit 11) until ≥3 cohort speakers cover all 50 words. The report
  names the uncovered words.

After the cohort is imported (`pare corpus record-script` → recording → `pare corpus import
<dir> --kind human --rights <consent.toml>`), re-split, re-freeze and re-run. The previous frozen
split is kept, not overwritten.
