# Phase 2 representation comparison (T069)

Run on 2026-12-06 on the reference machine (8 logical cores, `--jobs 8`), with the commands from
quickstart scenario 6. Everything is fixed across the four runs: split `phase2-v3`, test role,
dictionary `phase2-v1` (`sha256:11463865…7a2c`), matcher `pare-dtw-slope2-v1`, the same frontend,
the same trials (3,197 per condition) and the same scoring. Each representation's rejection rule
was fitted on the **validation** role only and then applied unchanged to the test role.
**Nothing was tuned on these test results.** The results are reported as measured, including the
weak ones.

## 1. Runs

| Representation | Rule (`data/rejection/…`) | τ_distance | τ_margin | Eval run |
|---|---|---|---|---|
| `primary:pxr` | `primary-pxr.json` | 73.435 | 0.0 | `phase2-v3.primary-pxr.test.2d9a9edeb09b` |
| `ablation:quantized-float` | `ablation-quantized-float.json` | 73.435 | 0.0 | `phase2-v3.ablation-quantized-float.test.62bd76388c60` |
| `baseline:float-logmel` | `baseline-float-logmel.json` | 73.413 | 0.0 | `phase2-v3.baseline-float-logmel.test.348a83aa01a8` |
| `baseline:waveform` | `baseline-waveform.json` | 25.091 | 0.0 | `phase2-v3.baseline-waveform.test.da6f3e7e6bde` |

The runs are in `out/eval/<representation>/<run_id>/`: `run.json`, `metrics.json`, `trials.jsonl`,
`confusion.csv`, `per_speaker.csv` and `tradeoff.csv`.

**Fit (validation role):** 1,838 eligible trials (1,398 in-vocabulary from enrolled voices and
Speech Commands, plus 440 unknown).

- The three log-Mel representations: 1,214 correct at top-1 (86.8%). After the rule, 7.6% of
  in-vocabulary trials are not recognised, and 42.5% of unknowns are rejected.
- Waveform: 507 correct at top-1. After the rule, 3.7% not recognised and 31.6% rejected.

