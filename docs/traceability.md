# Requirement → evidence traceability (increment 001)

This document maps every requirement in scope for increment 001 to the tests and the gate evidence
that verify it. Gate criteria are defined in `configs/gates/phase1.toml`, and collectors live in
`src/pare/evaluation/collectors/`. The scope decision and its deferrals are recorded for the
project owner in [`docs/decisions/0001-increment-001-scope.md`](decisions/0001-increment-001-scope.md).

Status legend: **full** means delivered in this increment. **partial** means delivered in part, with
the remainder listed under deferrals. **out** means it belongs to a later phase.

## Functional requirements

| Req | Scope | Tests | Gate criterion (collector) |
|-----|-------|-------|----------------------------|
| FR-001 | full | `contract/test_cli_us1.py`, `contract/test_python_api_us1.py`, `integration/test_convert_pipeline.py`, `integration/test_batch.py` | SC-102 (`conversion_fixtures`) |
| FR-002 | full | `unit/test_wav_header.py`, `unit/test_normalize.py`, `adversarial/test_wav_malformed.py` | SC-102 (`conversion_fixtures`) |
| FR-003 | partial | `unit/test_stft.py`, `unit/test_mel.py`, `golden/test_signal_fixtures.py`, `integration/test_determinism.py` | SC-103 (`tone_localization`), SC-105 (`determinism`) |
| FR-004 | full | `unit/test_acoustic_profile.py`, `unit/test_sidecar.py`, `integration/test_reconstruct_no_audio.py` | SC-104 (`timing`) |
| FR-005 | full | `codec/test_golden.py`, `codec/test_differential_reference.py`, `codec/test_native_writer_canonical.py`, `unit/test_pxr_native_decoder.py`, `unit/test_png.py`, `adversarial/test_pxr_refusals.py` | SC-101 (`codec_conformance`, requires `reference_codec`) |
| FR-006 | full | `codec/test_roundtrip_randomized.py`, `unit/test_sidecar.py` | SC-101 (`codec_conformance`) |
| FR-007 | full | `integration/test_retention.py`, `integration/test_reconstruct_no_audio.py`, `unit/test_provenance.py` | SC-104 (`timing`) |
| FR-008 | full | `integration/test_reconstruct_no_audio.py`, `unit/test_guards.py` | SC-104 (`timing`), SC-071 (`offline_guard`) |
| FR-009 | full | `property/test_quantize.py`, `unit/test_conversion_metrics.py` | SC-106 (`quantization`), SC-107 (`corpus_smoke`), SC-073 (`baselines`) |
| FR-010 | full | `unit/test_viz.py` | none (tests only; visualisation is not a numerical feature) |
| FR-011 | full | `integration/test_generation_runner.py`, `contract/test_provider_contract.py`, `e2e/test_corpus_smoke.py` | SC-107 (`corpus_smoke`) |
| FR-012 | partial | `unit/test_planner.py` (deterministic planning and distinct realisations) | none (deferred) |
| FR-013 | full | `unit/test_phonetics.py`, `unit/test_textnorm_manifest.py` | none |
| FR-014 | full (Phase 1 inventory) | `unit/test_corpus_coverage.py` | none |
| FR-015 | full | `unit/test_planner.py`, `contract/test_provider_contract.py` (eSpeak NG phoneme input, Piper controls) | none |
| FR-016 | partial | `unit/test_augment.py` (gain and noise at an exact SNR with recorded seeds) | none (deferred) |
| FR-017 | full | `unit/test_sample_record.py` | SC-072 (`data_integrity`) |
| FR-018 | full | `integration/test_generation_runner.py`, `integration/test_cache_only_offline.py`, `integration/test_corpus_export.py`, `unit/test_planner.py` | SC-107 (`corpus_smoke`) |
| FR-019 | full (tooling) | `unit/test_import_rights.py`, `unit/test_corpus_coverage.py` | SC-072 (`data_integrity`): BLOCKED until the human fixture exists (T074) |
| FR-020 | full | `unit/test_import_rights.py`, `unit/test_textnorm_manifest.py`, `unit/test_config.py`, `regression/test_logging_privacy.py` | SC-072 (`data_integrity`) |
| FR-021 | full | `unit/test_splits.py` | SC-072 (`data_integrity`) |
| FR-022 | full | `unit/test_dedupe.py`, `unit/test_freeze_leakage.py` | SC-072 (`data_integrity`) |
| FR-023 | full | `unit/test_freeze_leakage.py`, `contract/test_cli_us2.py` | SC-072 (`data_integrity`) |
| FR-024 | partial | `unit/test_sample_record.py` (timing provenance and the `human_verified` guard) | none (deferred) |
| FR-025 | partial (Phase 1 baseline) | `unit/test_conversion_metrics.py` | SC-073 (`baselines`) |
| FR-026 | partial (Phase 1) | `unit/test_corpus_coverage.py` (per-source coverage) | none |
| FR-027 | partial (Phase 1) | `gate/test_report_schema.py` (known-weaknesses section) | SC-073 (`baselines`) |
| FR-033 | full (guard) | `regression/test_forbidden_dependencies.py`, `unit/test_guards.py` | SC-071 (`offline_guard`) |
| FR-046 | full | `contract/test_cli_global.py`, `contract/test_cli_us1.py`, `contract/test_cli_us2.py`, `contract/test_cli_gate.py`, `contract/test_python_api_us1.py` | none |
| FR-047 | full | `unit/test_config.py` | none |
| FR-048 | full | `unit/test_guards.py`, `integration/test_cache_only_offline.py`, `contract/test_cli_us2.py` | SC-071 (`offline_guard`) |
| FR-049 | full | `unit/test_env_fingerprint.py` (`uv.lock` pins every dependency) | SC-105 (`determinism`), SC-074 (`environment`) |
| FR-050 | full (process) | test-first task order in `specs/001-pare-acoustic-recognition/tasks.md` | SC-070 (`coverage`) |
| FR-051 | full | suite layout under `tests/` (unit, property, golden, codec, integration, contract, e2e, adversarial, regression, performance, gate) | SC-070 (`coverage`) |
| FR-052 | full | `adversarial/`, `property/`, `unit/test_wav_header.py`, `unit/test_pxr_native_decoder.py` | SC-070 (`coverage`) |
| FR-053 | full | `integration/` | SC-107 (`corpus_smoke`, codec and pipeline suites) |
| FR-054 | full | `.github/workflows/ci.yml` | none (CI) |
| FR-055 | full | `gate/test_status_precedence.py`, `contract/test_cli_gate.py`, `integration/test_gate_phase1_e2e.py`, `.github/workflows/nightly.yml` | SC-075 (`report_contract`) |
| FR-056 | full | `unit/test_check_coverage.py`, `tools/check_coverage.py` | SC-070 (`coverage`) |
| FR-057 | full | `performance/test_bench_harness.py`, `unit/test_env_fingerprint.py`, `benchmarks/reference-machine.toml` | SC-074 (`environment`) |
| FR-058 | full | `gate/test_report_schema.py` | SC-075 (`report_contract`) |
| FR-059 | full | `gate/test_gate_config_integrity.py`, `ci.yml` job `gate-config-guard` | GOV-001 (`governance`) |
| FR-060 | full | `gate/test_status_precedence.py` | GOV-001 (`governance`), SC-076 (owner only, always `PENDING_OWNER`) |

