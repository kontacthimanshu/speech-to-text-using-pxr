# Gate report: phase2 (phase 2)

**Status: FAIL** - awaiting owner: SC-076

A PASS with criteria awaiting the owner means the evidence is complete, not that the phase is complete; only the project owner approves phase completion.

| Field | Value |
|-------|-------|
| gate_version | 1.0.0 |
| gate_sha256 | `sha256:cc75b43e2b72e2f0e63a83ed5d10b0fc05ab8fc5b6d3ed6bb05b3c190d0b8380` |
| generated_at | 2026-12-06T13:09:47Z |
| revision | `3d629785e50e0cfcad02a90305cb0808c817c95241a81378a36f55570d1d3615` dirty=false |
| cssimg_commit | `876c7ce6361732a84136ca0c8383f298a4b4682e` |
| env_fingerprint_id | `sha256:cd9fa29dce91ca84bcd6cf3ee9ef1009ad0866153a9c53991ab246fc77f369bb` |
| feature_config | pare-logmel-ref-v1 `sha256:7099c9cb3da8c005b22109279587ddc79c8974257ce7d7f5c52512650e0d2af2` |

## Criteria

| Criterion | Requirements | Status | Metric | Observed | Numerator | Denominator | Threshold | Uncertainty | Reason |
|---|---|---|---|---|---|---|---|---|---|
| SC-101 | FR-005, FR-006 | PASS | exact_roundtrip_rate | 1.0 | 2020 | 2020 | == 1.0 | clopper_pearson_95 [0.998175, 1.0] | - |
| SC-102 | FR-001, FR-002 | PASS | fixture_outcome_rate | 1.0 | 34 | 34 | == 1.0 | clopper_pearson_95 [0.897182, 1.0] | - |
| SC-103 | FR-003 | PASS | tone_localized_rate | 1.0 | 6 | 6 | == 1.0 | clopper_pearson_95 [0.540742, 1.0] small sample | - |
| SC-104 | FR-004, FR-007, FR-008 | PASS | timing_correct_rate | 1.0 | 16 | 16 | == 1.0 | clopper_pearson_95 [0.794093, 1.0] small sample | - |
| SC-105 | FR-003, FR-049 | PASS | deterministic_rate | 1.0 | 16 | 16 | == 1.0 | clopper_pearson_95 [0.794093, 1.0] small sample | - |
| SC-106 | FR-009 | PASS | max_abs_error_normalized_in_range | 0.0019605027299779143 | - | 111360 | <= 0.00196078431372549 | - | - |
| SC-107 | FR-009, FR-011, FR-018, FR-053 | PASS | smoke_and_integration_passed | true | - | - | == true | - | - |
| SC-070 | FR-050, FR-051, FR-052, FR-056 | PASS | tests_failed | 0 | - | 1174 | == 0 | - | - |
| SC-070 / core_line | | PASS | core_line | 0.9703 | - | 3942 | >= 0.9 | - | - |
| SC-070 / core_branch | | PASS | core_branch | 0.8938 | - | 904 | >= 0.85 | - | - |
| SC-070 / project_line | | PASS | project_line | 0.9371 | - | 9924 | >= 0.85 | - | - |
| SC-071 | FR-008, FR-033, FR-048 | PASS | offline_checks_rate | 1.0 | 4 | 4 | == 1.0 | clopper_pearson_95 [0.397635, 1.0] small sample | - |
| SC-072 | FR-017, FR-018, FR-020, FR-021, FR-022, FR-023 | PASS | integrity_checks_rate | 1.0 | 4 | 4 | == 1.0 | clopper_pearson_95 [0.397635, 1.0] small sample | - |
| SC-075 | FR-055, FR-058 | PASS | report_contract_ok | true | - | - | == true | - | - |
| GOV-001 | FR-059, FR-060 | PASS | owner_decision_accepted | true | - | - | == true | - | - |
| SC-076 | FR-060 | PENDING_OWNER | - | - | - | - | - | - | awaiting explicit project-owner approval (FR-060) |
| SC-201-synthetic | FR-028, FR-029, FR-204, FR-213, FR-222 | PASS | top1_synthetic | 0.954195 | 1854 | 1943 | >= 0.95 | clopper_pearson_95 [0.943932, 0.963056] | - |
| SC-201-synthetic / synthetic_voices_covering | | PASS | synthetic_voices_covering | 12 | - | - | >= 5 | - | - |
| SC-201-human | FR-028, FR-029, FR-202, FR-206, FR-222 | BLOCKED | top1_human_cohort | - | - | - | >= 0.95 | - | top1_human_cohort: human cohort: 0 of 3 speakers cover all 50 words with >= 3 held-out trials; 3 more speaker(s) x all words not recorded (owner item O-2, docs/recording-guide.md) |
| SC-202 | FR-029, FR-213, FR-222 | BLOCKED | top3_synthetic | 0.980957 | 1906 | 1943 | >= 0.98 | clopper_pearson_95 [0.973847, 0.986558] | top3_human_cohort: human cohort: 0 of 3 speakers cover all 50 words with >= 3 held-out trials; 3 more speaker(s) x all words not recorded (owner item O-2, docs/recording-guide.md) |
| SC-202 / top3_human_cohort | | BLOCKED | top3_human_cohort | - | - | - | >= 0.98 | - | human cohort: 0 of 3 speakers cover all 50 words with >= 3 held-out trials; 3 more speaker(s) x all words not recorded (owner item O-2, docs/recording-guide.md) |
| SC-203 | FR-030, FR-205, FR-217, FR-218 | FAIL | unknown_rejection_synthetic | 0.461039 | 142 | 308 | >= 0.9 | clopper_pearson_95 [0.404357, 0.518478] | unknown_rejection_synthetic: observed 0.461039 fails >= 0.9; unknown_rejection_human: observed 0.089888 fails >= 0.9; invocab_false_rejection_human: no human cohort in-vocabulary test recordings (owner item O-2) |
| SC-203 / invocab_false_rejection_synthetic | | PASS | invocab_false_rejection_synthetic | 0.016469 | 32 | 1943 | <= 0.05 | - | - |
| SC-203 / unknown_rejection_human | | FAIL | unknown_rejection_human | 0.089888 | 24 | 267 | >= 0.9 | - | observed 0.089888 fails >= 0.9 |
| SC-203 / invocab_false_rejection_human | | BLOCKED | invocab_false_rejection_human | - | - | - | <= 0.05 | - | no human cohort in-vocabulary test recordings (owner item O-2) |
| SC-204 | FR-030, FR-205, FR-216, FR-217 | PASS | nonspeech_crashes | 0 | 0 | 945 | == 0 | clopper_pearson_95 [0.0, 0.003896] | - |
| SC-204 / noise_accuracy_reported | | PASS | noise_accuracy_reported | true | - | - | == true | - | - |
| SC-205 | FR-031, FR-032, FR-209, FR-213, FR-221 | PASS | results_complete_rate | 1.0 | 3197 | 3197 | == 1.0 | clopper_pearson_95 [0.998847, 1.0] | - |
| SC-205 / offline_e2e_passed | | PASS | offline_e2e_passed | true | - | - | == true | - | - |
| SC-205 / dictionary_builds_identical | | PASS | dictionary_builds_identical | true | 1 | 1 | == true | - | - |
| SC-206 | FR-221 | INFO | latency_ms_p95 | 462.438 | - | 100 | <= 2000.0 | - | non-gating (would be PASS) |
| SC-207 | FR-209, FR-215 | PASS | recognition_repeat_identical_rate | 1.0 | 20 | 20 | == 1.0 | clopper_pearson_95 [0.831567, 1.0] small sample | - |
| SC-207 / dictionary_builds_identical | | PASS | dictionary_builds_identical | true | 1 | 1 | == true | - | - |
| SC-208 | FR-033, FR-208, FR-214 | PASS | formal_results_trace_clean_rate | 1.0 | 3197 | 3197 | == 1.0 | clopper_pearson_95 [0.998847, 1.0] | - |
| SC-073 | FR-009, FR-025, FR-027, FR-219, FR-220 | PASS | baselines_reported | true | - | 16 | == true | - | - |
| SC-073 / representations_compared | | PASS | representations_compared | 4 | - | - | >= 4 | - | - |
| SC-074 | FR-057 | PASS | resources_reported | true | - | - | == true | - | - |
| SC-074 / max_regression_ratio | | PASS | max_regression_ratio | 1.012767 | - | - | <= 1.1 | - | - |
| SC-074 / recognition_latency_reported | | PASS | recognition_latency_reported | true | - | - | == true | - | - |
| SC-074 / max_recognition_regression_ratio | | PASS | max_recognition_regression_ratio | 0.787104 | - | - | <= 1.1 | - | - |
| FR-224-unseen-voices | FR-224 | INFO | top1_synthetic_unseen | 0.6 | 180 | 300 | >= 0.95 | clopper_pearson_95 [0.542134, 0.655871] | non-gating (would be FAIL); top1_synthetic_unseen: observed 0.6 fails >= 0.95; top3_synthetic_unseen: observed 0.813333 fails >= 0.98; unknown_rejection_synthetic_unseen: observed 0.675 fails >= 0.9 |
| FR-224-unseen-voices / top3_synthetic_unseen | | FAIL | top3_synthetic_unseen | 0.813333 | 244 | 300 | >= 0.98 | - | observed 0.813333 fails >= 0.98 |
| FR-224-unseen-voices / unknown_rejection_synthetic_unseen | | FAIL | unknown_rejection_synthetic_unseen | 0.675 | 54 | 80 | >= 0.9 | - | observed 0.675 fails >= 0.9 |
| SC-201-supplementary | FR-202, FR-206 | INFO | top1_human_supplementary | 0.782609 | 234 | 299 | >= 0.95 | clopper_pearson_95 [0.731493, 0.828027] | non-gating (would be FAIL); top1_human_supplementary: observed 0.782609 fails >= 0.95 |
| R2-012-serialisation | FR-220 | INFO | serialisation_differences | 0 | - | - | == 0 | - | non-gating (would be PASS) |

