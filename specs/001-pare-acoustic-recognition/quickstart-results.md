# Quickstart results (T131)

**Date**: 2026-12-05. **Machine**: the declared reference machine (`benchmarks/reference-machine.toml`):
Windows 11, Intel64 Family 6 Model 189 with 8 logical cores, 1 BLAS thread, Python 3.14.6, and env
fingerprint `sha256:7c8a3bbb…1380` when run from the repository root.

**Working tree**: uncommitted, on top of `c9c108e`. Nothing has been committed, so the results come
from a dirty tree; see T132.

**How the scenarios were run**: scenarios 1–4 and 6 ran from a scratch working directory with a
local `pare.toml` (`data_root = "data"`). Fixtures and configs were referenced in the repository
with `uv run --project <repo> pare …`, which kept `out/` and `data/` out of the repository. Scenarios
5, 7 and 8 ran from the repository root.

| § | Scenario | Exit | Observed | Outcome |
|---|----------|------|----------|---------|
| 0 | `pare env fingerprint --out artifacts/env.json` | 0 | threads_used = 1, Python 3.14.6, .NET 11.0.100 | **pass, with deviations** (see note 1) |
| 1 | `convert tone-1000hz-1s.wav`, then `pxr decode … --out-npz` | 0 / 0 | `.pxr`, `.pxr.meta.json` and `.logmel.npy` written; header `PXR1` / `99,80` / `RGB`; decode reports `n_frames` 99, `original_duration_s` "1.000000", `reference_conformance` "verified"; `files_opened` lists only the `.pxr` and the sidecar; `data/recordings/<sha>.wav` and `data/pcm/<sha>.pcm16` hashes equal the sidecar lineage | **pass** (after fix A) |
| 1 | Peak STFT bin and Mel band of the 1 kHz tone | – | Checked by gate SC-103 (6/6 tones localized) and `tests/golden/test_signal_fixtures.py` | **pass** |
| 2 | `convert sweep-stereo-44k1.wav` | 0 | `downmix = "mean"`, `up/down = 160/441`, 99 frames, duration "1.000000" | **pass** |
| 3 | `audio validate fixtures/wav-malformed/*.wav` | 2 | 18 of 18 fixtures refused with their declared codes | **pass** |
| 3 | `pxr decode fixtures/pxr-malformed/huge-repeat.pxr` | 4 | That file does not exist; the hostile-repeat fixture is `r12-hostile-repeat.pxr`. Before fix B the missing file gave `E-INTERNAL` (exit 5); it now gives `E-ARGS` (exit 4) | **deviation in the quickstart** (note 2) |
| 3 | `pxr decode fixtures/pxr-malformed/r12-hostile-repeat.pxr` | 2 | `E-PXR-SYNTAX`, rule `R-12` (claims 999999999999999999 cells, 2 remain) | **pass** |
| 4 | `convert-batch fixtures/signals` twice, then `compare_dirs` | 0 / 0 / 0 | 48 artifacts byte-identical; the run log `convert-batch-report.jsonl` is excluded and listed | **pass** (after fix C) |
| 5 | `pytest tests/codec -m "not reference"` | 0 | 65 passed | **pass** |
| 5 | `pytest tests/codec -m reference` | 0 | Passed in the full-suite run today (1,010 differential cases, all byte-identical) | **pass** |
| 6 | `corpus generate smoke-words… --cache-only` | 4 | `E-MANIFEST-VOICE`: the Piper voices are `rights_status = pending` and no committed smoke cache exists | **BLOCKED** (T110; Piper licence review) |
| 6 | `corpus generate … --provider piper` | 4 | Same refusal; Piper and eSpeak NG are not installed | **BLOCKED** (T110) |
| 6 | `corpus import fixtures/human/speech-commands-subset …` | 4 | The fixture is absent. Before fix D this reported "ok, 0 imported"; it now gives `E-ARGS` | **BLOCKED** (T074, network) |
| 6 | Substitute flow: `demo-fake.manifest.toml` (FakeProvider) and a synthetic Speech-Commands-layout import | – | Plan: 240 items, `pc-unsupported-initial-ng` under `unsupported_contexts`. `--max-requests 20` exits 6 (`budget_exhausted`, 20 used); `--resume` completes (240 accepted, same run id); `--cache-only` replays all 240 with provider `cached`. Import: 4. Dedupe: 0 families. Validate: 484 accepted, 0 quarantined, 0 problems. Coverage: 36 phones, no class gaps, human vocabulary `yes` 2 clips / 2 speakers and `no` 2 / 2. Split `phase1-smoke`: 123 / 116 / 233 (reference / validation / test), 12 excluded `text_held_out`. Freeze returns `sha256:5ff60cd4…`. Audit passes all five checks with 0 overlaps. Export: 953 files, 0 excluded | **pass** (substitute evidence only; not the SC-107 smoke run) |
| 7 | `pare gate run --phase 1` | 11 | SC-101 to SC-106, SC-071, SC-073 and SC-075 PASS; SC-107, SC-070 (no JUnit/coverage given), SC-072, SC-074 and GOV-001 BLOCKED; SC-076 PENDING_OWNER | **as expected: BLOCKED** |
| 7 | Same, with `--junit artifacts/junit.xml --coverage-json coverage.json` from the full suite | 11 | SC-070: 0 failed of 598; core line 0.9823, core branch 0.9379, project line 0.9346, all PASS; BLOCKED only because 3 mandatory tests are skipped (Piper, eSpeak NG, smoke corpus) | **as expected: BLOCKED** |
| 7 | Fixture gates `tests/gate/fixtures/{pass,fail,blocked}` | 0 / 10 / 11 | Exit codes as specified | **pass** |
| 8 | ruff, format, mypy, full pytest with coverage, `check_coverage.py`, pip-audit, bandit | 0 | 595 passed and 3 skipped as BLOCKED; every coverage threshold met; no known vulnerabilities; bandit reports no issues | **pass** |

