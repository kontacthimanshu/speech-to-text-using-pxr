---
id: "0003"
title: "Download 11 additional Piper voice models for the Phase 2 corpus"
status: ACCEPTED
decision: "download"
decided_by: "project owner (answer given in the Claude Code session of 2026-12-05)"
date: "2026-12-05"
---

# Decision 0003: Phase 2 voice download (owner item O-1)

## Context

FR-203 requires at least 10 distinct reference voices from at least 2 engines, with no base model
supplying more than half of them. Only one Piper model was installed, together with eSpeak NG.
Research R2-003 found 11 more English Piper voices whose dataset licence and fine-tuning parent
both clearly allow research use. This meets the licence rule approved under ADR 0002. The download
was larger than the "few models" approved for Phase 1, so ADR 0002 reserved it for the owner.

## Owner's answer (verbatim, 2026-12-05)

> "Can I download the 11 voices now? Then corpus generation, which takes about 2 hours, can run
> while I build US1 and US2." : Yes you can do this.

## Decision

The following models are downloaded from `rhasspy/piper-voices` at a pinned repository revision
into the git-ignored `models/piper/`:

- en_US-ljspeech-medium
- en_US-kristin-medium
- en_US-norman-medium
- en_US-john-medium
- en_US-joe-medium
- en_US-mike-medium
- en_US-sam-medium
- en_US-hifi_tts_92-medium
- en_GB-vctk-medium
- en_GB-aru-medium
- en_GB-northern_english_male-medium

Together they total about 724 MB.

Each file is checked against the size and MD5 published in `voices.json`. Its SHA-256 is recorded
in `models/piper/phase2-voices.lock.json`, which is copied to
`configs/voices/phase2-voices.lock.json` so that the pin is committed.

## Consequences

- With eSpeak NG, 13 reference voice identities can be built (R2-003). The models are not
  committed.
- Corpus generation can start once the Phase 2 manifest grid support (tasks T048–T057) is
  implemented. Downloading the models does not by itself generate the corpus.
