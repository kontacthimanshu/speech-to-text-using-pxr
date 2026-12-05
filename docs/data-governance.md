# Data governance: retention, consent, licensing, secrets, logging

This applies to every artifact under the data root (`paths.data_root`, default `data/`) and to
fixtures committed to the repository. Principle VI and FR-007, FR-020 and FR-024 apply.

## Retention and deletion

| Policy | Behaviour |
|--------|-----------|
| `retain` (default) | Original WAV bytes are kept as `recordings/<sha256>.wav` and canonical PCM16 as `pcm/<sha256>.pcm16` in the content store, so every PXR's lineage stays resolvable. |
| `delete_after_features` | Both are deleted **only after** a verified conversion succeeds. Each deletion appends a `RetentionEvent` (`artifact_kind`, `sha256`, `policy`, `at_utc`, `reason`) to `retention-log.jsonl`, and the hash joins `deleted-registry.txt`. |

* Deleted content is never silently regenerated. Converting, importing or bundling a hash in the
  deleted registry is refused with `E-RETENTION-DELETED`.
* A failed verification never deletes anything.
* Export bundles exclude samples whose originals were deleted and list them with reason
  `retention_deleted`.
* The `.pxr`, its sidecar and `.logmel.npy` remain after deletion. Reconstruction needs only the PXR
  and its sidecar.

Set the policy in `pare.toml` (`[retention] default_policy`) or per run with
`pare convert --retention delete_after_features`.

## Consent and licensing

* Every corpus sample carries `rights_ref`. Rights records (`configs/rights/*.toml`) hold the
  licence, attribution, source URL, retention policy and `rights_status`.
* Only voices whose `rights_status = "approved"` may generate. Samples whose rights record is
  missing or not approved are excluded from formal evidence and from export bundles.
* Imported clips without a rights record are stored as `invalid` and never counted.
* Voice cloning and impersonation are prohibited. Only licensed synthetic voices or consented
  voice models may be configured.
* Human speech (for example Speech Commands, CC BY 4.0) keeps its attribution in `ATTRIBUTION.md`
  and in the rights record. Licensed corpora that may not be redistributed (for example TIMIT) are
  never committed.

## Secrets

* Credentials live only in environment variables. Configuration files are rejected
  (`E-CONFIG-SECRET`) if they contain key, secret, token, password or credential fields.
* Local providers (Piper, eSpeak NG) need no credentials. Cloud adapters are out of scope for this
  increment and would read credentials from the environment only.
* Engine subprocesses are started with list arguments and no shell. Text reaches them through
  stdin, never on the command line.

## Logging

* Logs never contain raw audio, transcripts, labelled file paths or speaker identifiers. Arrays are
  summarised by shape (`RedactingFilter`), and the importer logs counts only.
* JSON outputs report hashes and identifiers, not personal content. Human-speech transcripts
  appear only in sample records under the data root.

## Quarantine

* Generated audio that fails quality checks (refused audio, shorter than 0.1 s or over the
  duration limit, RMS below −60 dBFS, more than 1% clipped samples, provider error, or an
  augmentation that changes duration) is stored as `quarantined:<reason>`.
* Quarantined audio is retained for review but excluded from all counts, coverage and evidence.
* `pare corpus validate` reports quarantines by reason. Review them before committing a corpus
  fixture.

## Splits and frozen manifests

* Frozen manifests are immutable and hashed. Modifying one is refused (`E-SPLIT-FROZEN`), and
  tampering is detected (`E-SPLIT-HASH`).
* A compromised split (`pare corpus audit --frozen ID --mark-compromised --reason ...`) is
  terminal. Its results are retained and a new split id is required.
