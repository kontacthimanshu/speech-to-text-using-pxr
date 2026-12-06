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

---

# Increment 002: enrolled-speaker word recognition (Phase 2)

Gate criteria are in `configs/gates/phase2.toml`. It includes every Phase 1 criterion and
redefines SC-073 and SC-074 with their Phase 2 extensions. The collectors live in
`src/pare/evaluation/collectors/`. The Phase 2 inputs (corpus pin, dictionary builds, rules and
evaluations) are computed once per gate run by `pare.evaluation.phase2`. Test paths are relative
to `tests/`.

## Functional requirements (increment 002)

| Req | Scope | Tests | Gate criterion (collector) |
|-----|-------|-------|----------------------------|
| FR-201 | full | `unit/test_vocabulary.py` | none (vocabulary is validated at load) |
| FR-202 | full | `unit/test_vocabulary.py`, `unit/test_speech_commands_selection.py` | SC-201-supplementary (INFO, `recognition_accuracy`) |
| FR-203 | full | `unit/test_manifest_grid.py`, `unit/test_voice_lock.py`, `unit/test_piper_provider.py` | SC-201-synthetic (`recognition_accuracy`, `synthetic_voices_covering`) |
| FR-204 | full | `unit/test_manifest_grid.py`, `unit/test_splits_grid_roles.py` | SC-201-synthetic (min denominator 750) |
| FR-205 | full | `unit/test_noise_segments.py`, `unit/test_manifest_grid.py` (non-speech targets) | SC-203 (`rejection`), SC-204 (`robustness`) |
| FR-206 | full (synthetic, Speech Commands); cohort BLOCKED on O-2 | `unit/test_record_script.py`, `unit/test_speech_commands_selection.py`, `unit/test_import_rights.py` | SC-201-human (`recognition_accuracy`) |
| FR-207 | full | `unit/test_splits_grid_roles.py`, `unit/test_trials.py` | SC-072 (`data_integrity`) |
| FR-224 | full | `unit/test_heldout_voices.py` | FR-224-unseen-voices (INFO, `recognition_accuracy`) |
| FR-208 | full | `integration/test_dictionary_build.py`, `unit/test_dictionary_format.py` | SC-208 (`recognition_trace`) |
| FR-209 | full | `integration/test_dictionary_reproducible.py` | SC-205, SC-207 (`dictionary_reproducibility`) |
| FR-210 | full | `unit/test_dictionary_format.py`, `contract/test_cli_recognise.py` (corrupt dictionary) | none |
| FR-211 | full | `unit/test_dictionary_crossdup.py`, `integration/test_dictionary_build.py` | none |
| FR-212 | full | `unit/matching/test_dtw.py`, `property/matching/test_dtw_properties.py`, `unit/test_dtw_ref_selfcheck.py`, `unit/matching/test_segmean.py` | SC-201/202 (`recognition_accuracy`) |
| FR-213 | full | `contract/test_recognition_result.py`, `integration/test_recognise.py` | SC-205 (`recognition_trace`, `results_complete_rate`) |
| FR-214 | full | `integration/test_recognise_input_path.py`, `unit/matching/test_frontend.py` | SC-208 (`recognition_trace`) |
| FR-215 | full | `integration/test_recognise.py`, `integration/test_eval_run.py` (same run id, same metrics) | SC-207 (`dictionary_reproducibility`) |
| FR-216 | full | `unit/test_config_recognition.py`, `integration/test_recognise.py` (limits) | SC-204 (refusals counted, never crashes) |
| FR-217 | full | `unit/test_rejection.py`, `integration/test_rejection_fixtures.py` | SC-203 (`rejection`) |
| FR-218 | full | `unit/test_rejection.py` (trade-off), `contract/test_cli_reject.py` | SC-203 (`tradeoff-validation.csv`, `tradeoff.png`) |
| FR-219 | full | `unit/test_representations.py`, `contract/test_cli_eval.py` | SC-073 (`baselines`, `representations_compared`) |
| FR-220 | full | `unit/test_representations.py` (quantised float equals PXR bit for bit) | R2-012-serialisation (INFO, `representation_comparison`) |
| FR-221 | full | `contract/test_cli_recognise.py`, `contract/test_cli_reject.py`, `contract/test_cli_eval.py`, `performance/test_bench_recognise.py` | SC-205, SC-206 (INFO, `recognition_latency`) |
| FR-222 | full | `integration/test_eval_run.py` | SC-201 to SC-204 (evidence files) |
| FR-223 | full | `gate/test_phase2_definition.py`, `gate/test_phase2_collectors.py`, `gate/test_phase2_gate_e2e.py` | all |

## Success criteria (increment 002)

| Criterion | Collector(s) | Tests | Notes |
|---|---|---|---|
| SC-201-synthetic | `recognition_accuracy` | `gate/test_phase2_collectors.py` | ≥ 750 trials, ≥ 5 voices covering every word |
| SC-201-human | `recognition_accuracy` | `gate/test_phase2_collectors.py` | BLOCKED until 3 cohort speakers (owner item O-2); the reason names the uncovered speaker–word cells |
| SC-202 | `recognition_accuracy` | `gate/test_phase2_collectors.py` | synthetic and human cohort each |
| SC-203 | `rejection` | `gate/test_phase2_collectors.py` | per source category; `synthetic_unseen` excluded |
| SC-204 | `robustness` | `gate/test_phase2_collectors.py` | crashes counted, never abort; noise accuracy reported |
| SC-205 | `recognition_trace` | `gate/test_phase2_collectors.py`, `gate/test_phase2_gate_e2e.py` | completeness, offline end to end, reproducible builds |
| SC-206 | `recognition_latency` | `performance/test_bench_recognise.py` | INFO, non-gating |
| SC-207 | `dictionary_reproducibility` | `integration/test_dictionary_reproducible.py` | ≥ 20 repeated recognitions |
| SC-208 | `recognition_trace` | `integration/test_recognise_input_path.py` | every formal result traced |
| SC-073 (extended) | `baselines` + `representation_comparison` | `contract/test_cli_eval.py` | 4 representations on identical trials |
| SC-074 (extended) | `environment` + `recognition_latency` | `performance/test_bench_recognise.py` | recognition baseline in `benchmarks/reference-machine.toml` |
