# Gate report: phase1 (phase 1)

**Status: BLOCKED** - awaiting owner: SC-076

A PASS with criteria awaiting the owner means the evidence is complete, not that the phase is complete; only the project owner approves phase completion.

| Field | Value |
|-------|-------|
| gate_version | 1.0.0 |
| gate_sha256 | `sha256:0a5319be4d593fbefa1d69ce30afd94c0d07c3401038e7d498a6402d45065127` |
| generated_at | 2026-12-05T13:04:45Z |
| revision | `c9c108e83d88a20483b6aff5f3b6c9338ce97e9fbd196c56f8c4bca149adbf32` dirty=true |
| cssimg_commit | `876c7ce6361732a84136ca0c8383f298a4b4682e` |
| env_fingerprint_id | `sha256:7c8a3bbbdffdf9fbad84b225f50a4fb0b5b19394b3107718ab067303105f1380` |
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
| SC-107 | FR-009, FR-011, FR-018, FR-053 | BLOCKED | smoke_and_integration_passed | - | - | - | == true | - | smoke_and_integration_passed: fixtures/speech-smoke not generated (T110 needs Piper and eSpeak NG installed locally; see docs/provider-setup.md) |
| SC-070 | FR-050, FR-051, FR-052, FR-056 | BLOCKED | tests_failed | 0 | - | 602 | == 0 | - | tests_failed: 3 mandatory tests skipped (BLOCKED) |
| SC-070 / core_line | | PASS | core_line | 0.9823 | - | 2546 | >= 0.9 | - | - |
| SC-070 / core_branch | | PASS | core_branch | 0.9379 | - | 580 | >= 0.85 | - | - |
| SC-070 / project_line | | PASS | project_line | 0.9356 | - | 6005 | >= 0.85 | - | - |
| SC-071 | FR-008, FR-033, FR-048 | PASS | offline_checks_rate | 1.0 | 4 | 4 | == 1.0 | clopper_pearson_95 [0.397635, 1.0] small sample | - |
| SC-072 | FR-017, FR-018, FR-020, FR-021, FR-022, FR-023 | BLOCKED | integrity_checks_rate | - | - | - | == 1.0 | - | licensed human fixture fixtures/human/speech-commands-subset is absent (T074: one-time network fetch, see docs/provider-setup.md) |
| SC-073 | FR-009, FR-025, FR-027 | PASS | baselines_reported | true | - | 16 | == true | - | - |
| SC-074 | FR-057 | BLOCKED | resources_reported | true | - | - | == true | - | max_regression_ratio: no accepted baseline (benchmarks/reference-machine.toml needs owner acceptance) |
| SC-074 / max_regression_ratio | | BLOCKED | max_regression_ratio | - | - | - | <= 1.1 | - | no accepted baseline (benchmarks/reference-machine.toml needs owner acceptance) |
| SC-075 | FR-055, FR-058 | PASS | report_contract_ok | true | - | - | == true | - | - |
| GOV-001 | FR-059, FR-060 | BLOCKED | owner_decision_accepted | - | - | - | == true | - | owner decision not recorded: status=PROPOSED (needs ACCEPTED with decided_by and date; only the owner fills these) |
| SC-076 | FR-060 | PENDING_OWNER | - | - | - | - | - | - | awaiting explicit project-owner approval (FR-060) |

## Tests and coverage

collected 602, passed 599, failed 0, skipped 3 (blocked 3), xfail 0

core line 0.9823, core branch 0.9379, project line 0.9356

## Resources and baselines

- conversions: 16
- latency_ms_p50: 13.873
- latency_ms_p95: 36.495
- peak_rss_bytes: 122454016
- rtf_p50: 0.015
- rtf_p95: 1.125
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
- sweep-100-7000hz-2s.wav: PXR encode+verify is slower than feature extraction
- sweep-stereo-44k1.wav: PXR encode+verify is slower than feature extraction
- tone-1000hz-24bit.wav: PXR encode+verify is slower than feature extraction
- tone-1000hz-float32.wav: PXR encode+verify is slower than feature extraction
- two-tone-440-3000hz.wav: PXR encode+verify is slower than feature extraction
- quantization to 8 bits is lossy: mean in-range error is reported per fixture; PXR does not preserve the waveform
- SC-107 BLOCKED: smoke_and_integration_passed: fixtures/speech-smoke not generated (T110 needs Piper and eSpeak NG installed locally; see docs/provider-setup.md)
- SC-070 BLOCKED: tests_failed: 3 mandatory tests skipped (BLOCKED)
- SC-072 BLOCKED: licensed human fixture fixtures/human/speech-commands-subset is absent (T074: one-time network fetch, see docs/provider-setup.md)
- SC-074 BLOCKED: max_regression_ratio: no accepted baseline (benchmarks/reference-machine.toml needs owner acceptance)
- GOV-001 BLOCKED: owner decision not recorded: status=PROPOSED (needs ACCEPTED with decided_by and date; only the owner fills these)

## Owner approval

Not recorded by tooling (approved_by, date and decision are null).
