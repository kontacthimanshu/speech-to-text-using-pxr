# DSP reference: WAV → log-Mel → grayscale → PXR (`pare-logmel-ref-v1`)

This document restates research decisions R-004–R-006 as implemented in `src/pare/audio`,
`src/pare/features`, `src/pare/quantize` and `src/pare/pxr/acoustic.py`. The configuration is
`configs/features/pare-logmel-ref-v1.toml`; its canonical-JSON SHA-256 is recorded in every sidecar.

> **What is exact and what is lossy.** WAV → PXR is **lossy**: the STFT discards phase, the Mel
> filterbank merges frequency bins and the 256-level quantisation rounds every value. PXR → matrix
> is **exact**: every pixel decodes to exactly the value written, and the sidecar recovers the dB
> scale and frame timing. Exact PXR reconstruction is not waveform reversibility, and neither
> implies correct recognition.

## 1. Input validation and normalisation (R-004)

| Rule | Value |
|------|-------|
| Accepted | RIFF/WAVE PCM 8 (unsigned), 16, 24, 32-bit; IEEE float 32/64; `WAVE_FORMAT_EXTENSIBLE` wrapping those |
| Limits (checked from headers before reading samples) | ≤ 64 MiB, ≤ 40.0 s, 1–8 channels, 8 000–192 000 Hz, estimated working memory ≤ 512 MiB |
| Integer scaling | 8-bit `(u − 128)/128`; 16-bit `/32768`; 24-bit `/2^23`; 32-bit `/2^31` |
| Downmix | Arithmetic mean of channels |
| Resampling | `scipy.signal.resample_poly(x, up, down, window=("kaiser", 5.0))`, `up/down = 16000/rate` reduced by `gcd` (44 100 Hz → 160/441); 16 kHz input is passed through unchanged |
| Gain, DC removal, trimming | None in the reference configuration |
| Canonical PCM16 | `clip(round_half_even(x · 32768), −32768, 32767)`, little-endian; saturated samples are counted. A 16-bit 16 kHz mono input reproduces its own payload bytes |
| Duration | `original_frames / original_rate`, kept separately from the resampled length |
| Quality flags (informational) | `silent` (peak ≤ 1e-6), `low_amplitude` (peak < −50 dBFS), `clipped` (≥ 2 samples with \|x\| ≥ 0.999), `dc_offset` (\|mean\| > 0.1) |

## 2. Framing and STFT (R-005)

* Periodic Hann window, length 400: `w[k] = 0.5 − 0.5 cos(2πk/400)`.
* Hop 160, no centring. Frame `t` covers samples `[160t, 160t + 400)`.
* Frame count `T = 1` if `N ≤ 400`, else `1 + ⌈(N − 400)/160⌉`. The signal end is zero-padded by
  `400 + (T − 1)·160 − N` samples (recorded as `padded_samples_at_end`).
* 512-point rFFT → 257 bins, 31.25 Hz apart.
* Power `P = |X|² / (Σw)²`. A full-scale on-bin sine therefore peaks at `20·log10(1/2) ≈ −6.02 dB`
  (the documented scaling constant).

## 3. Mel filterbank (R-005)

* HTK scale `mel(f) = 2595·log10(1 + f/700)`, inverse `700·(10^(m/2595) − 1)`.
* 80 triangular filters with edges equally spaced in Mel between 0 and 8 000 Hz (82 edge points).
* Unit peak height (no area normalisation): wider high-frequency filters gather more bins, so a
  flat spectrum yields about 12 dB more raw Mel energy in band 79 than in band 0.
* Every filter has nonzero total weight (validated when the config is loaded).
* `dB = 10·log10(max(P_mel, 1e-10))`, so the floor is −100 dB.

## 4. Grayscale mapping `pare-gray-fixed-v1` (R-006)

* Fixed range, never per utterance: `L = clip(dB, −100, 0)`, `v = round_half_even(255·(L + 100)/100)`.
* Values below −100 dB or above 0 dB are saturated and counted (`below_floor_count`,
  `above_ceiling_count`) and excluded from the error bound.
* In-range error is at most `0.5/255` of the normalised range (≈ 0.196 dB); quantisation step
  ≈ 0.392 dB.
* Inverse used for reconstruction: `dB̂ = −100 + 100·v/255`.

## 5. Orientation and PXR encoding

* The PXR document is `PXR1`, `<T>,80`, `RGB`, Readable profile, with `R = G = B = v`.
* Cell `(x, y)` holds frame `t = x` and Mel band `m = 79 − y`: row 0 is the highest band.
* In memory, `FloatLogMel.db` and `DecodedPxrMatrix.gray` are `[n_mels, n_frames]` with row `m` =
  band `m` (rows are reversed only at the PXR boundary).
* Frame start `160t/16000` s, frame centre `(160t + 200)/16000` s. `original_duration_s` comes from
  the recording and cannot be derived from `T`.
* The native writer produces the same bytes as the pinned cssimg reference (golden set and the
  ≥ 1 000-matrix differential suite); see `docs/pxr-integration.md`.