## Fixes made while running the quickstart (each test-first)

- **A**: `pxr decode` JSON now reports `n_frames`, `codec_backend` and `reference_conformance`, as
  quickstart section 1 expects (`tests/contract/test_cli_us1.py`).
- **B**: a missing input file is a structured argument error (`E-ARGS`, exit 4, with the file name
  only and no absolute path) instead of `E-INTERNAL` exit 5 (`tests/contract/test_cli_global.py`).
- **C**: `python -m pare.tools.compare_dirs` excludes the batch run log by default and lists every
  excluded file. Use `--exclude ""` to compare everything (`tests/unit/test_compare_dirs.py`).
- **D**: `corpus import` refuses a source directory that does not exist (`E-ARGS`) instead of
  reporting success with 0 imported (`tests/unit/test_import_rights.py`).
- **E**: SC-070's `core_branch` figure now uses the branch count as its denominator
  (`tests/unit/test_collectors.py`).

## Notes and deviations

1. When run outside the repository root, `env fingerprint` reports `lock_sha256 = null` and
   `cssimg_commit = null` because it reads `uv.lock` and `external/cssimg` relative to the working
   directory. Run from the root (as the gate does), both are filled. The installed .NET SDK is
   11.0.100; the plan pins 10.0.302. The reference CLI was built earlier and the differential suite
   passes, but the nightly workflow pins 10.0.302.
2. Quickstart section 3 named `fixtures/pxr-malformed/huge-repeat.pxr`, but the committed fixture
   is `r12-hostile-repeat.pxr`; quickstart.md has been corrected.
3. Section 6 cannot run as written until Piper and eSpeak NG are installed, the Piper licence is
   reviewed (T110) and the Speech Commands subset is fetched (T074). The FakeProvider flow shows the
   same pipeline but is not SC-107 evidence.
4. The `git submodule update --init external/cssimg` step in section 0 does not apply: cssimg is
   SHA-1 and this repository is SHA-256, so it is a pinned checkout (`tools/fetch_cssimg.py`).
