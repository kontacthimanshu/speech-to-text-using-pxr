"""One-time, network-enabled maintainer step: a small attributed Speech Commands subset (R-009).

Streams the v0.02 archive and stops as soon as enough clips are found, writing
``<out>/<word>/<speaker>_nohash_<n>.wav`` and ``ATTRIBUTION.md`` (CC BY 4.0). Only reachable
through ``pare --allow-network corpus fetch-speech-commands`` with ``network.enabled = true``.
"""

from __future__ import annotations

import tarfile
import urllib.request
from pathlib import Path, PurePosixPath

from pare.provenance.hashing import sha256_bytes
from pare.provenance.store import write_bytes_atomic

ARCHIVE_URL = (
    "https://storage.googleapis.com/download.tensorflow.org/data/speech_commands_v0.02.tar.gz"
)
ATTRIBUTION = """# Speech Commands v0.02 subset

Licence: Creative Commons Attribution 4.0 International (CC BY 4.0).

Citation: Warden, P. (2018). Speech Commands: A Dataset for Limited-Vocabulary Speech
Recognition. arXiv:1804.03209.

Source: {url}

Speaker identifiers are the dataset's own hashed ids (the part of each file name before
`_nohash_`). Original file names are kept unchanged.

| File | SHA-256 |
|------|---------|
{rows}
"""


def fetch_speech_commands(
    out: Path | str, words: list[str], max_clips: int = 20, *, min_speakers: int = 4
) -> list[str]:
    target = Path(out)
    per_word = max(1, max_clips // max(1, len(words)))
    chosen: dict[str, list[str]] = {w: [] for w in words}
    written: list[tuple[str, str]] = []
    request = urllib.request.Request(ARCHIVE_URL, headers={"User-Agent": "pare-corpus-fetch"})
    with (
        urllib.request.urlopen(request, timeout=60) as response,  # noqa: S310  # nosec B310
        tarfile.open(fileobj=response, mode="r|gz") as archive,
    ):
        for member in archive:
            path = PurePosixPath(member.name.lstrip("./"))
            if (
                not member.isfile()
                or len(path.parts) != 2
                or path.suffix != ".wav"
                or path.parts[0] not in chosen
            ):
                continue
            word, name = path.parts
            speaker = name.split("_nohash_")[0]
            speakers = {n.split("_nohash_")[0] for n in chosen[word]}
            if len(chosen[word]) >= per_word or speaker in speakers:
                continue
            handle = archive.extractfile(member)
            if handle is None:
                continue
            data = handle.read()
            write_bytes_atomic(target / word / name, data, force=True)
            chosen[word].append(name)
            written.append((f"{word}/{name}", sha256_bytes(data)))
            if len(written) >= max_clips:
                break
    rows = "\n".join(f"| `{rel}` | `{sha}` |" for rel, sha in written)
    write_bytes_atomic(
        target / "ATTRIBUTION.md",
        ATTRIBUTION.format(url=ARCHIVE_URL, rows=rows).encode("utf-8"),
        force=True,
    )
    speakers_found = {rel.split("/")[1].split("_nohash_")[0] for rel, _ in written}
    if len(speakers_found) < min_speakers:
        raise RuntimeError(f"only {len(speakers_found)} speakers found; need {min_speakers}")
    return [rel for rel, _ in written]