## Tests and coverage

collected 1174, passed 1174, failed 0, skipped 0 (blocked 0), xfail 0

core line 0.9703, core branch 0.8938, project line 0.9371

## Resources and baselines

- conversions: 16
- latency_ms_p50: 11.198
- latency_ms_p95: 126.359
- peak_rss_bytes: 125685760
- rtf_p50: 0.012
- rtf_p95: 4.757
- float32_bytes: 445440
- float32_npy_bytes: 447488
- literal_only_bytes: 779742
- pxr_bytes: 50002

## Manifests

- fixtures/signals/expected.json: `sha256:c3e9fd9bae5711303ac68e78a2674b876cb586bd46ebda24851962db1d2ebd4f`
- fixtures/wav-malformed/manifest.json: `sha256:006a91ac8fcf219435c3812b86433f9ea5ae50067e73b3e34559c6b057d4b074`
- fixtures/pxr-golden/provenance.json: `sha256:186ea834f657e58f2a94de60d8e9ab6175b7eef3a01a62856de2f080559cfde9`
- configs/corpus/smoke-words.manifest.toml: `sha256:f4c907e18dc50b75d7935d231f7a12847f37b4b02df7768fc382b177a44433cf`

## Known weaknesses / unfavourable results

- clip-399-samples.wav: PXR (461 B) is not smaller than float32 (320 B)
- clip-399-samples.wav: PXR encode+verify is slower than feature extraction
- clip-400-samples.wav: PXR (461 B) is not smaller than float32 (320 B)
- clip-400-samples.wav: PXR encode+verify is slower than feature extraction
- clip-561-samples.wav: PXR (1373 B) is not smaller than float32 (960 B)
- clip-561-samples.wav: PXR encode+verify is slower than feature extraction
- impulse-0.5s.wav: PXR encode+verify is slower than feature extraction
- sweep-100-7000hz-2s.wav: PXR encode+verify is slower than feature extraction
- tone-1000hz-1s.wav: PXR encode+verify is slower than feature extraction
- tone-2000hz-1s.wav: PXR encode+verify is slower than feature extraction
- two-tone-440-3000hz.wav: PXR encode+verify is slower than feature extraction
- quantization to 8 bits is lossy: mean in-range error is reported per fixture; PXR does not preserve the waveform
- SC-201-human BLOCKED: top1_human_cohort: human cohort: 0 of 3 speakers cover all 50 words with >= 3 held-out trials; 3 more speaker(s) x all words not recorded (owner item O-2, docs/recording-guide.md)
- SC-202 BLOCKED: top3_human_cohort: human cohort: 0 of 3 speakers cover all 50 words with >= 3 held-out trials; 3 more speaker(s) x all words not recorded (owner item O-2, docs/recording-guide.md)
- SC-203 FAIL: unknown_rejection_synthetic: observed 0.461039 fails >= 0.9; unknown_rejection_human: observed 0.089888 fails >= 0.9; invocab_false_rejection_human: no human cohort in-vocabulary test recordings (owner item O-2)

