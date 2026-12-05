# Contract: Phase Gate Definition and Evidence Report

**Feature**: `001-pare-acoustic-recognition` | **Status**: Normative | **Schema version**: 1

## 1. Gate definition (`configs/gates/phase1.toml`)

Versioned; its SHA-256 is recorded in every report. Changes require the `gate-change` PR label and
owner review (CODEOWNERS). Thresholds are copied from the spec and MUST NOT differ from it.

```toml
schema_version = 1
gate_id = "phase1"
gate_version = "1.0.0"
spec_ref = "specs/001-pare-acoustic-recognition/spec.md"

[[criteria]]
id = "SC-101"
requirements = ["FR-005", "FR-006"]
evidence = "codec_conformance"          # name of a registered evidence collector
metric = "exact_roundtrip_rate"
op = "=="; threshold = 1.0
min_denominator = 1000                  # randomized matrices, golden fixtures counted separately
requires = ["reference_codec"]          # absent → BLOCKED for the verified-compatibility part

[[criteria]]
id = "SC-106"
requirements = ["FR-009"]
evidence = "quantization"
metric = "max_abs_error_normalized_in_range"
op = "<="; threshold = 0.0019607843137254902   # 0.5/255
tolerance = 1e-12

[[criteria]]
id = "GOV-001"
requirements = ["FR-060"]
evidence = "governance"                 # reads docs/decisions/0001-increment-001-scope.md
metric = "owner_decision_accepted"
op = "=="; threshold = true             # BLOCKED until status ACCEPTED with decided_by and date

[[criteria]]
id = "SC-076"
requirements = ["FR-060"]
evidence = "release_approval"
owner_approval = true                   # only criteria with this flag may be PENDING_OWNER
```

(Full file lists SC-101…SC-107, the Phase 1-applicable common gates SC-070…SC-075, GOV-001 and
SC-076.)

**Two distinct owner checks** — not interchangeable:

| Criterion | What the owner decides | When | Status until decided |
|-----------|------------------------|------|----------------------|
| `GOV-001` | Increment scope, Principle I codec interpretation, recorded deferrals (`docs/decisions/0001-increment-001-scope.md`) | Before implementation is merged | `BLOCKED` — a missing prerequisite, so the gate cannot PASS |
| `SC-076` | Release approval of the phase after reviewing the evidence report | After the gate otherwise passes | `PENDING_OWNER` — tooling never sets it to PASS |

## 2. Report (`gate-report.json`)

```json
{
  "schema_version": 1,
  "phase": 1,
  "gate_id": "phase1",
  "gate_version": "1.0.0",
  "gate_sha256": "sha256:…",
  "status": "PASS | FAIL | BLOCKED",
  "awaiting_owner": ["SC-076"],
  "generated_at": "2026-12-05T00:00:00Z",
  "revision": {"git": "…", "dirty": false, "cssimg_commit": "876c7ce…"},
  "environment": {"env_fingerprint_id": "sha256:…", "...": "EnvironmentFingerprint"},
  "manifests": [{"id": "phase1-fixtures-v1", "sha256": "sha256:…"}],
  "feature_config": {"id": "pare-logmel-ref-v1", "sha256": "sha256:…"},
  "criteria": [
    {
      "id": "SC-101",
      "requirements": ["FR-005", "FR-006"],
      "status": "PASS",
      "metric": "exact_roundtrip_rate",
      "observed": 1.0,
      "numerator": 1000, "denominator": 1000,
      "threshold": {"op": "==", "value": 1.0},
      "uncertainty": {"method": "clopper_pearson_95", "low": 0.9963, "high": 1.0},
      "evidence": ["artifacts/codec/roundtrip.jsonl", "artifacts/codec/differential.jsonl"],
      "reason": null
    }
  ],
  "baselines": {"float32_npy_bytes": 0, "pxr_bytes": 0, "literal_only_bytes": 0},
  "resources": {"latency_ms_p50": 0, "latency_ms_p95": 0, "rtf_p95": 0, "peak_rss_bytes": 0},
  "tests": {"collected": 0, "passed": 0, "failed": 0, "skipped": 0, "xfail": 0},
  "coverage": {"core_line": 0.0, "core_branch": 0.0, "project_line": 0.0},
  "known_weaknesses": ["…"],
  "failures": [],
  "owner_approval": {"approved_by": null, "date": null, "decision": null}
}
```

### Rules

- Criterion statuses are `PASS`, `FAIL`, `BLOCKED` and `PENDING_OWNER`; the overall `status` is only
  `PASS`, `FAIL` or `BLOCKED` (spec SC-075).
- `status` precedence: any criterion `FAIL` → `FAIL`; else any `BLOCKED` → `BLOCKED`; else `PASS`.
  `PENDING_OWNER` criteria are excluded from this calculation and listed in `awaiting_owner`; an
  overall `PASS` with a non-empty `awaiting_owner` means "evidence complete, release not yet
  approved" — never "phase complete" (FR-060).
- `PENDING_OWNER` is valid only for criteria declared `owner_approval = true` (SC-076); on any other
  criterion it is a schema error.
- A criterion is `BLOCKED` when its evidence collector reports missing prerequisites
  (`requires` unmet, missing rights, missing fixtures) and `FAIL` when evidence exists but the
  threshold is not met or `denominator < min_denominator`.
- `skipped` mandatory tests count as BLOCKED for the criterion that depends on them, never PASS.
- `owner_approval` is always null in tool output (FR-060).
- `gate-report.md` is rendered **only** from the JSON (no independent numbers), with a table of
  criteria, denominators, status, and a "Known weaknesses / unfavourable results" section.
- Exit code: 0 PASS, 10 FAIL, 11 BLOCKED.