For every representation the fitting target ("keep at most 3% of in-vocabulary trials
unrecognised") was not met. τ_distance alone already uses up that allowance, so the margin
threshold fitted to 0, and only the distance threshold rejects anything.

Wall time: about 4 min to fit and 20 min to evaluate for each log-Mel representation; 50 min to
fit and 43 min to evaluate for the waveform. That is 2 h 41 min in total.

## 2. Results (test role)

Each value is the point estimate with its 95% interval. The interval comes from a cluster
bootstrap over speakers; `run.json` also has the Wilson interval. **Unseen voices are only 2
identities in the test role**, so their bootstrap intervals are degenerate or very narrow and must
not be read as precise. The unseen voices are never in the dictionary (FR-224) and are reported
separately from the enrolled voices, as required.

**clean — Enrolled voices (synthetic)**

| Metric | primary:pxr | ablation:quantized-float | baseline:float-logmel | baseline:waveform |
|---|---|---|---|---|
| Top-1 | 95.4% [92.4–98.1] | 95.4% [92.4–98.1] | 95.4% [92.4–98.1] | 50.4% [41.6–58.4] |
| Top-3 | 98.1% [96.4–99.4] | 98.1% [96.4–99.4] | 98.1% [96.4–99.4] | 73.6% [64.0–82.0] |
| Recognised and correct | 94.8% [91.1–98.0] | 94.8% [91.1–98.0] | 94.8% [91.1–98.0] | 49.7% [40.7–57.7] |
| In-vocab false rejection | 1.6% [0.3–3.8] | 1.6% [0.3–3.8] | 1.6% [0.3–3.8] | 2.2% [0.3–4.5] |
| Unknown rejection | 46.1% [32.5–61.8] | 46.1% [32.5–61.8] | 46.1% [32.5–61.8] | 8.8% [0.4–20.9] |

**clean — Unseen voices (synthetic)**

| Metric | primary:pxr | ablation:quantized-float | baseline:float-logmel | baseline:waveform |
|---|---|---|---|---|
| Top-1 | 60.0% [51.3–68.7] | 60.0% [51.3–68.7] | 60.0% [51.3–68.7] | 12.7% [12.7–12.7] |
| Top-3 | 81.3% [81.3–81.3] | 81.3% [81.3–81.3] | 81.3% [81.3–81.3] | 26.3% [22.7–30.0] |
| Recognised and correct | 58.3% [49.3–67.3] | 58.3% [49.3–67.3] | 58.3% [49.3–67.3] | 12.0% [11.3–12.7] |
| In-vocab false rejection | 7.3% [4.7–10.0] | 7.3% [4.7–10.0] | 7.3% [4.7–10.0] | 6.7% [0.0–13.3] |
| Unknown rejection | 67.5% [60.0–75.0] | 67.5% [60.0–75.0] | 67.5% [60.0–75.0] | 1.2% [0.0–2.5] |

**clean — Speech Commands (supplementary human)**

| Metric | primary:pxr | ablation:quantized-float | baseline:float-logmel | baseline:waveform |
|---|---|---|---|---|
| Top-1 | 78.3% [68.1–85.9] | 78.3% [68.1–85.9] | 78.3% [68.1–85.9] | 30.4% [22.0–39.1] |
| Top-3 | 87.0% [79.5–92.9] | 87.0% [79.5–92.9] | 87.0% [79.5–92.9] | 48.8% [37.3–60.6] |
| Recognised and correct | 68.2% [55.5–78.0] | 68.2% [55.5–78.0] | 68.2% [55.5–78.0] | 26.8% [19.8–34.6] |
| In-vocab false rejection | 22.4% [15.3–31.2] | 22.4% [15.3–31.2] | 22.4% [15.3–31.2] | 12.7% [8.2–18.5] |

**clean — Real background noise**

| Metric | primary:pxr | ablation:quantized-float | baseline:float-logmel | baseline:waveform |
|---|---|---|---|---|
| Unknown rejection | 9.0% [0.0–26.9] | 9.0% [0.0–26.9] | 9.0% [0.0–26.9] | 73.8% [42.0–95.1] |

**white10db — Enrolled voices (synthetic)**

| Metric | primary:pxr | ablation:quantized-float | baseline:float-logmel | baseline:waveform |
|---|---|---|---|---|
| Top-1 | 6.7% [5.0–8.4] | 6.7% [5.0–8.4] | 6.7% [4.9–8.4] | 27.6% [20.6–33.6] |
| Top-3 | 14.8% [11.7–18.6] | 14.8% [11.7–18.6] | 14.8% [11.7–18.6] | 47.4% [37.5–56.0] |
| Recognised and correct | 5.9% [4.4–7.4] | 5.9% [4.4–7.4] | 5.9% [4.3–7.4] | 21.5% [15.4–27.4] |
| In-vocab false rejection | 11.4% [4.4–21.2] | 11.5% [4.4–21.2] | 11.4% [4.4–21.2] | 36.3% [18.8–54.4] |
| Unknown rejection | 11.0% [3.9–17.9] | 11.0% [3.9–17.9] | 11.0% [3.9–17.9] | 33.4% [17.5–48.7] |

**white10db — Unseen voices (synthetic)**

| Metric | primary:pxr | ablation:quantized-float | baseline:float-logmel | baseline:waveform |
|---|---|---|---|---|
| Top-1 | 6.7% [6.0–7.3] | 6.7% [6.0–7.3] | 6.7% [6.0–7.3] | 12.7% [10.0–15.3] |
| Top-3 | 16.7% [14.7–18.7] | 16.7% [14.7–18.7] | 16.3% [14.7–18.0] | 28.7% [28.0–29.3] |
| Recognised and correct | 5.7% [4.0–7.3] | 5.7% [4.0–7.3] | 5.7% [4.0–7.3] | 9.3% [6.0–12.7] |
| In-vocab false rejection | 12.0% [2.7–21.3] | 12.3% [3.3–21.3] | 12.0% [2.7–21.3] | 39.0% [31.3–46.7] |
| Unknown rejection | 11.2% [0.0–22.5] | 11.2% [0.0–22.5] | 11.2% [0.0–22.5] | 36.2% [27.5–45.0] |

**white10db — Speech Commands (supplementary human)**

| Metric | primary:pxr | ablation:quantized-float | baseline:float-logmel | baseline:waveform |
|---|---|---|---|---|
| Top-1 | 10.4% [5.5–18.1] | 10.4% [5.5–18.1] | 10.4% [5.5–18.1] | 15.1% [8.8–25.9] |
| Top-3 | 15.7% [10.0–25.4] | 15.7% [10.0–25.4] | 15.7% [10.0–25.4] | 25.1% [16.1–39.9] |
| Recognised and correct | 10.4% [5.5–18.1] | 10.4% [5.5–18.1] | 10.4% [5.5–18.1] | 7.0% [2.9–15.7] |
| In-vocab false rejection | 2.0% [0.3–4.6] | 2.0% [0.3–4.6] | 2.0% [0.3–4.6] | 84.3% [72.6–91.0] |

**white10db — Real background noise**

| Metric | primary:pxr | ablation:quantized-float | baseline:float-logmel | baseline:waveform |
|---|---|---|---|---|
| Unknown rejection | 7.9% [0.0–25.7] | 7.9% [0.0–25.7] | 7.9% [0.0–25.7] | 76.8% [44.9–96.6] |

**bg10db — Enrolled voices (synthetic)**

| Metric | primary:pxr | ablation:quantized-float | baseline:float-logmel | baseline:waveform |
|---|---|---|---|---|
| Top-1 | 9.5% [6.6–12.7] | 9.5% [6.6–12.7] | 9.5% [6.6–12.6] | 25.0% [18.9–30.4] |
| Top-3 | 20.6% [15.8–25.8] | 20.6% [15.8–25.8] | 20.6% [15.8–25.8] | 43.1% [34.3–51.0] |
| Recognised and correct | 7.3% [4.8–10.0] | 7.3% [4.8–10.0] | 7.2% [4.7–9.9] | 20.9% [14.9–26.6] |
| In-vocab false rejection | 17.7% [10.6–27.0] | 17.7% [10.6–27.0] | 17.8% [10.7–27.1] | 26.2% [12.9–40.2] |
| Unknown rejection | 19.8% [11.1–28.2] | 19.8% [11.1–28.2] | 19.8% [11.1–28.2] | 24.7% [10.4–37.8] |

**bg10db — Unseen voices (synthetic)**

| Metric | primary:pxr | ablation:quantized-float | baseline:float-logmel | baseline:waveform |
|---|---|---|---|---|
| Top-1 | 9.3% [8.7–10.0] | 9.3% [8.7–10.0] | 9.3% [8.7–10.0] | 10.3% [7.3–13.3] |
| Top-3 | 19.7% [17.3–22.0] | 19.7% [17.3–22.0] | 19.7% [17.3–22.0] | 29.0% [26.0–32.0] |
| Recognised and correct | 8.0% [6.0–10.0] | 8.0% [6.0–10.0] | 8.0% [6.0–10.0] | 8.7% [6.0–11.3] |
| In-vocab false rejection | 18.3% [8.0–28.7] | 18.3% [8.0–28.7] | 18.7% [8.0–29.3] | 24.0% [17.3–30.7] |
| Unknown rejection | 18.8% [7.5–30.0] | 18.8% [7.5–30.0] | 18.8% [7.5–30.0] | 20.0% [10.0–30.0] |

**bg10db — Speech Commands (supplementary human)**

| Metric | primary:pxr | ablation:quantized-float | baseline:float-logmel | baseline:waveform |
|---|---|---|---|---|
| Top-1 | 10.4% [5.7–18.8] | 10.4% [5.7–18.8] | 10.4% [5.7–18.8] | 11.0% [6.1–19.7] |
| Top-3 | 16.7% [10.9–26.9] | 16.7% [10.9–26.9] | 16.7% [10.9–26.9] | 20.4% [13.1–33.5] |
| Recognised and correct | 10.4% [5.7–18.8] | 10.4% [5.7–18.8] | 10.4% [5.7–18.8] | 7.7% [3.7–15.6] |
| In-vocab false rejection | 6.7% [3.9–10.1] | 6.7% [3.9–10.1] | 6.7% [3.9–10.1] | 65.2% [52.9–72.8] |

**bg10db — Real background noise**

| Metric | primary:pxr | ablation:quantized-float | baseline:float-logmel | baseline:waveform |
|---|---|---|---|---|
| Unknown rejection | 6.4% [0.0–20.8] | 6.4% [0.0–20.8] | 6.4% [0.0–20.8] | 73.4% [42.8–94.4] |

## 3. Findings

1. **PXR and log-Mel do well on clean audio from enrolled voices.** Top-1 is 95.4% and top-3
   98.1%, the same for all three log-Mel representations. These figures sit just above the
   SC-201-synthetic (≥95%) and SC-202 (≥98%) thresholds; the lower ends of the intervals are below
   both. The raw waveform does much worse: top-1 is 50.4%.
2. **Quantisation costs nothing measurable; serialisation costs nothing.**
   - Quantised float and full-precision float log-Mel make the same decision on all but 5 of the
     3,197 clean trials.
   - PXR and quantised float make the same decision on **all** 3,197 clean trials, with the same
     top-3 words and best templates.
   - In 175 clean trials a distance differs, by at most 0.0033. This is not serialisation loss.
     SC-101 shows the PXR round trip is exact. The ablation reads the float32 `.logmel.npy` cache
     (research R2-012). Float32 rounding can move a value across a gray-level boundary that the
     converter's float64 quantisation did not cross (for example 1 cell in
     `smp_06c0306a73862f51f5c2493caf`). The decision differences under noise (15 for white noise,
     6 for real noise, out of 3,197) have the same cause, plus the 16-bit WAV that the PXR path
     writes for a noisy input.
