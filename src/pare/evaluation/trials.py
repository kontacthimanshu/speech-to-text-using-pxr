"""Trials for rejection fitting and evaluation (data-model §7).

``build_trials(frozen_split, role)`` is shared by ``pare reject fit`` (validation role) and
``pare eval run`` (test role), so both see exactly the same definition of a trial.

* ``truth``: the word, or ``__oov__`` / ``__nonspeech__``;
* ``category``: ``invocab`` | ``oov`` | ``nonspeech``;
* ``source``: an explicit ``synthesis_settings.trial_source`` (set by importers: ``human_cohort``,
  ``human_supplementary``, ``real_noise``) wins; otherwise human recordings are
  ``human_supplementary``, synthetic samples of a fixed-role voice (FR-224) are
  ``synthetic_unseen`` and other synthetic samples are ``synthetic``;
* ``speaker``: the identity group; ``condition``: ``clean`` (noise conditions are added later).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict

from pare.corpus.freeze import FrozenManifest, load_frozen
from pare.corpus.records import CorpusSample
from pare.corpus.registry import CorpusStore
from pare.errors import CorpusRefused
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes
from pare.vocabulary.model import Vocabulary

OOV = "__oov__"
NONSPEECH = "__nonspeech__"
Category = Literal["invocab", "oov", "nonspeech"]
Source = Literal[
    "synthetic", "synthetic_unseen", "human_cohort", "human_supplementary", "real_noise"
]
Role = Literal["reference", "validation", "test"]
_SOURCES = {"synthetic", "synthetic_unseen", "human_cohort", "human_supplementary", "real_noise"}


class Trial(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sample_id: str
    truth: str
    category: Category
    source: Source
    speaker: str
    condition: str = "clean"
    role: Role


def trial_source(sample: CorpusSample) -> str:
    explicit = sample.synthesis_settings.get("trial_source")
    if explicit:
        if explicit not in _SOURCES:
            raise CorpusRefused(
                "E-CORPUS-RECORD",
                "unknown trial_source",
                field="synthesis_settings.trial_source",
                found=explicit,
                required=sorted(_SOURCES),
            )
        return str(explicit)
    if sample.source_type == "human":
        return "human_supplementary"
    if sample.synthesis_settings.get("fixed_role"):
        return "synthetic_unseen"
    return "synthetic"


def trial_for(sample: CorpusSample, role: str, vocabulary: Vocabulary) -> Trial:
    words = set(vocabulary.word_ids)
    if sample.target_kind == "non_speech":
        truth, category = NONSPEECH, "nonspeech"
    elif sample.normalized_text in words:
        truth, category = sample.normalized_text, "invocab"
    else:
        truth, category = OOV, "oov"
    return Trial.model_validate(
        {
            "sample_id": sample.sample_id,
            "truth": truth,
            "category": category,
            "source": trial_source(sample),
            "speaker": sample.identity_group or sample.voice_id or "unknown",
            "role": role,
        }
    )


def _frozen(split: FrozenManifest | str, store: CorpusStore) -> FrozenManifest:
    split_id = split if isinstance(split, str) else split.split_id
    if not store.split_exists(split_id) or store.get_split(split_id).status != "frozen":
        raise CorpusRefused(
            "E-CORPUS-STATE",
            "trials come only from a frozen, uncompromised split",
            field="split",
            found=split_id,
            required="status frozen",
        )
    return load_frozen(split_id, store)


frozen_split = _frozen


def build_trials(
    split: FrozenManifest | str, role: Role, store: CorpusStore, vocabulary: Vocabulary
) -> list[Trial]:
    """Every trial of ``role`` in the frozen split, sorted by sample id."""
    frozen = _frozen(split, store)
    entries = sorted(frozen.roles.get(role, []), key=lambda e: e["sample_id"])
    return [trial_for(store.get_sample(e["sample_id"]), role, vocabulary) for e in entries]


def fitting_trials(trials: Iterable[Trial]) -> list[Trial]:
    """Rejection fitting uses validation-role trials of enrolled voices only (R2-008)."""
    return [t for t in trials if t.role == "validation" and t.source != "synthetic_unseen"]


def trials_sha256(trials: Sequence[Trial]) -> str:
    return sha256_bytes(canonical_json([t.model_dump(mode="json") for t in trials]))
