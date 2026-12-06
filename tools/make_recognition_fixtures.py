"""Generate the committed recognition fixture corpus ``fixtures/recognition/`` (task T018).

The corpus is a complete PARE data root built from the transparent formant synthesizer in
``pare.tools.recognition_fixtures`` (fake provider; never generated-speech evidence):

* 6 words (bed bad house mouse yes no) and 2 OOV words (table paper);
* 3 enrolled voices with grid roles 3 reference, 1 validation and 2 test per (voice, word), and
  1 test-only voice (``fixed_role = "test"``, FR-224) with 2 test takes per word;
* OOV: ``table`` in validation and ``paper`` in test for each enrolled voice, both in test for the
  test-only voice;
* 8 seeded noise and silence clips (4 validation, 4 test);
* every sample converted to PXR + sidecar (+ float log-Mel) with the Phase 1 pipeline, and the
  split ``fixture-v1`` frozen.

``hashes.json`` pins the WAV and PXR hash of every sample and the frozen split hash; the
regression test ``tests/regression/test_recognition_fixtures.py`` checks it.

Usage: ``uv run python tools/make_recognition_fixtures.py [--out fixtures/recognition]``
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from pare.corpus.pxr_store import CorpusPxr
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_file
from pare.tools.recognition_fixtures import (
    FIXTURE_SPLIT,
    FIXTURE_VOCABULARY,
    build_store,
    fixture_items,
)

REPO = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=REPO / "fixtures" / "recognition")
    args = parser.parse_args(argv)
    out: Path = args.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    store, frozen = build_store(out, fixture_items(), split_id=FIXTURE_SPLIT)
    pxr = CorpusPxr(out)
    samples = {
        s.sample_id: {
            "wav": s.checksums["wav"],
            "pxr": sha256_file(pxr.pxr_path(s)),
            "split": s.split,
            "text": s.intended_text,
            "voice_id": s.voice_id,
        }
        for s in store.samples()
    }
    (out / "vocabulary.toml").write_text(FIXTURE_VOCABULARY, encoding="utf-8")
    manifest = {
        "split_id": FIXTURE_SPLIT,
        "frozen_sha256": frozen.frozen_sha256,
        "n_samples": len(samples),
        "samples": samples,
    }
    (out / "hashes.json").write_bytes(canonical_json(manifest))
    print(f"wrote {len(samples)} samples to {out} (frozen {frozen.frozen_sha256})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
