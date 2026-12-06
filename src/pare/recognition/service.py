"""Recognition service: input -> decoded PXR -> frontend -> matcher -> ranked result (T031).

Input path (Principle I, SC-208): a ``.wav`` is converted by the Phase 1 pipeline into a private
temporary directory (or ``keep_pxr``). An ``.m4a`` is first decoded to a WAV there
(``pare.audio.compressed``, optional ``m4a`` extra) and then converted the same way. Recognition
then reads only the published ``.pxr`` and its sidecar. A ``.pxr`` is read with its sidecar when
present (else ``timing_unknown``). Baseline feature matrices are refused here: they belong to
``pare.evaluation.representations``.
"""

from __future__ import annotations

import math
import tempfile
from collections.abc import Iterable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pare import __version__
from pare.config.loader import config_from_dict
from pare.config.schemas import ProjectConfig
from pare.dictionary.format import LoadedDictionary
from pare.errors import DictionaryRefused, RecognitionRefused
from pare.matching.base import (
    Matcher,
    PreparedDictionary,
    WordScore,
    aggregate_words,
    prepare_dictionary,
)
from pare.matching.frontend import DEFAULT_FRONTEND, FrontendConfig, PreparedUtterance, prepare
from pare.matching.registry import get_matcher
from pare.pxr.acoustic import (
    DecodedPxrMatrix,
    TimingUnknownMatrix,
    read_acoustic_pxr,
    sidecar_path_for,
)
from pare.pxr.port import PxrLimits
from pare.recognition.rejection import RejectionRule, load_rule
from pare.recognition.result import (
    Alignment,
    Candidate,
    InputInfo,
    Outcome,
    Reason,
    RecognitionResult,
    Versions,
)

Source = Path | str | DecodedPxrMatrix | TimingUnknownMatrix
#: The primary path's representation label (baselines use ``baseline:*``; R2-010).
REPRESENTATION = "primary:pxr"


@dataclass(frozen=True)
class _Input:
    matrix: DecodedPxrMatrix | TimingUnknownMatrix
    info: InputInfo
    flags: list[str]


def _limits(cfg: ProjectConfig) -> PxrLimits:
    return PxrLimits(cfg.limits.pxr_max_dimension, cfg.limits.pxr_max_bytes)


def _duration(matrix: DecodedPxrMatrix | TimingUnknownMatrix) -> float | None:
    if isinstance(matrix, DecodedPxrMatrix):
        return float(matrix.timing.original_duration_s)
    return None


def _frames_duration(n_frames: int) -> float:
    """Reference framing (400/160 at 16 kHz): the shortest audio giving ``n_frames`` frames."""
    return (400 + (n_frames - 1) * 160) / 16000


def _convert_wav(path: Path, cfg: ProjectConfig, keep_pxr: Path | None) -> _Input:
    from pare.audio.compressed import decode_to_wav, is_compressed
    from pare.pipeline.convert import convert

    with tempfile.TemporaryDirectory(prefix="pare-recognise-") as scratch:
        root = Path(scratch)
        decoded = None
        if is_compressed(path):
            # Decode once to a float WAV named like the input; Phase 1 then does everything else.
            decoded = decode_to_wav(path, cfg.limits)
            (root / "decoded").mkdir()
            path = root / "decoded" / f"{path.stem}.wav"
            path.write_bytes(decoded.wav_bytes)
        private = cfg.model_copy(
            update={
                "paths": cfg.paths.model_copy(
                    update={"data_root": root / "data", "cache_root": root / "cache"}
                )
            }
        )
        out_dir = keep_pxr if keep_pxr is not None else root / "out"
        record = convert(path, out_dir, private, force=True)
        if record.pxr_path is None or record.sidecar_path is None:
            raise RuntimeError(f"conversion of {path} wrote no PXR/sidecar")
        matrix = read_acoustic_pxr(record.pxr_path, record.sidecar_path, _limits(cfg))
    info = InputInfo(
        kind="wav" if decoded is None else "m4a",
        sha256=str(record.wav_sha256) if decoded is None else decoded.source_sha256,
        pxr_sha256=record.pxr_sha256,
        sidecar=True,
        duration_s=_duration(matrix),
        converted_with=record.feature_config_id,
        decoder=None if decoded is None else f"{decoded.codec} via {decoded.decoder}",
    )
    return _Input(matrix, info, list(record.quality_flags))


