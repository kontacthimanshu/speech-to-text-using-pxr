# Quickstart validation results (T085)

Run 2026-12-05/06 on the reference machine (Windows 11, 8 logical cores, Python 3.14.6), on the
working tree of branch `002-enrolled-word-recognition` before it was committed. Decisions are by
Claude, under owner delegation.

| # | Scenario | Result | Evidence |
|---|---|---|---|
| 1 | Test suite | **pass**: 1,156 passed. The eSpeak contract test was skipped without eSpeak on `PATH`, then passed with it (1 passed). All core packages meet ≥90% line and ≥85% branch coverage; the project has 93.7% line coverage. ruff, ruff format, mypy `--strict`, bandit and pip-audit are clean. | `tools/check_coverage.py` table, below |
| 2 | Vocabulary | **pass**: `vocab validate` gives exit 0 and 50 words. Speech Commands is listed for 35 words. A copy with the homophone `for` added gives exit 2, `E-VOCAB-HOMOPHONE`. | `tests/contract/test_cli_vocab.py` |
| 3 | Build and freeze the corpus | **pass**, after two corrections recorded in `corpus-report.md`: `phase2-v1` was compromised by a selection bug, and `phase2-v2` was superseded by the eSpeak pitch extension. `phase2-v3` passes the audit; the bundle and pin are written. | `corpus-report.md` |
| 4 | Dictionary twice | **pass**: same `content_sha256` (`sha256:11463865…7a2c`) and byte-identical files. `dict inspect` gives exit 0. A copy with one flipped blob byte gives exit 2, `E-DICT-HASH`. | `corpus-report.md` §6 |
| 5 | Fit, then recognise one file | **pass**. The fit uses only the validation role (1,838 trials). Test WAV `smp_027d697f…` ("house", kristin) gives `recognised: "house"` (distance 42.08, margin 53.4% over "mouse") with the ranked table, exit 0. `fixtures/signals/silence-1s.wav` gives `"outcome": "rejected", "reason": "no_speech"`, exit 0. The word "probability" appears only in the required disclaimer `"score_semantics": "distance: lower is closer; not a probability"`. | — |
| 6 | Evaluate and compare representations | **runs as specified**: four labelled runs over the same 3,197 trials per condition; enrolled and unseen voices reported separately; the comparison gives intervals. **One expectation was corrected:** PXR and quantised float make the same *decision* on every clean trial, but distances can differ in the last digits (float32 feature cache, not serialisation). The quickstart text now says this. | `representation-results.md` |
| 7 | Phase 2 gate | **runs as specified.** Pre-check on the working tree, 69 min, status **FAIL**, exit 10. Phase 1 criteria PASS. SC-201-synthetic PASS (95.4%), SC-204, 205, 207 and 208 PASS. SC-201-human BLOCKED, naming the uncovered speakers and words (O-2). SC-202 BLOCKED on its human part (synthetic top-3 is 98.1%). **SC-203 FAIL**: unknown rejection is 46.1% for synthetic unknowns and 9.0% for real noise, against ≥90%. SC-107 and SC-070 are BLOCKED only because this pre-check ran without `--with-tests`. | `out/gate-phase2/gate-report.{json,md}` (not archived; T080 needs a committed clean checkout) |

Coverage from the run in scenario 1:

```
pare.pxr          98.1%  95.2%    pare.vocabulary   99.2%  97.6%
pare.features    100.0% 100.0%    pare.dictionary   97.1%  91.7%
pare.audio       100.0%  98.7%    pare.matching     96.8%  89.1%
pare.quantize    100.0% 100.0%    pare.recognition  99.5%  95.8%
pare.pipeline     98.1%  89.6%    pare (project)    93.7%  83.1% (line bar 85%)
pare.evaluation   96.1%  85.3%
```

**Deviations found while validating, all fixed and covered by tests:**

- `reject fit` gained `--jobs`. Without it, fitting the rule on the full validation role ran on
  one core, about an hour per representation. The rule is identical for any `--jobs`.
- On the primary path, the trial scorer now refuses a sample whose PXR is missing
  (`E-CORPUS-STATE`, counted as `refused`). Before, it surfaced as a crash.
- The quickstart named the bundle `phase2-v1`, the split `phase2-v2`, and a compare glob that
  does not match the run directories. All three are corrected.
