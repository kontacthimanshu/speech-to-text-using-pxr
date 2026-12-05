# PXR integration (PXR1 reuse and the two codec backends)

PARE stores acoustic matrices as **unmodified PXR1 documents**. It does not define a new schema,
colour encoding, compression or file extension (Constitution Principle I). This page records the
exact codec PARE reuses, how to obtain and build it, and how PARE's two backends relate to it
(research R-001, R-002; plan Complexity Tracking #1).

## The pinned reference

| Item | Value |
|------|-------|
| Repository | `https://github.com/kontacthimanshu/css-approximation-of-an-image.git` |
| Commit | `876c7ce6361732a84136ca0c8383f298a4b4682e` |
| Local path | `external/cssimg/` (git-ignored, created by `tools/fetch_cssimg.py`) |
| Normative contract | `external/cssimg/specs/003-pxr-compact-representation/contracts/pxr-format.md` |
| CLI contract | `external/cssimg/specs/003-pxr-compact-representation/contracts/cli.md` |
| .NET SDK | `10.0.302` (pinned by the repo's own `global.json`, `rollForward: latestPatch`) |

### Why a pinned checkout instead of a git submodule

Task T004 called for a git submodule. This repository was initialised with git's **SHA-256** object
format and cssimg uses **SHA-1**; git refuses the combination (`cannot add a submodule of a
different hash algorithm`). The equivalent guarantee is provided by `tools/fetch_cssimg.py`, which
clones the repository, checks out the pinned commit and verifies both the commit and the presence
of the normative contract. `python tools/fetch_cssimg.py --verify` re-checks an existing checkout
offline; CI and the gate record the commit they ran against.

```powershell
uv run python tools/fetch_cssimg.py                 # clone + pin (one-time, needs network)
uv run python tools/fetch_cssimg.py --verify        # offline check of the pin
dotnet build external/cssimg/src/Cssimg.Cli -c Release "-p:WarningsNotAsErrors=NU1901%3BNU1902%3BNU1903%3BNU1904"
```

### Build note: NuGet advisories at the pinned commit

The pinned commit builds with `TreatWarningsAsErrors`. Security advisories published after the pin
for its dependency `SixLabors.ImageSharp 3.1.12` (GHSA-gwg2-r3hj-4w44, GHSA-wmxv-xphr-5c9g,
GHSA-j3p4-wp97-rph4, GHSA-j9gm-c75j-xc9q) are reported by NuGet audit as NU1902/NU1903 and therefore
fail a plain `dotnet build`. PARE does **not** modify the pinned source; it builds with
`WarningsNotAsErrors` for the NuGet audit codes only, which keeps the advisories visible as warnings
and changes no compiled code. Exposure is limited: PARE's reference backend only passes ImageSharp
PNG files that PARE itself has just written. Upgrading ImageSharp is a decision for the cssimg
owner (a new pinned commit), not for PARE.

## Two backends, one format

| Backend | What it is | Role |
|---------|------------|------|
| `native` (`pare.pxr.native`) | Pure-Python PXR1 reader and canonical writer | Runtime codec when the owner chooses option A; must be byte-identical to the reference |
| `reference` (`pare.pxr.reference`) | Runs the pinned `cssimg pxr` CLI | Conformance oracle, golden-fixture generator, independent decoder |

* **Encode (reference):** the matrix is written as a lossless 8-bit RGB PNG (`pare.pxr.png`) and
  converted with `cssimg pxr encode <png> --from image --format rgb --pxr-profile readable --json`.
* **Decode (reference):** `cssimg pxr render <doc> --out <png> --raster png --force --json`, then the
  PNG (8-bit RGBA, colour type 6, as cssimg writes it) is read by `pare.pxr.png`. The native PXR
  parser is never involved, so the oracle stays independent of the code it checks.
* **Conformance claim:** a native document is reported `verified` only when the differential suite
  (`tests/codec/test_differential_reference.py`, golden set plus at least 1 000 randomized matrices)
  passed against the pinned reference; otherwise `unverified` (golden fixtures only) or `blocked`.
* **Which backend is the default** is configuration (`pxr.backend` in `pare.toml`, or
  `--pxr-backend`). The choice belongs to the project owner in
  [decision record 0001](decisions/0001-increment-001-scope.md): option A (`native` default) or
  option B (`reference` default). No code changes either way.

## What PARE adds around PXR1

Only an external sidecar `<stem>.pxr.meta.json` bound to the document by SHA-256, carrying axes,
grayscale mapping, timing and lineage, as specified in
`specs/001-pare-acoustic-recognition/contracts/acoustic-pxr-profile.md`. The PXR1 bytes themselves
are plain, canonical, `Readable`-profile documents that any conforming PXR1 reader decodes.