## Owner approval

Not recorded by tooling (approved_by, date and decision are null).

## Phase 2: recognition evidence

Corpus pin: formal. Results are on the frozen test role, `primary:pxr` unless stated; synthetic enrolled voices, unseen voices and human speech are never pooled.

### Human coverage (SC-201-human)

- cohort speakers covering every word with >= 3 held-out trials: 0 of 3 (none)
- partially covered cohort speakers: 0
- synthetic voices covering every word: 12
- Speech Commands (supplementary, INFO) words: 35

| Word (Speech Commands) | n | top-1 |
|---|---|---|
| backward | 9 | 100.00% |
| bed | 9 | 77.78% |
| bird | 4 | 0.00% |
| cat | 6 | 50.00% |
| dog | 9 | 88.89% |
| down | 9 | 77.78% |
| eight | 9 | 55.56% |
| five | 9 | 100.00% |
| follow | 9 | 100.00% |
| forward | 9 | 55.56% |
| four | 9 | 88.89% |
| go | 9 | 66.67% |
| happy | 7 | 42.86% |
| house | 9 | 88.89% |
| learn | 9 | 77.78% |
| left | 9 | 66.67% |
| marvin | 3 | 66.67% |
| nine | 9 | 77.78% |
| no | 9 | 88.89% |
| off | 9 | 55.56% |
| on | 9 | 22.22% |
| one | 9 | 88.89% |
| right | 9 | 100.00% |
| seven | 9 | 88.89% |
| sheila | 9 | 88.89% |
| six | 9 | 100.00% |
| stop | 9 | 100.00% |
| three | 9 | 66.67% |
| tree | 9 | 55.56% |
| two | 9 | 100.00% |
| up | 9 | 44.44% |
| visual | 9 | 100.00% |
| wow | 9 | 88.89% |
| yes | 9 | 100.00% |
| zero | 9 | 100.00% |

