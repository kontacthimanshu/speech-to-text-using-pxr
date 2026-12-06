# Representation comparison (Phase 2, research R2-012)

Identical trials: `sha256:b7d49cdcdc06305ed8ca0988d6b3f17f7825df62a21f1a26917bc82f18fe101f` (test role), same matcher, frontend and rejection-fitting procedure. Each representation has its own rule, fitted on the same validation trials.

| Condition | Source | Metric | n | primary:pxr | ablation:quantized-float | baseline:float-logmel | baseline:waveform |
|---|---|---|---|---|---|---|---|
| clean | human_supplementary | top1 | 299 | 78.26% [73.2, 82.6] | 78.26% [73.2, 82.6] | 78.26% [73.2, 82.6] | 30.43% [25.5, 35.9] |
| clean | human_supplementary | top3 | 299 | 86.96% [82.7, 90.3] | 86.96% [82.7, 90.3] | 86.96% [82.7, 90.3] | 48.83% [43.2, 54.5] |
| clean | human_supplementary | invocab_false_rejection | 299 | 22.41% [18.0, 27.5] | 22.41% [18.0, 27.5] | 22.41% [18.0, 27.5] | 12.71% [9.4, 17.0] |
| clean | human_supplementary | recognised_and_correct | 299 | 68.23% [62.7, 73.2] | 68.23% [62.7, 73.2] | 68.23% [62.7, 73.2] | 26.76% [22.1, 32.0] |
| clean | human_supplementary | unknown_rejection | 0 | - | - | - | - |
| clean | real_noise | top1 | 0 | - | - | - | - |
| clean | real_noise | top3 | 0 | - | - | - | - |
| clean | real_noise | invocab_false_rejection | 0 | - | - | - | - |
| clean | real_noise | recognised_and_correct | 0 | - | - | - | - |
| clean | real_noise | unknown_rejection | 267 | 8.99% [6.1, 13.0] | 8.99% [6.1, 13.0] | 8.99% [6.1, 13.0] | 73.78% [68.2, 78.7] |
| clean | synthetic | top1 | 1943 | 95.42% [94.4, 96.3] | 95.42% [94.4, 96.3] | 95.42% [94.4, 96.3] | 50.39% [48.2, 52.6] |
| clean | synthetic | top3 | 1943 | 98.10% [97.4, 98.6] | 98.10% [97.4, 98.6] | 98.10% [97.4, 98.6] | 73.65% [71.6, 75.6] |
| clean | synthetic | invocab_false_rejection | 1943 | 1.65% [1.2, 2.3] | 1.65% [1.2, 2.3] | 1.65% [1.2, 2.3] | 2.16% [1.6, 2.9] |
| clean | synthetic | recognised_and_correct | 1943 | 94.80% [93.7, 95.7] | 94.80% [93.7, 95.7] | 94.80% [93.7, 95.7] | 49.67% [47.4, 51.9] |
| clean | synthetic | unknown_rejection | 308 | 46.10% [40.6, 51.7] | 46.10% [40.6, 51.7] | 46.10% [40.6, 51.7] | 8.77% [6.1, 12.5] |
| clean | synthetic_unseen | top1 | 300 | 60.00% [54.4, 65.4] | 60.00% [54.4, 65.4] | 60.00% [54.4, 65.4] | 12.67% [9.4, 16.9] |
| clean | synthetic_unseen | top3 | 300 | 81.33% [76.5, 85.3] | 81.33% [76.5, 85.3] | 81.33% [76.5, 85.3] | 26.33% [21.7, 31.6] |
| clean | synthetic_unseen | invocab_false_rejection | 300 | 7.33% [4.9, 10.9] | 7.33% [4.9, 10.9] | 7.33% [4.9, 10.9] | 6.67% [4.4, 10.1] |
| clean | synthetic_unseen | recognised_and_correct | 300 | 58.33% [52.7, 63.8] | 58.33% [52.7, 63.8] | 58.33% [52.7, 63.8] | 12.00% [8.8, 16.2] |
| clean | synthetic_unseen | unknown_rejection | 80 | 67.50% [56.6, 76.8] | 67.50% [56.6, 76.8] | 67.50% [56.6, 76.8] | 1.25% [0.2, 6.7] |

Intervals: Wilson 95%. Differences are relative to the first column.

Serialisation check (`primary:pxr` vs `ablation:quantized-float`, clean): 0 trial(s) differ.
