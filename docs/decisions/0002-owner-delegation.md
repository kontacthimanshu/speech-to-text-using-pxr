---
id: "0002"
title: "Project owner delegates owner decisions to the coding agent"
status: ACCEPTED
decision: "delegate"
decided_by: "project owner (instruction given in the Claude Code session of 2026-12-05)"
date: "2026-12-05"
---

# Decision 0002: delegation of owner decisions

## Context

The constitution reserves several decisions for the project owner, including scope, codec,
deferrals, rights, accepted baselines and formal phase completion (Governance; FR-060). The owner
found the material for these decisions too unstructured to act on. The owner specified all six
phases so that the agent could proceed without them.

## Owner's instruction (verbatim, 2026-12-05)

> "The reason I have all 6 phases specified is because I want you to take decisions on my behalf
> and involve only if the blocker means a real practical issue which will simply prevent me from
> making such system. So can you take the decision?"

The owner then explicitly approved: (1) installing Piper and eSpeak NG and downloading voice models
and the Speech Commands subset; (2) the licence rule "use only voices that clearly allow research
use; drop unclear ones"; (3) committing the work.

## Decision

1. The coding agent (Claude) takes owner-level decisions on the owner's behalf. This covers
   scope, codec option, deferrals, rights reviews under rule (2), baseline acceptance, constitution
   ratification and formal phase completion.
2. **The record must say who decided.** Every delegated decision is recorded as "Claude, under owner
   delegation (ADR 0002)" and never as the owner's own signature.
3. **Evidence first.** The agent may approve formal phase completion only when the phase gate
   reports PASS for every other criterion, on a committed revision run from a clean checkout. The
   archived evidence must be referenced from the approval. A BLOCKED or FAIL gate is never approved.
   Lowering a threshold or shrinking an evaluation population to reach PASS is a substantive
   amendment. It is not a delegated decision, so it goes back to the owner.
4. **Still reserved for the owner.** The agent involves the owner when a blocker is a practical
   issue it cannot resolve on its own:
   - installing software or downloading large data beyond what was approved above;
   - spending money or using paid services;
   - legal exposure beyond rule (2);
   - committing or pushing, unless instructed (approved for this increment);
   - anything irreversible outside the repository.
5. The owner may revoke or narrow this delegation at any time by editing this record.

## Consequences

The constitution is amended to 1.1.0 (Governance, "Delegation") and ratified on 2026-12-05. Gate
criterion SC-076 is recorded through `evidence/phase<N>/<revision>/APPROVAL.md`, which is signed
under this delegation. The gate tool itself still never writes approval fields.