### Most frequent confusions (clean, in-vocabulary)

| Source | Truth | Top-1 | Count |
|---|---|---|---|
| synthetic | up | - | 5 |
| synthetic | zip | sip | 5 |
| human_supplementary | forward | four | 4 |
| synthetic | one | wow | 4 |
| synthetic_unseen | bird | bed | 4 |
| human_supplementary | on | one | 3 |
| synthetic | bet | bat | 3 |
| synthetic | cup | up | 3 |
| synthetic_unseen | down | go | 3 |
| synthetic_unseen | forward | four | 3 |
| synthetic_unseen | free | three | 3 |
| synthetic_unseen | no | one | 3 |
| synthetic_unseen | on | five | 3 |
| synthetic_unseen | right | bird | 3 |
| synthetic_unseen | three | free | 3 |

Full matrices: `confusion-synthetic.csv`, `confusion-human.csv`.

### Per speaker (clean)

| Source | Speaker | n in-vocab | top-1 | top-3 | false rejection | n unknown | unknown rejection |
|---|---|---|---|---|---|---|---|
| human_supplementary | sc-0132a06d | 45 | 55.56% | 73.33% | 42.22% | 0 | - |
| human_supplementary | sc-0137b3f4 | 30 | 90.00% | 93.33% | 13.33% | 0 | - |
| human_supplementary | sc-017c4098 | 45 | 91.11% | 95.56% | 11.11% | 0 | - |
| human_supplementary | sc-01bb6a2a | 12 | 100.00% | 100.00% | 8.33% | 0 | - |
| human_supplementary | sc-02746d24 | 3 | 33.33% | 66.67% | 33.33% | 0 | - |
| human_supplementary | sc-02ade946 | 39 | 82.05% | 89.74% | 20.51% | 0 | - |
| human_supplementary | sc-0397ecda | 3 | 66.67% | 100.00% | 100.00% | 0 | - |
| human_supplementary | sc-042a8dde | 3 | 33.33% | 66.67% | 0.00% | 0 | - |
| human_supplementary | sc-050170cb | 30 | 86.67% | 100.00% | 13.33% | 0 | - |
| human_supplementary | sc-0585b66d | 6 | 83.33% | 83.33% | 50.00% | 0 | - |
| human_supplementary | sc-067f61e2 | 6 | 100.00% | 100.00% | 16.67% | 0 | - |
| human_supplementary | sc-06f6c194 | 6 | 100.00% | 100.00% | 0.00% | 0 | - |
| human_supplementary | sc-161fcca8 | 3 | 0.00% | 0.00% | 100.00% | 0 | - |
| human_supplementary | sc-16db1582 | 3 | 100.00% | 100.00% | 0.00% | 0 | - |
| human_supplementary | sc-18c54a68 | 3 | 66.67% | 66.67% | 0.00% | 0 | - |
| human_supplementary | sc-23059a35 | 3 | 100.00% | 100.00% | 33.33% | 0 | - |
| human_supplementary | sc-257e17e0 | 3 | 66.67% | 100.00% | 33.33% | 0 | - |
| human_supplementary | sc-3852fca2 | 3 | 66.67% | 100.00% | 0.00% | 0 | - |
| human_supplementary | sc-3a789a0d | 3 | 66.67% | 66.67% | 0.00% | 0 | - |
| human_supplementary | sc-3ffa3457 | 3 | 100.00% | 100.00% | 0.00% | 0 | - |
| human_supplementary | sc-43691f67 | 3 | 0.00% | 0.00% | 66.67% | 0 | - |
| human_supplementary | sc-4c7c95de | 3 | 100.00% | 100.00% | 0.00% | 0 | - |
| human_supplementary | sc-4ca37738 | 3 | 100.00% | 100.00% | 66.67% | 0 | - |
| human_supplementary | sc-5628d7b7 | 3 | 100.00% | 100.00% | 0.00% | 0 | - |
| human_supplementary | sc-57376a4c | 3 | 66.67% | 100.00% | 0.00% | 0 | - |
| human_supplementary | sc-5b1db3ee | 3 | 66.67% | 100.00% | 0.00% | 0 | - |
| human_supplementary | sc-7a5530c9 | 3 | 66.67% | 100.00% | 33.33% | 0 | - |
| human_supplementary | sc-826268f8 | 3 | 0.00% | 0.00% | 33.33% | 0 | - |
| human_supplementary | sc-86648261 | 3 | 100.00% | 100.00% | 33.33% | 0 | - |
| human_supplementary | sc-893705bb | 3 | 33.33% | 33.33% | 66.67% | 0 | - |
| human_supplementary | sc-94e6864f | 3 | 100.00% | 100.00% | 0.00% | 0 | - |
| human_supplementary | sc-9d32f10a | 3 | 33.33% | 33.33% | 100.00% | 0 | - |
| human_supplementary | sc-a1a59b72 | 3 | 100.00% | 100.00% | 0.00% | 0 | - |
| human_supplementary | sc-c50f55b8 | 2 | 50.00% | 50.00% | 50.00% | 0 | - |
| human_supplementary | sc-dec73123 | 3 | 100.00% | 100.00% | 0.00% | 0 | - |
| human_supplementary | sc-f428ca69 | 3 | 100.00% | 100.00% | 0.00% | 0 | - |
| real_noise | real-noise-doingthedishes | 0 | - | - | - | 64 | 3.12% |
| real_noise | real-noise-dudemiaowing | 0 | - | - | - | 41 | 53.66% |
| real_noise | real-noise-exercisebike | 0 | - | - | - | 41 | 0.00% |
| real_noise | real-noise-pinknoise | 0 | - | - | - | 40 | 0.00% |
| real_noise | real-noise-runningtap | 0 | - | - | - | 41 | 0.00% |
| real_noise | real-noise-whitenoise | 0 | - | - | - | 40 | 0.00% |
| synthetic | espeak-en-us | 143 | 100.00% | 100.00% | 0.00% | 20 | 100.00% |
| synthetic | piper-aru-s0 | 150 | 98.67% | 100.00% | 0.00% | 20 | 0.00% |
| synthetic | piper-hifi-tts-92 | 150 | 95.33% | 97.33% | 3.33% | 20 | 85.00% |
| synthetic | piper-joe | 150 | 98.00% | 99.33% | 0.00% | 20 | 15.00% |
| synthetic | piper-john | 150 | 99.33% | 99.33% | 1.33% | 20 | 35.00% |
| synthetic | piper-kristin | 150 | 98.67% | 100.00% | 0.00% | 20 | 55.00% |
| synthetic | piper-ljspeech | 150 | 94.00% | 98.67% | 0.67% | 20 | 65.00% |
| synthetic | piper-mike | 150 | 100.00% | 100.00% | 0.00% | 20 | 5.00% |
| synthetic | piper-norman | 150 | 85.33% | 89.33% | 13.33% | 20 | 85.00% |
| synthetic | piper-northern-english-male | 150 | 98.67% | 100.00% | 0.00% | 20 | 40.00% |
| synthetic | piper-sam | 150 | 99.33% | 100.00% | 0.00% | 20 | 40.00% |
| synthetic | piper-vctk-s0 | 150 | 87.33% | 96.00% | 1.33% | 20 | 30.00% |
| synthetic | piper-vctk-s1 | 150 | 86.00% | 95.33% | 1.33% | 20 | 70.00% |
| synthetic | synthetic-noise | 0 | - | - | - | 48 | 35.42% |
| synthetic_unseen | piper-aru-s2 | 150 | 51.33% | 81.33% | 10.00% | 40 | 60.00% |
| synthetic_unseen | piper-vctk-s3 | 150 | 68.67% | 81.33% | 4.67% | 40 | 75.00% |

