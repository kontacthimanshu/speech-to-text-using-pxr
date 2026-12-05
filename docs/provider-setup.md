# Synthesis providers and the human fixture: setup

PARE's corpus factory runs offline. Routine tests replay cached assets (`--cache-only`) and never
start a speech engine or open a socket. Generating the committed smoke corpus (task T110) and
fetching the human fixture (task T074) are one-time maintainer steps described here.

## 1. eSpeak NG (formant synthesis, GPL-3.0)

| Platform | Install |
|----------|---------|
| Windows | Install the MSI from <https://github.com/espeak-ng/espeak-ng/releases> and add `C:\Program Files\eSpeak NG` to `PATH` |
| Ubuntu/Debian | `sudo apt install espeak-ng` |
| macOS | `brew install espeak-ng` |

Check it with `espeak-ng --version`. PARE records that line as `provider_version` on every sample.
Voices used: `en-us+m3` and `en-us+f2` (`configs/voices/espeak-ng.toml`). eSpeak NG accepts
explicit phoneme input. PARE sends `[[...]]` mnemonics taken from the inventory's `espeak` column
when a target's text is written as `[[...]]`.

## 2. Piper (neural TTS) and voice models

1. Install the `piper` executable, either a release binary from <https://github.com/rhasspy/piper/releases>
   or `uv tool install piper-tts`, and make sure `piper --version` works.
2. Download the voice files `en_US-libritts_r-medium.onnx`, `.onnx.json` and `MODEL_CARD` from
   <https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/libritts_r/medium> into
   `models/piper/`, or point `providers.piper.model_dir` in `pare.toml` at their folder.
3. **Review the licence.** Read the `MODEL_CARD`, confirm the dataset licence and attribution,
   then change `rights_status` from `pending` to `approved` in `configs/voices/piper.toml` and
   `configs/rights/piper-voices.toml`. Until then PARE refuses every manifest that uses these
   voices (`E-MANIFEST-VOICE`). That is deliberate (FR-020): only reviewed voices may generate.

   **Review outcome (2026-12-05, under ADR 0002):** approved for research use only. The
   `en_US-libritts_r-medium` card names LibriTTS-R (CC BY 4.0), but the model is fine-tuned from
   `en_US-lessac-medium`. The lessac data is under the Blizzard 2013 Lessac Research Licence:
   research purposes only, commercial use (including speech-recognition products) excluded, and
   silent on derived models. The rights record therefore carries
   `consent_scope = "research-only (non-commercial)…"`. Replace the Piper smoke fixtures before any
   commercial use.

   Installed and tested here: `uv tool install piper-tts` (1.9.0; its CLI accepts the flags PARE
   sends) and eSpeak NG 1.52.0 via `winget install eSpeak-NG.eSpeak-NG`. Add
   `C:\Program Files\eSpeak NG` to `PATH`.

The two Piper speakers (`#spk0012`, `#spk0105`) share `base_model_id`, so they are never counted as
independent engines. Whether they count as distinct voice identities is a curator decision,
recorded in `identity_group`.

Example `pare.toml` entries:

```toml
[providers.piper]
executable = "piper"          # or a relative path to the binary
model_dir = "models/piper"
timeout_s = 30

[providers.espeak-ng]
executable = "espeak-ng"
```

## 3. Generating the committed smoke corpus (T110)

```sh
uv run pare corpus plan configs/corpus/smoke-words.manifest.toml
uv run pare corpus generate configs/corpus/smoke-words.manifest.toml --provider piper
uv run pare corpus generate configs/corpus/smoke-words.manifest.toml --provider espeak-ng
uv run pare corpus validate              # review quarantines before committing
```

Copy the cache (`data/cache/tts/`), sample records (`data/corpus/samples/`), audio
(`data/corpus/audio/`) and run records into `fixtures/speech-smoke/`. Record both engine versions
in `fixtures/speech-smoke/README.md`. After that, `pare corpus generate ... --cache-only` reproduces
the corpus with no engines installed, and `tests/e2e/test_corpus_smoke.py::test_committed_smoke_corpus`
stops reporting BLOCKED.

## 4. Speech Commands subset (T074)

This is a network-enabled maintainer step. It is disabled unless the config enables the network
**and** the command line allows it:

```toml
# pare.toml
[network]
enabled = true
```

```sh
uv run pare --allow-network corpus fetch-speech-commands --out fixtures/human/speech-commands-subset --max-clips 20
```

The command streams the v0.02 archive and stops once it has at most 20 clips, one per speaker per
word, from at least 4 speakers. It writes `ATTRIBUTION.md` (CC BY 4.0, citation, source URL,
original file names, SHA-256 of each clip). Commit the folder, then set `network.enabled = false`
again. Import it with:

```sh
uv run pare corpus import fixtures/human/speech-commands-subset --rights configs/rights/speech-commands.toml --kind human
```

## 5. Recording versions

`pare env fingerprint --out artifacts/env.json` records `piper_version` and `espeak_ng_version`
alongside the Python, NumPy, SciPy and BLAS versions. Gate reports include that fingerprint.
