# Malformed PXR fixtures (hand-written, task T026)

One document per PXR1 refusal R-01…R-17 (`external/cssimg/.../contracts/pxr-format.md` §7) plus
acoustic-profile violations (`specs/001-pare-acoustic-recognition/contracts/acoustic-pxr-profile.md`).
Bytes are exact on purpose (e.g. CRLF for R-17); `.gitattributes` marks this directory binary.
`manifest.json` maps file -> expected PARE refusal code (`E-PXR-SYNTAX/R-nn`, `E-PXR-NOT-GRAY`,
`E-PXR-DIMENSION`). The RGBA document is valid PXR1 but violates A-01 (RGB only, no alpha) and is
reported as `E-PXR-NOT-GRAY`, because an acoustic matrix is `rgb_equal` with alpha `none`.
