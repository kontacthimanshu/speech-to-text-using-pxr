# Recording guide for the human cohort (Phase 2, owner item O-2)

The Phase 2 gate reports synthetic and human results separately. The human part of SC-201 needs
at least **3 consenting speakers**, each with at least **3 held-out recordings of every vocabulary
word**. Speech Commands covers only 35 of the 50 words, so until cohort recordings exist the
human part of SC-201 stays **BLOCKED**. It is never replaced by synthetic audio, and the word list
is never shrunk to make it pass.

This guide is for the project owner, who recruits the speakers. It takes about 20–25 minutes per
speaker.

## 1. What each speaker records (research R2-004)

| Prompt | Takes | Used for |
|---|---|---|
| each of the 50 vocabulary words | 7 | takes 1–2 reference, 3 validation, 4–6 test, 7 spare |
| 10 out-of-vocabulary words | 2 each | test (rejection of unknown words) |
| room silence | 1 clip of about 10 s | test (rejection of non-speech) |

That is 371 short clips per speaker. Prompts come in a seeded random order, so tiredness or
drift does not affect one word more than another.

## 2. Make the prompt lists and folders

```sh
uv run pare corpus record-script --speakers spk01,spk02,spk03 --out recordings/cohort
```

This writes:

- `recordings/cohort/record-plan.json`: the plan (`corpus import` reads it);
- `recordings/cohort/<speaker>/prompts.txt`: the numbered prompt list for each speaker;
- `recordings/cohort/<speaker>/<word>/`: one folder per word, plus `_silence/`.

`recordings/` is git-ignored. Speaker ids are pseudonymous: use `spk01`, `spk02`, and so on, never
names.

## 3. Record

- Any phone or computer recorder that saves **WAV** works. Mono, 16 kHz or higher is ideal; PARE
  resamples and down-mixes.
- Use a quiet room. Keep the microphone about 20–30 cm from the mouth. Say each word once per
  clip, naturally, as in conversation, with a short pause before and after.
- Save each take as `<speaker>/<word>/<take>.wav`, exactly as `prompts.txt` shows (for example
  `spk01/house/3.wav`). Room silence goes to `spk01/_silence/1.wav`.
- If a take is bad (cough, clipping, wrong word), record it again under the same name.

## 4. Consent and privacy (`docs/data-governance.md`)

- Before recording, each speaker reads and accepts the consent scope in
  `configs/rights/cohort-consent.template.toml`. Research use only, no redistribution, no voice
  cloning, and withdrawal at any time deletes their recordings.
- Copy the template once per speaker (for example `consent-spk01.toml`), fill in the date, and set
  `rights_status = "approved"` only when the signed consent is on file. Keep the signed form outside
  the repository. The record holds no names.
- Recordings and transcripts are personal data. They stay under the git-ignored data root and
  `recordings/`. They are never committed, never logged, and never put into export bundles
  without the speaker's consent scope allowing it.
- Withdrawal: delete the speaker's folder and samples (`pare convert --retention
  delete_after_features` semantics apply). The deleted hashes are registered so the audio is never
  silently re-imported.

## 5. Check and import

```sh
# per speaker: checks the folder against the plan (missing or extra takes are reported)
uv run pare corpus import recordings/cohort --kind human --rights configs/rights/consent-spk01.toml
```

The importer refuses a folder with takes that are not in the plan, and lists missing takes. Each
take gets its role from the plan (`grid_role`), and its trial source is `human_cohort`.

Afterwards, rebuild the split, dictionary and evaluation (see `quickstart.md` in
`specs/002-enrolled-word-recognition/`). The gate then reports the human part of SC-201 from the
cohort.
