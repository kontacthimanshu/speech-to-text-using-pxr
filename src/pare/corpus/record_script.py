"""Human cohort recording script (research R2-004, task T053).

Each pseudonymous speaker records every vocabulary word 7 times (takes 1-2 reference, 3
validation, 4-6 test, 7 spare), 10 out-of-vocabulary words twice (test) and 10 s of room silence
(test). Prompts come in a seeded random order per speaker. The expected layout is
``<speaker>/<word>/<take>.wav``, with OOV words under their own folder and silence under
``_silence/1.wav``; ``record-plan.json`` at the root carries the plan for ``corpus import``.
"""

from __future__ import annotations

import json
import random
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

TAKE_ROLES = {
    1: "reference",
    2: "reference",
    3: "validation",
    4: "test",
    5: "test",
    6: "test",
    7: "spare",
}
WORD_TAKES = 7
OOV_TAKES = 2
SILENCE = "_silence"
PLAN_NAME = "record-plan.json"


@dataclass(frozen=True)
class Prompt:
    speaker: str
    word: str
    take: int
    kind: str  # "word" | "oov" | "silence"

    @property
    def path(self) -> str:
        return f"{self.speaker}/{self.word}/{self.take}.wav"

    @property
    def role(self) -> str:
        if self.kind == "word":
            return TAKE_ROLES[self.take]
        return "test"

    @property
    def text(self) -> str:
        return "(10 seconds of room silence)" if self.kind == "silence" else self.word


@dataclass
class RecordPlan:
    speakers: list[str]
    words: list[str]
    oov_words: list[str]
    seed: int
    prompts: dict[str, list[Prompt]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": "pare-record-plan/1",
            "speakers": self.speakers,
            "words": self.words,
            "oov_words": self.oov_words,
            "seed": self.seed,
            "take_roles": {str(k): v for k, v in TAKE_ROLES.items()},
            "prompts": {s: [asdict(p) for p in ps] for s, ps in self.prompts.items()},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RecordPlan:
        plan = cls(data["speakers"], data["words"], data["oov_words"], int(data["seed"]))
        plan.prompts = {s: [Prompt(**p) for p in ps] for s, ps in data["prompts"].items()}
        return plan

    def all_prompts(self) -> list[Prompt]:
        return [p for s in self.speakers for p in self.prompts[s]]


def make_plan(
    speakers: Sequence[str], words: Sequence[str], oov_words: Sequence[str], *, seed: int = 0
) -> RecordPlan:
    plan = RecordPlan(list(speakers), list(words), list(oov_words), seed)
    for speaker in plan.speakers:
        prompts = [Prompt(speaker, w, t, "word") for w in words for t in range(1, WORD_TAKES + 1)]
        prompts += [
            Prompt(speaker, w, t, "oov") for w in oov_words for t in range(1, OOV_TAKES + 1)
        ]
        prompts.append(Prompt(speaker, SILENCE, 1, "silence"))
        random.Random(f"{seed}:{speaker}").shuffle(prompts)  # noqa: S311  # nosec B311
        plan.prompts[speaker] = prompts
    return plan


def write_skeleton(plan: RecordPlan, root: Path) -> Path:
    """Create the speaker/word folders, a ``prompts.txt`` per speaker and ``record-plan.json``."""
    root.mkdir(parents=True, exist_ok=True)
    for speaker, prompts in plan.prompts.items():
        for p in prompts:
            (root / speaker / p.word).mkdir(parents=True, exist_ok=True)
        lines = [f"{k + 1:>3}. {p.text:<28} -> {p.path}" for k, p in enumerate(prompts)]
        (root / speaker / "prompts.txt").write_text(
            "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
        )
    path = root / PLAN_NAME
    path.write_text(
        json.dumps(plan.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    return path


def load_plan(root: Path) -> RecordPlan:
    return RecordPlan.from_dict(json.loads((root / PLAN_NAME).read_text(encoding="utf-8")))


def validate_layout(root: Path, plan: RecordPlan) -> dict[str, list[str]]:
    """Missing and extra takes against the plan (``.wav`` files only)."""
    expected = {p.path for p in plan.all_prompts()}
    found = {
        p.relative_to(root).as_posix()
        for p in root.glob("*/*/*.wav")
        if p.parts[-3] in plan.speakers
    }
    return {"missing": sorted(expected - found), "extra": sorted(found - expected)}
