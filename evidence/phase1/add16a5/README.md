# Phase 1 result, one page

**Outcome: PASS, approved** ([APPROVAL.md](APPROVAL.md)). Clean checkout of `add16a5`,
2026-12-05, on the reference machine (Windows 11, 8 logical cores, 1 BLAS thread,
Python 3.14.6).

## What Phase 1 proves

A WAV becomes a PXR acoustic image, and that image is a perfect, verifiable container. Every
step is reproducible, hostile input is refused safely, and everything runs offline.

| Criterion | Question | Result |
|-----------|----------|--------|
| SC-101 | Does PXR give back exactly the pixels it was given? | **2,020 / 2,020** exact, byte-identical to the original cssimg codec |
| SC-102 | Are broken or hostile WAV/PXR files refused safely? | **34 / 34** refused with the right error code |
| SC-103 | Do known tones land in the right frequency band? | **6 / 6** |
| SC-104 | Is timing (duration, frame times) recoverable? | **16 / 16** |
| SC-105 | Does the same input always give identical files? | **16 / 16** |
| SC-106 | Is 8-bit quantisation error within its theoretical bound? | max 0.001961 ≤ 0.001961 (1/510) over 111,360 values |
| SC-107 | Do the speech smoke corpus and integration suites work? | PASS: 304 synthetic clips, 4 voices, 2 engines, replayed offline |
| SC-070 | Do all tests pass, with enough coverage? | **610 / 610**; core 98.2% line, 93.5% branch; project 93.8% line |
| SC-071 | Does it really stay offline? | 4 / 4 checks |
| SC-072 | Is the data licensed and intact? | 4 / 4 checks, including 20 human clips from 5 speakers (CC BY 4.0) |
| SC-073 | Are non-PXR baselines reported alongside? | yes, 16 conversions |
| SC-074 | Is speed and memory within 10% of the accepted baseline? | p95 12.1 ms (0.74× baseline), RSS 121.9 MB (0.99×) |
| SC-075 | Is the report itself well-formed? | yes |
| GOV-001 | Are scope and codec decisions recorded? | yes: scope approved, codec option A |
| SC-076 | Formal approval | approved under delegation |

## Honest weaknesses (from the report)

- **PXR is not always smaller.** For very short clips (25–35 ms) the PXR text is larger than the
  raw float32 features (461 B vs 320 B). It is smaller for normal-length speech.
- **Encoding is slower than feature extraction** on most fixtures, because each document is
  decoded again to verify it. Conversion still runs about 100× faster than real time.
- **8-bit quantisation is lossy** with respect to the float features, and PXR never preserves the
  waveform.
- The smoke corpora are small (4 synthetic voices, 5 human speakers). They are enough to prove the
  pipeline works, but far below what recognition phases need.
- The Piper voices are **research-only** (parent model licence). Replace them before any
  commercial use.

## What comes next

Phase 2: word recognition for an enrolled speaker. This means the 50-word, 10-voice corpus,
template dictionaries, DTW matching, and explicit "unknown" rejection, measured against raw-waveform
and float log-Mel baselines.
