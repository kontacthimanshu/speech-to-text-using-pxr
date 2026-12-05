# Phase 1 smoke corpus (T110)

Generated on 2026-12-05 from `configs/corpus/smoke-words.manifest.toml` (`smoke-words-v1`).

| Engine | Version | Voices (identity groups) | Synthetic clips |
|--------|---------|--------------------------|----------------:|
| Piper (`piper-tts`) | 1.9.0 | `libritts_r-spk0012`, `libritts_r-spk0105` (model `en_US-libritts_r-medium`) | 76 |
| eSpeak NG | 1.52.0 | `espeak-en-us-m3`, `espeak-en-us-f2` | 228 |

Augmentation (gain −6 dB; white noise at 20 dB and 10 dB SNR) adds 912 clips, for 1,216 accepted
samples: 0 quarantined, 0 invalid. Piper does not support pitch control, so each Piper voice has
one realisation per target and rate instead of three. The plan records that as `not_distinct`.
The word-initial `NG` target is reported as unsupported and is not generated.

Contents:

- `tts/`: the synthesis cache (request hash → WAV + JSON). `pare corpus generate
  configs/corpus/smoke-words.manifest.toml --cache-only` with `cache_root` set here replays the whole
  corpus with no engines installed. The gate's SC-107 collector does exactly that.
- `samples/`: the accepted sample records (FR-017 fields). Derived audio is not committed; it is
  rebuilt from the cache.

**Licences.**

- Piper voice: LibriTTS-R is CC BY 4.0. The model is fine-tuned from `lessac`, whose data is
  licensed for research use only. These clips are therefore **research-only (non-commercial)**.
  Replace them before any commercial use (`configs/rights/piper-voices.toml`).
- eSpeak NG is GPL-3.0 software; its synthesised output is not covered by that licence.