## Non-functional requirements

| NFR | Evidence |
|-----|----------|
| NFR-001 Offline operability | `--disable-socket` for the whole suite; `integration/test_cache_only_offline.py`; SC-071 |
| NFR-002 Reproducibility | `integration/test_determinism.py`; SC-105; `uv.lock`; `pare env fingerprint`; cache-only corpus replay |
| NFR-003 Explainability | Phase 1 provides structured refusals with field, found and required (`unit/test_errors.py`). Recognition explainability belongs to Phase 2 and later. |
| NFR-004 Reliability and recovery | `integration/test_generation_runner.py` (cancel and resume), `integration/test_batch.py`, quarantine in `unit/test_quality.py` |
| NFR-005 Resource safety | `adversarial/test_wav_malformed.py`, `adversarial/test_pxr_refusals.py`, runner budgets in `integration/test_generation_runner.py` |
| NFR-006 Privacy and security | `regression/test_logging_privacy.py`, `unit/test_config.py` (secrets rejected), `docs/data-governance.md`, `pip-audit` and `bandit` in CI |
| NFR-007 Extensibility | codec port (`pare.pxr.port`), provider protocol (`contract/test_provider_contract.py`), inventories as data |
| NFR-008 Performance | `performance/test_bench_harness.py`, `pare bench phase1`, SC-074 (the Phase 5 RTF target is out of scope) |
| NFR-009 Scientific validity | splits, freezing and leakage (`unit/test_splits.py`, `unit/test_freeze_leakage.py`), SC-072 |
| NFR-010 Maintainability | this document, `CHANGELOG.md`, the contracts under `specs/001-pare-acoustic-recognition/contracts/`, SC-070 |

## Success criteria in scope

SC-101 to SC-107, SC-070 to SC-076, and GOV-001 are listed in `configs/gates/phase1.toml`.
`tests/gate/test_gate_config_integrity.py` checks every threshold against the wording in spec.md.

## Out of scope for increment 001 (Phases 2–6)

FR-028 to FR-032 (dictionary and word matching, Phases 2–3), FR-034 to FR-036 (phonemes, Phase 4),
FR-037 to FR-041 (continuous speech, Phase 5) and FR-042 to FR-045 (linguistic reconstruction,
Phase 6). The same applies to success criteria SC-2xx to SC-6xx and to the later-phase portions of
FR-013 to FR-027.

## Partial-coverage deferrals

The project owner reviews these in decision 0001.

| Requirement | Deferred part | Target |
|-------------|---------------|--------|
| FR-003 | Comparison of an alternate feature configuration against the reference | When a second feature config is introduced |
| FR-012 | Full 5,000-recording isolated-word corpus plan with at least 10 voices | Increment 002 |
| FR-016 | Reverberation, microphone filtering, sample-rate and timing augmentations (gain and noise are delivered) | Increments 002 and 003 |
| FR-024 | Independent phonetic label audit tooling | Increment 004 |
