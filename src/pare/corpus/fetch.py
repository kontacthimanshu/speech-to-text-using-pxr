"""One-time, network-enabled maintainer step: a small attributed Speech Commands subset (R-009).

Streams the v0.02 archive and stops as soon as enough clips are found, writing
``<out>/<word>/<speaker>_nohash_<n>.wav`` and ``ATTRIBUTION.md`` (CC BY 4.0). Only reachable
through ``pare --allow-network corpus fetch-speech-commands`` with ``network.enabled = true``.
"""

from __future__ import annotations

import hashlib
import json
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


def verify_voice_lock(model_dir: Path | str, lock_path: Path | str) -> list[dict[str, str]]:
    """Problems with the downloaded voice models against the pinned lock (empty = all match).

    Every locked file must exist with the pinned size and SHA-256 (ADR 0003, task T056).
    """
    lock = json.loads(Path(lock_path).read_text(encoding="utf-8"))
    root = Path(model_dir)
    problems: list[dict[str, str]] = []
    for name, pin in sorted(lock["files"].items()):
        path = root / name
        if not path.is_file():
            problems.append({"file": name, "problem": "missing"})
            continue
        if path.stat().st_size != int(pin["size_bytes"]):
            problems.append({"file": name, "problem": "size"})
            continue
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
        if digest.hexdigest() != pin["sha256"]:
            problems.append({"file": name, "problem": "sha256"})
    return problems


TAKE_ROLES = ("reference", "validation", "test", "test", "test")


def select_takes(
    takes: dict[str, dict[str, list[str]]], *, speakers_per_word: int = 3, min_takes: int = 5
) -> tuple[dict[str, str], list[str]]:
    """Choose clips for the Phase 2 human set (task T058, FR-206).

    ``takes[word][speaker]`` lists file names. Per word, the first ``speakers_per_word``
    speakers (sorted by id) with at least ``min_takes`` takes are chosen; their first 5 takes
    (by take index) get the roles reference, validation, test, test, test. Returns
    ``({"<word>/<file>": role}, words_without_enough_speakers)``.
    """

    def take_index(name: str) -> int:
        return int(name.rsplit("_nohash_", 1)[1].split(".")[0])

    roles: dict[str, str] = {}
    short: list[str] = []
    for word in sorted(takes):
        chosen = [s for s in sorted(takes[word]) if len(takes[word][s]) >= min_takes][
            :speakers_per_word
        ]
        if len(chosen) < speakers_per_word:
            short.append(word)
        for speaker in chosen:
            for name, role in zip(
                sorted(takes[word][speaker], key=take_index), TAKE_ROLES, strict=False
            ):
                roles[f"{word}/{name}"] = role
    return roles, short


def fetch_speech_commands_selection(
    out: Path | str,
    words: list[str],
    *,
    speakers_per_word: int = 3,
    min_takes: int = 5,
    archive: Path | str | None = None,
) -> dict[str, object]:
    """Stream the archive once; keep the selected word clips and the background-noise files.

    Takes of vocabulary words are staged on disk (``<out>/.staging``) during the single pass and
    the unselected ones are deleted afterwards. ``archive`` reads a local ``.tar.gz`` instead of
    the network (tests). Writes ``ATTRIBUTION.md`` and returns the selection record.
    """
    import shutil

    target = Path(out)
    staging = target / ".staging"
    wanted = set(words)
    takes: dict[str, dict[str, list[str]]] = {w: {} for w in words}
    noise: list[tuple[str, str]] = []
    if archive is None:
        request = urllib.request.Request(ARCHIVE_URL, headers={"User-Agent": "pare-corpus-fetch"})
        stream = urllib.request.urlopen(request, timeout=120)  # noqa: S310  # nosec B310
        source = ARCHIVE_URL
    else:
        stream = Path(archive).open("rb")  # noqa: SIM115 - closed by the with-block below
        source = Path(archive).name
    with stream as response, tarfile.open(fileobj=response, mode="r|gz") as tar:
        for member in tar:
            path = PurePosixPath(member.name.lstrip("./"))
            if not member.isfile() or path.suffix != ".wav" or len(path.parts) != 2:
                continue
            folder, name = path.parts
            if folder != "_background_noise_" and folder not in wanted:
                continue
            handle = tar.extractfile(member)
            if handle is None:
                continue
            data = handle.read()
            if folder == "_background_noise_":
                write_bytes_atomic(target / folder / name, data, force=True)
                noise.append((f"{folder}/{name}", sha256_bytes(data)))
                continue
            speaker = name.split("_nohash_")[0]
            write_bytes_atomic(staging / folder / name, data, force=True)
            takes[folder].setdefault(speaker, []).append(name)
    roles, short = select_takes(takes, speakers_per_word=speakers_per_word, min_takes=min_takes)
    written: list[tuple[str, str]] = []
    for rel in sorted(roles):
        data = (staging / rel).read_bytes()
        write_bytes_atomic(target / rel, data, force=True)
        written.append((rel, sha256_bytes(data)))
    shutil.rmtree(staging, ignore_errors=True)
    rows = "\n".join(f"| `{rel}` | `{sha}` |" for rel, sha in [*written, *noise])
    write_bytes_atomic(
        target / "ATTRIBUTION.md",
        ATTRIBUTION.format(url=source, rows=rows).encode("utf-8"),
        force=True,
    )
    return {
        "source": source,
        "rule": f"first {speakers_per_word} speakers (sorted id) with >= {min_takes} takes; "
        "takes by index: reference, validation, test, test, test",
        "roles": roles,
        "words_without_enough_speakers": short,
        "background_noise": [rel for rel, _ in noise],
        "files": dict([*written, *noise]),
    }
