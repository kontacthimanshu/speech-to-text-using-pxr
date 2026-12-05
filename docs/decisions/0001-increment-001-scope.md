---
id: "0001"
title: "Increment 001 scope and the Principle I codec interpretation"
status: ACCEPTED
decision: "A"
decided_by: "Claude, under owner delegation (docs/decisions/0002-owner-delegation.md)"
date: "2026-12-05"
---

# Decision 0001 — Increment 001 scope and the Principle I codec interpretation

> **Owner decision record.** Only the project owner, or the agent under the owner's written
> delegation (ADR 0002), fills in `status: ACCEPTED`, `decision`, `decided_by` and `date`
> (FR-060). Until it is accepted, gate criterion `GOV-001` reports **BLOCKED**.

## 1. Scope of increment 001

Approve (or amend) the increment 001 scope exactly as listed in
`specs/001-pare-acoustic-recognition/plan.md`:

* Functional requirements FR-001–FR-011, the Phase 1 portions of FR-013–FR-027, and FR-046–FR-060.
* Success criteria SC-101–SC-107 and the Phase 1-applicable common gates SC-070–SC-076.
* User stories US1 (WAV→PXR), US2 (corpus factory, Phase 1 portion) and US8 (automated gates).

## 2. Principle I — "the existing approved PXR codec MUST be reused"

The approved codec is the C# cssimg implementation (pinned at `876c7ce`). PARE's runtime is Python.
Choose one option; the default backend is configuration (`pxr.backend`), so neither needs code
changes.

| Option | Default backend | C# cssimg codec role | Consequence |
|--------|-----------------|----------------------|-------------|
| **A** | `native` (pure Python, byte-identical) | Authority: generates every golden fixture, differential oracle, independent decoder | Offline runtime without .NET; native output may only be claimed compatible while the differential suite passes against the pinned reference (`reference_conformance = verified`) |
| **B** | `reference` (runs the C# CLI) | Runtime codec and authority | Every conversion needs the .NET SDK and the built CLI; slower (process + PNG round trip per document); `native` kept as a tested optimisation |

## 3. Recorded deferrals (partial coverage in increment 001)

| Requirement | Deferred part | Target |
|-------------|---------------|--------|
| FR-003 | Comparison of an alternate feature configuration against the reference | When a second feature config is introduced |
| FR-012 | Full 5 000-recording, ≥ 10-voice isolated-word corpus plan | Increment 002 |
| FR-016 | Reverberation, microphone filtering, sample-rate and timing augmentations (gain + noise are delivered) | Increments 002/003 |
| FR-024 | Independent phonetic label audit tooling (only the `Annotation` interface and the `human_verified` guard exist) | Increment 004 |

## 4. Constitution ratification

`.specify/memory/constitution.md` is version 1.0.0 **(proposed)**; ratification date pending.
Record the ratification here (or in the constitution footer) when it happens.

## Owner decision

Decided 2026-12-05 by Claude under owner delegation (ADR 0002).

* **Scope (§1): approved as planned.** Everything in scope is implemented and tested; the gaps
  that remain are listed in §3 and do not block Phase 2.
* **Codec option (§2): A.** `native` is the default backend, and the pinned C# cssimg codec is the
  authority. Evidence: 2,020/2,020 exact round-trips, and the live differential suite is
  byte-identical to cssimg (`reference_conformance = verified`). Option A keeps the runtime offline
  without .NET and avoids a process launch and PNG round trip per document. The native codec may be
  called compatible only while the differential suite keeps passing.
* **Deferrals (§3): accepted.** Each one belongs to a later phase that consumes it (FR-012 in
  increment 002, FR-016 in 002/003, FR-024 in 004, FR-003 when a second feature config exists).
* **Constitution ratified on: 2026-12-05.** It was ratified as version 1.1.0, which adds the
  Governance "Delegation" clause.