### Rejection (frozen rule)

- tau_distance 73.4352905341981, tau_margin 0.0, rule `sha256:da733e382685c990648baf2e42eaf3f178f575efa7039ebc83e5de356bcb0bf8`
- operating point on test (clean condition, every source except synthetic_unseen): unknown rejection 28.87%, in-vocabulary false rejection 4.42%
- trade-off curves: `tradeoff-validation.csv`, `tradeoff-test.csv`, `tradeoff.png`

### Noise conditions (SC-204, 10 dB SNR, seeded)

- top1_synthetic_bg10db: 9.52% (185/1943)
- top1_synthetic_clean: 95.42% (1854/1943)
- top1_synthetic_white10db: 6.74% (131/1943)

### Representation comparison (identical trials)

| Condition | Source | Metric | n | primary:pxr | ablation:quantized-float | baseline:float-logmel | baseline:waveform |
|---|---|---|---|---|---|---|---|
| clean | human_supplementary | top1 | 299 | 78.26% | 78.26% | 78.26% | 30.43% |
| clean | human_supplementary | top3 | 299 | 86.96% | 86.96% | 86.96% | 48.83% |
| clean | human_supplementary | invocab_false_rejection | 299 | 22.41% | 22.41% | 22.41% | 12.71% |
| clean | human_supplementary | recognised_and_correct | 299 | 68.23% | 68.23% | 68.23% | 26.76% |
| clean | human_supplementary | unknown_rejection | 0 | - | - | - | - |
| clean | real_noise | top1 | 0 | - | - | - | - |
| clean | real_noise | top3 | 0 | - | - | - | - |
| clean | real_noise | invocab_false_rejection | 0 | - | - | - | - |
| clean | real_noise | recognised_and_correct | 0 | - | - | - | - |
| clean | real_noise | unknown_rejection | 267 | 8.99% | 8.99% | 8.99% | 73.78% |
| clean | synthetic | top1 | 1943 | 95.42% | 95.42% | 95.42% | 50.39% |
| clean | synthetic | top3 | 1943 | 98.10% | 98.10% | 98.10% | 73.65% |
| clean | synthetic | invocab_false_rejection | 1943 | 1.65% | 1.65% | 1.65% | 2.16% |
| clean | synthetic | recognised_and_correct | 1943 | 94.80% | 94.80% | 94.80% | 49.67% |
| clean | synthetic | unknown_rejection | 308 | 46.10% | 46.10% | 46.10% | 8.77% |
| clean | synthetic_unseen | top1 | 300 | 60.00% | 60.00% | 60.00% | 12.67% |
| clean | synthetic_unseen | top3 | 300 | 81.33% | 81.33% | 81.33% | 26.33% |
| clean | synthetic_unseen | invocab_false_rejection | 300 | 7.33% | 7.33% | 7.33% | 6.67% |
| clean | synthetic_unseen | recognised_and_correct | 300 | 58.33% | 58.33% | 58.33% | 12.00% |
| clean | synthetic_unseen | unknown_rejection | 80 | 67.50% | 67.50% | 67.50% | 1.25% |

