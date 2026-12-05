# Gate report: phase1 (phase 1)

**Status: PASS** - awaiting owner: SC-076

A PASS with criteria awaiting the owner means the evidence is complete, not that the phase is complete; only the project owner approves phase completion.

| Field | Value |
|-------|-------|
| gate_version | 1.0.0 |
| gate_sha256 | `sha256:0a5319be4d593fbefa1d69ce30afd94c0d07c3401038e7d498a6402d45065127` |
| generated_at | 2026-12-05T16:23:46Z |
| revision | `add16a5d068995a4b860a01c13810dd970b6bdf4c11ea4af5006d539ac211208` dirty=false |
| cssimg_commit | `876c7ce6361732a84136ca0c8383f298a4b4682e` |
| env_fingerprint_id | `sha256:87a6b3bd1351cdd8eb77797f2695d45df7c0be3edcc5b0adcb92a55bb55d05ff` |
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
| SC-070 | FR-050, FR-051, FR-052, FR-056 | PASS | tests_failed | 0 | - | 610 | == 0 | - | - |
| SC-070 / core_line | | PASS | core_line | 0.9821 | - | 2564 | >= 0.9 | - | - |
| SC-070 / core_branch | | PASS | core_branch | 0.9347 | - | 582 | >= 0.85 | - | - |
| SC-070 / project_line | | PASS | project_line | 0.9379 | - | 6035 | >= 0.85 | - | - |
| SC-071 | FR-008, FR-033, FR-048 | PASS | offline_checks_rate | 1.0 | 4 | 4 | == 1.0 | clopper_pearson_95 [0.397635, 1.0] small sample | - |
| SC-072 | FR-017, FR-018, FR-020, FR-021, FR-022, FR-023 | PASS | integrity_checks_rate | 1.0 | 4 | 4 | == 1.0 | clopper_pearson_95 [0.397635, 1.0] small sample | - |
| SC-073 | FR-009, FR-025, FR-027 | PASS | baselines_reported | true | - | 16 | == true | - | - |
| SC-074 | FR-057 | PASS | resources_reported | true | - | - | == true | - | - |
| SC-074 / max_regression_ratio | | PASS | max_regression_ratio | 0.987797 | - | - | <= 1.1 | - | - |
| SC-075 | FR-055, FR-058 | PASS | report_contract_ok | true | - | - | == true | - | - |
| GOV-001 | FR-059, FR-060 | PASS | owner_decision_accepted | true | - | - | == true | - | - |
| SC-076 | FR-060 | PENDING_OWNER | - | - | - | - | - | - | awaiting explicit project-owner approval (FR-060) |

## Tests and coverage

collected 610, passed 610, failed 0, skipped 0 (blocked 0), xfail 0

core line 0.9821, core branch 0.9347, project line 0.9379

## Resources and baselines

- conversions: 16
- latency_ms_p50: 12.955
- latency_ms_p95: 126.141
- peak_rss_bytes: 134504448
- rtf_p50: 0.014
- rtf_p95: 4.568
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
- tone-1000hz-8k.wav: PXR encode+verify is slower than feature extraction
- tone-1000hz-float32.wav: PXR encode+verify is slower than feature extraction
- tone-2000hz-1s.wav: PXR encode+verify is slower than feature extraction
- tone-250hz-1s.wav: PXR encode+verify is slower than feature extraction
- tone-4000hz-1s.wav: PXR encode+verify is slower than feature extraction
- quantization to 8 bits is lossy: mean in-range error is reported per fixture; PXR does not preserve the waveform

## Owner approval

Not recorded by tooling (approved_by, date and decision are null).
