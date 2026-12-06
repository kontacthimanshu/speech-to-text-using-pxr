"""Deterministic dictionary builder (data-model §3, contracts/cli.md ``dict build``).

Templates are the decoded PXR of every *reference*-role sample of a frozen split whose word is in
the vocabulary (rule ``all-reference-v1``). The builder reads sample records, the frozen manifest
and each template's ``.pxr`` + sidecar, nothing else: no audio and no float features.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from pare import __version__
from pare.config.schemas import RecognitionLimits
from pare.corpus.freeze import FrozenManifest, load_frozen
from pare.corpus.pxr_store import CorpusPxr
from pare.corpus.records import CorpusSample
from pare.corpus.registry import CorpusStore
from pare.dictionary.crossdup import check_cross_duplicates
from pare.dictionary.format import SUFFIX, DictionaryHeader, TemplateEntry, write_dictionary
from pare.errors import CorpusRefused, DictionaryRefused, RecognitionRefused, SidecarRefused
from pare.features import REFERENCE_CONFIG, AcousticFeatureConfig
from pare.vocabulary.model import Vocabulary

TEMPLATE_RULE = "all-reference-v1"


@dataclass(frozen=True)
class DictionaryBuild:
    header: DictionaryHeader
    path: Path
    report: dict[str, Any] = field(default_factory=dict)


def _split_refusal(message: str, found: Any) -> DictionaryRefused:
    return DictionaryRefused(
        "E-DICT-SPLIT", message, field="split", found=found, required="a frozen split"
    )


def resolve_frozen(split: FrozenManifest | str, store: CorpusStore) -> FrozenManifest:
    """The frozen manifest, refusing draft, unknown and compromised splits (``E-DICT-SPLIT``)."""
    split_id = split if isinstance(split, str) else split.split_id
    if not store.split_exists(split_id):
        raise _split_refusal("split does not exist", split_id)
    status = store.get_split(split_id).status
    if status != "frozen":
        raise _split_refusal(f"split is {status}", split_id)
    try:
        frozen = load_frozen(split_id, store)
    except CorpusRefused as exc:
        raise _split_refusal(exc.message, split_id) from exc
    if not isinstance(split, str) and split.frozen_sha256 != frozen.frozen_sha256:
        raise _split_refusal("frozen manifest differs from the stored one", split_id)
    return frozen


def word_of(sample: CorpusSample) -> str | None:
    """The word a sample says (``None`` for non-speech)."""
    if sample.target_kind == "non_speech":
        return None
    return sample.normalized_text or None


def fixed_role(sample: CorpusSample) -> str | None:
    value = sample.synthesis_settings.get("fixed_role")
    return str(value) if value else None


def build_dictionary(
    split: FrozenManifest | str,
    vocabulary: Vocabulary,
    store: CorpusStore,
    *,
    dictionary_id: str,
    out_dir: Path,
    partial: bool = False,
    limits: RecognitionLimits | None = None,
    feature_config: AcousticFeatureConfig = REFERENCE_CONFIG,
    force: bool = True,
) -> DictionaryBuild:
    frozen = resolve_frozen(split, store)
    lim = limits or RecognitionLimits()
    words = set(vocabulary.word_ids)
    pxr = CorpusPxr(store.data_root)
    templates: list[tuple[TemplateEntry, NDArray[np.uint8]]] = []
    ignored: list[dict[str, str]] = []
    mapping_ids: set[str] = set()
    for ref in frozen.roles.get("reference", []):
        sample = store.get_sample(ref["sample_id"])
        word = word_of(sample)
        if fixed_role(sample) is not None:
            ignored.append({"sample_id": sample.sample_id, "reason": "fixed_role_voice"})
            continue
        if word is None or word not in words:
            ignored.append({"sample_id": sample.sample_id, "reason": "not_in_vocabulary"})
            continue
        if len(templates) >= lim.max_templates:
            raise RecognitionRefused(
                "E-LIMIT-DICT",
                "too many templates",
                field="templates",
                found=len(templates) + 1,
                required=lim.max_templates,
            )
        try:
            decoded = pxr.read(sample, feature_config=feature_config)
        except SidecarRefused as exc:
            if exc.code != "E-SIDECAR-CONFIG-MISMATCH":
                raise
            raise DictionaryRefused(
                "E-DICT-CONFIG",
                "template feature config differs from the dictionary's",
                field="feature_config",
                found=exc.found,
                required=exc.required,
            ) from exc
        mapping_ids.add(decoded.sidecar.mapping.mapping_id)
        entry = TemplateEntry(
            template_id=f"{word}/{sample.voice_id}/{sample.sample_id}",
            word_id=word,
            voice_id=str(sample.voice_id),
            identity_group=str(sample.identity_group),
            source_type=sample.source_type,
            sample_id=sample.sample_id,
            pxr_sha256=decoded.pxr_sha256,
            n_mels=int(decoded.gray.shape[0]),
            n_frames=int(decoded.gray.shape[1]),
            offset=0,
        )
        templates.append((entry, decoded.gray))
    if len(mapping_ids) > 1:
        raise DictionaryRefused(
            "E-DICT-CONFIG",
            "templates use different grayscale mappings",
            field="mapping",
            found=sorted(mapping_ids),
            required="one mapping",
        )
    present = {entry.word_id for entry, _ in templates}
    missing = sorted(words - present)
    if missing and not partial:
        raise DictionaryRefused(
            "E-DICT-MISSING-WORD",
            "vocabulary words without a reference template",
            field="vocabulary",
            found=",".join(missing),
            required="every word, or --partial",
        )
    crossdup = check_cross_duplicates(
        sorted(((e.template_id, e.word_id, g) for e, g in templates), key=lambda t: t[0]),
        feature_config,
    )
    if crossdup.duplicates:
        first = crossdup.duplicates[0]
        raise DictionaryRefused(
            "E-DICT-CROSSDUP",
            "templates of different words are near-duplicates (possible mislabelling)",
            field="templates",
            found=f"{len(crossdup.duplicates)} pairs, e.g. {first['a']} ~ {first['b']}",
            required=f"normalised DTW >= {crossdup.threshold:.4g} (dup_ratio x q)",
        )
    header = DictionaryHeader(
        dictionary_id=dictionary_id,
        vocabulary_id=vocabulary.vocabulary_id,
        vocabulary_sha256=vocabulary.content_sha256,
        split_id=frozen.split_id,
        split_frozen_sha256=frozen.frozen_sha256,
        feature_config_id=feature_config.config_id,
        mapping_id=mapping_ids.pop() if mapping_ids else feature_config.quantization.mapping_id,
        template_rule=TEMPLATE_RULE,
        builder_version=__version__,
        partial=bool(missing),
    )
    path = Path(out_dir) / f"{dictionary_id}{SUFFIX}"
    final = write_dictionary(path, header, templates, force=force)
    report = {
        "dictionary_id": dictionary_id,
        "content_sha256": final.content_sha256,
        "n_templates": final.n_templates,
        "templates_per_word": {
            w: sum(1 for e, _ in templates if e.word_id == w) for w in sorted(present)
        },
        "missing_words": missing,
        "ignored": sorted(ignored, key=lambda e: e["sample_id"]),
        "cross_duplicates": crossdup.to_dict(),
    }
    return DictionaryBuild(final, path, report)