def _read_pxr(path: Path, sidecar: Path | None, cfg: ProjectConfig) -> _Input:
    side = sidecar if sidecar is not None else sidecar_path_for(path)
    has_side = side.is_file() or sidecar is not None
    matrix = read_acoustic_pxr(path, side if has_side else None, _limits(cfg))
    return _from_matrix(matrix)


def _from_matrix(matrix: DecodedPxrMatrix | TimingUnknownMatrix) -> _Input:
    timed = isinstance(matrix, DecodedPxrMatrix)
    info = InputInfo(
        kind="pxr",
        sha256=matrix.pxr_sha256,
        pxr_sha256=matrix.pxr_sha256,
        sidecar=timed,
        duration_s=_duration(matrix),
        converted_with=None,
    )
    return _Input(matrix, info, [] if timed else ["timing_unknown"])


def load_input(
    source: Source,
    cfg: ProjectConfig,
    *,
    sidecar: Path | None = None,
    keep_pxr: Path | None = None,
) -> _Input:
    if isinstance(source, (DecodedPxrMatrix, TimingUnknownMatrix)):
        return _from_matrix(source)
    if not isinstance(source, (str, Path)):
        raise TypeError(
            "recognise() accepts a WAV/PXR path or a decoded PXR matrix; baseline feature "
            f"matrices are evaluated only in pare.evaluation (got {type(source).__name__})"
        )
    path = Path(source)
    if path.suffix.lower() in (".wav", ".m4a"):
        return _convert_wav(path, cfg, keep_pxr)
    return _read_pxr(path, sidecar, cfg)


def _check_input(item: _Input, dictionary: LoadedDictionary, cfg: ProjectConfig) -> None:
    matrix = item.matrix
    if isinstance(matrix, DecodedPxrMatrix):
        found = str(matrix.sidecar.feature_config.get("config_id"))
        mapping = matrix.sidecar.mapping.mapping_id
        if (found, mapping) != (dictionary.header.feature_config_id, dictionary.header.mapping_id):
            raise DictionaryRefused(
                "E-DICT-CONFIG",
                "input feature config differs from the dictionary's",
                field="feature_config",
                found=f"{found} {mapping}",
                required=f"{dictionary.header.feature_config_id} {dictionary.header.mapping_id}",
            )
        seconds = float(matrix.timing.original_duration_s)
    else:
        seconds = _frames_duration(int(matrix.gray.shape[1]))
    limit = cfg.recognition.limits.max_input_s
    if seconds > limit:
        raise RecognitionRefused(
            "E-LIMIT-INPUT",
            "recognition input exceeds the duration limit",
            field="duration_s",
            found=round(seconds, 6),
            required=f"<= {limit}",
        )


def _versions(
    dictionary: LoadedDictionary, matcher: Matcher, frontend: FrontendConfig, rule_id: str | None
) -> Versions:
    return Versions(
        pare=__version__,
        dictionary_id=dictionary.header.dictionary_id,
        dictionary_format_version=dictionary.header.format_version,
        dictionary_sha256=dictionary.header.content_sha256,
        matcher_id=matcher.matcher_id,
        frontend_id=frontend.frontend_id,
        rejection_rule_id=rule_id,
        feature_config_id=dictionary.header.feature_config_id,
    )


def margin_of(words: Sequence[WordScore]) -> float | None:
    """Relative margin ``(d2 - d1) / d1`` over the best *other* word (None if undefined)."""
    if len(words) < 2 or words[0].distance_norm <= 0.0:
        return None
    d1, d2 = words[0].distance_norm, words[1].distance_norm
    return (d2 - d1) / d1


@dataclass(frozen=True)
class Scored:
    """Everything a decision needs: the prepared query and the ranked words."""

    query: PreparedUtterance
    words: list[WordScore]