Details with intervals: `representation-comparison.md`.

### Evidence files

- `artifacts/gate-phase2/alignments/1-correct.json`
- `artifacts/gate-phase2/alignments/1-correct.png`
- `artifacts/gate-phase2/alignments/2-correct.json`
- `artifacts/gate-phase2/alignments/2-correct.png`
- `artifacts/gate-phase2/alignments/3-correct.json`
- `artifacts/gate-phase2/alignments/3-correct.png`
- `artifacts/gate-phase2/alignments/4-confusion.json`
- `artifacts/gate-phase2/alignments/4-confusion.png`
- `artifacts/gate-phase2/alignments/5-confusion.json`
- `artifacts/gate-phase2/alignments/5-confusion.png`
- `artifacts/gate-phase2/alignments/6-rejection.json`
- `artifacts/gate-phase2/alignments/6-rejection.png`
- `artifacts/gate-phase2/confusion-human.csv`
- `artifacts/gate-phase2/confusion-synthetic.csv`
- `artifacts/gate-phase2/dictionary-reproducibility.json`
- `artifacts/gate-phase2/per-speaker.csv`
- `artifacts/gate-phase2/recognition-trace.jsonl`
- `artifacts/gate-phase2/representation-comparison.md`
- `artifacts/gate-phase2/tradeoff-test.csv`
- `artifacts/gate-phase2/tradeoff-validation.csv`
- `artifacts/gate-phase2/tradeoff.png`