3. **Unseen voices drop sharply.** Top-1 is 60.0%, against 95.4% for enrolled voices; top-3 is
   81.3%. Speaker-independent recognition is Phase 3's subject. This is the measured starting
   point for it.
4. **Rejection is the main weakness (SC-203 fails).** On clean test audio, PXR rejects:
   - 46.1% of synthetic unknowns (OOV words and synthetic non-speech; the requirement is ≥90%);
   - 67.5% of the unseen voices' OOV words;
   - only 9.0% of real background noise, which is mostly accepted as some word.
   
   In-vocabulary false rejection is 1.6% for enrolled voices and 22.4% for Speech Commands. The
   normalised DTW distance separates "this word" from "another word" well. It does not separate
   "a known word" from "not a known word": the unknowns' best distances overlap the in-vocabulary
   ones, and the relative margin adds nothing at the fitted target.
5. **Added noise at 10 dB SNR collapses every log-Mel representation.**
   - Top-1 on enrolled voices falls to 6.7% with white noise and 9.5% with real noise.
   - The cause was measured on 20 test samples: the energy endpointer stops finding the word. The
     median speech span grows from 45.5 frames (the word) to 79.5 frames (the whole clip). The
     DTW then aligns noise frames against the clean templates' word edges.
   - The mixing itself was checked: signal power is averaged over the whole clip, silence
     included, so the SNR on the speech is if anything above 10 dB.
   - The waveform baseline degrades less (25–28% top-1), but from a much lower clean level.
   - SC-204 only requires this to be measured and reported, and no input crashed (0 crashes,
     0 refusals in every condition).
6. **Speech Commands (supplementary human, 35 shared words):** clean top-1 is 78.3% and top-3
   87.0%, with a 22.4% false-rejection rate. The rule was fitted mostly on synthetic validation
   trials, and these are real recordings of real speakers.

## 4. What these results do and do not support

- They support PXR as a lossless carrier of the quantised log-Mel for this recogniser. The
  difference between PXR and full-precision features is below anything these sample sizes can
  resolve.
- They do not show PXR beating log-Mel. PXR is a representation of the same features, and the
  results are what that predicts.
- They show the classical DTW recogniser meets the accuracy bar for enrolled synthetic voices in
  clean conditions. It is not yet usable as a recogniser of *whether* a known word was said, nor in
  noise.
- These results come from frozen test data that has now been seen. Any change to the endpointer,
  the rejection score or the fitting target must therefore be developed on validation data and
  evaluated on a **new** held-out split (constitution IV), not on `phase2-v3`'s test role.
  Candidate directions, none of them tried:
  - a noise-robust endpointer (an adaptive noise floor, or spectral flatness);
  - per-word or cohort-normalised distance thresholds;
  - a filler or garbage template set for unknowns;
  - mean normalisation of the log-Mel per utterance.