def score_query(
    query: PreparedUtterance,
    prepared: PreparedDictionary,
    matcher: Matcher,
    *,
    max_cells: int | None,
) -> Scored:
    if query.status != "ok":
        return Scored(query, [])
    params = matcher.params
    scores = matcher.score(query, prepared, max_cells=max_cells)
    words = aggregate_words(
        scores, word_score=str(params.get("word_score", "min")), k=int(str(params.get("k", 1)))
    )
    return Scored(query, words)


def decide(scored: Scored, rule: RejectionRule | None) -> tuple[Outcome, Reason | None, list[str]]:
    """Outcome, reason and extra flags. Without a rule nothing is ever ``recognised``."""
    if scored.query.status == "no_speech":
        return "rejected", "no_speech", []
    if scored.query.status == "too_short" or not scored.words:
        return "rejected", "duration_out_of_range", []
    if rule is None:
        return "uncertain", None, ["no_rejection_rule"]
    outcome, reason = rule.decide("ok", scored.words[0].distance_norm, margin_of(scored.words))
    return outcome, reason, []


def recognise(
    source: Source,
    dictionary: LoadedDictionary,
    *,
    matcher: Matcher | None = None,
    rule: RejectionRule | None = None,
    top: int = 3,
    cfg: ProjectConfig | None = None,
    sidecar: Path | None = None,
    keep_pxr: Path | None = None,
    frontend: FrontendConfig = DEFAULT_FRONTEND,
) -> RecognitionResult:
    """Recognise one WAV or PXR file (or decoded PXR matrix) against ``dictionary``."""
    config = cfg or config_from_dict({}, Path.cwd())
    chosen = matcher or get_matcher(config.recognition.matcher)
    if rule is None and config.recognition.rejection_rule is not None:
        rule = load_rule(config.recognition.rejection_rule)
    if rule is not None:
        rule.check(
            matcher_id=chosen.matcher_id,
            dictionary_sha256=dictionary.header.content_sha256,
            frontend_id=frontend.frontend_id,
            representation=REPRESENTATION,
        )
    item = load_input(source, config, sidecar=sidecar, keep_pxr=keep_pxr)
    _check_input(item, dictionary, config)
    query = prepare(item.matrix, frontend)
    prepared = prepare_dictionary(dictionary, frontend)
    scored = score_query(query, prepared, chosen, max_cells=config.recognition.limits.max_dtw_cells)
    outcome, reason, extra = decide(scored, rule)
    rejected_early = reason in ("no_speech", "duration_out_of_range")
    shown = [] if rejected_early else scored.words[: max(1, top)]
    candidates = [
        Candidate(
            rank=k + 1,
            word=w.word_id,
            distance_raw=w.distance_raw,
            distance_norm=w.distance_norm,
            best_template_id=w.best_template_id,
        )
        for k, w in enumerate(shown)
    ]
    alignment = None
    if candidates:
        path = chosen.align(query, prepared.utterance(candidates[0].best_template_id))
        if path is not None:
            alignment = Alignment(
                pairs=path.pairs,
                query_frames=path.query_frames,
                template_frames=path.template_frames,
                seconds=path.seconds,
            )
    margin = margin_of(scored.words) if candidates else None
    return RecognitionResult(
        input=item.info,
        outcome=outcome,
        word=candidates[0].word if outcome == "recognised" else None,
        reason=reason,
        margin=None if margin is None or not math.isfinite(margin) else margin,
        candidates=candidates,
        alignment=alignment,
        versions=_versions(dictionary, chosen, frontend, None if rule is None else rule.rule_id),
        quality_flags=sorted(set(item.flags) | set(query.flags) | set(extra)),
    )


def recognise_batch(
    sources: Iterable[Source],
    dictionary: LoadedDictionary,
    *,
    jobs: int = 1,
    **kwargs: Any,
) -> Iterator[RecognitionResult]:
    """Recognise many inputs; results come back in input order whatever ``jobs`` is."""
    items = list(sources)
    prepare_dictionary(dictionary, kwargs.get("frontend", DEFAULT_FRONTEND))
    if jobs <= 1:
        for item in items:
            yield recognise(item, dictionary, **kwargs)
        return
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        yield from pool.map(lambda s: recognise(s, dictionary, **kwargs), items)
