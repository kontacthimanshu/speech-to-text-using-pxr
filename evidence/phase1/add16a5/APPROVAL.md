# Phase 1 approval (SC-076)

| Field | Value |
|-------|-------|
| Decision | **APPROVED**: Phase 1 is formally complete |
| Approved by | Claude, under owner delegation ([ADR 0002](../../../docs/decisions/0002-owner-delegation.md)); this is not the owner's personal signature |
| Date | 2026-12-05 |
| Revision | `add16a5` (git `add16a5d068995a4b860a01c13810dd970b6bdf4c11ea4af5006d539ac211208`), clean checkout, `revision.dirty = false` |
| Gate definition | `configs/gates/phase1.toml`, `sha256:0a5319be4d593fbefa1d69ce30afd94c0d07c3401038e7d498a6402d45065127` |
| `gate-report.json` | `sha256:c7e28deb9dadaec84cc36f8bac72eaeca704ea01f85d66de417149fa3e84ac59` |
| `gate-report.md` | `sha256:ae777d6a579f8ea04031cbf7e33861626e3349356968c2aa7fc0fea5ebc8eeab` |
| `env.json` | `sha256:8d3f33304665666c0fbf087a1c65b589986e2b6bec8f28c88a3c1c47d503963d` (env `sha256:87a6b3bd…05ff`) |

## The delegation's conditions, checked

1. **Every other criterion is PASS.** Overall status PASS; 14 of 14 non-owner criteria PASS, and
   only SC-076 is `PENDING_OWNER`.
2. **Committed revision, clean checkout.** A fresh `git clone` of branch
   `001-pare-acoustic-recognition` at `add16a5`, then `uv sync --frozen --all-extras`. The only
   additions were the git-ignored pinned cssimg checkout (`tools/fetch_cssimg.py --verify`: pinned
   at `876c7ce`) and the downloaded Piper voice model. `git status` showed 0 changes.
3. **Archived evidence.** The files hashed above are in this folder.
4. **No threshold, metric or evaluation population was changed to reach PASS.** The
   SC-074 *measurement* changed: warm-up, 20 repeats, and a fresh process, so the gate measures
   the same workload as the baseline. The 10% rule itself is unchanged. The reasons are recorded
   in `benchmarks/reference-machine.toml` and `CHANGELOG.md`.

## Basis

The `owner_approval` block inside `gate-report.json` stays null: the gate tool never writes
approvals (FR-060). This file is the approval record. The owner may revoke it by editing it and
ADR 0002.
