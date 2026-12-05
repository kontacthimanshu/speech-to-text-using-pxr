# Phase 1 gate evidence, working tree on top of `c9c108e` (NOT a clean checkout)

- Command: `uv run pare gate run --phase 1 --with-tests --out-dir artifacts/gate-phase1`
- Date: 2026-12-05, on the declared reference machine (`env.json`).
- Result: **BLOCKED**, exit 11. Suite: 599 passed, 0 failed, 3 skipped as BLOCKED (Piper, eSpeak
  NG, smoke corpus). Coverage: core 98.2% line / 93.8% branch; project 93.6% line.
- PASS: SC-101 to SC-106, SC-071, SC-073, SC-075. BLOCKED: SC-107 (T110), SC-070 (because of the 3
  BLOCKED skips), SC-072 (T074), SC-074 (no accepted baseline), GOV-001. PENDING_OWNER: SC-076.

**This is not the T132 deliverable.** T132 requires a clean clone (`git clean -xdf`,
`uv sync --frozen`). The increment is still uncommitted, so a clean clone would not contain it.
The report records `revision.dirty = true`. Rerun T132 after the work is committed, and archive
the result under `evidence/phase1/<git-revision>/`.

`owner_approval` is intentionally empty (FR-060). Only the project owner may fill it.

**Superseded** by the clean-checkout run in [`../add16a5/`](../add16a5/README.md) (PASS, approved).
