"""Evaluation runs (data-model §7, task T067).

``run_evaluation`` scores every trial of a frozen split's role (from :func:`build_trials`, the same
definition ``reject fit`` uses) under one representation and the frozen rule, for each declared
condition, and writes the ``EvalRun`` files to ``<out>/<run_id>/``:

``run.json``, ``trials.jsonl`` (per-trial latency), ``metrics.json`` (with the rule's operating
point on this role), ``confusion.csv``, ``per_speaker.csv`` and ``tradeoff.csv``.

Results are grouped by trial source - enrolled synthetic voices (``synthetic``), held-out voices
(``synthetic_unseen``), the human cohort, the Speech Commands supplement and real noise - and by
condition, and are never pooled across those groups.
"""

from __future__ import annotations

import csv
import io
import json
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pare.config.schemas import ProjectConfig
from pare.corpus.registry import CorpusStore
from pare.dictionary.format import LoadedDictionary
from pare.evaluation.representations import CONDITIONS, Condition, check_representation
from pare.evaluation.scoring import TrialOutcome, score_many
from pare.evaluation.trials import Role, Trial, build_trials, frozen_split, trials_sha256
from pare.evaluation.uncertainty import cluster_bootstrap, wilson
from pare.matching.base import Matcher
from pare.matching.frontend import DEFAULT_FRONTEND
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes
from pare.recognition.rejection import RejectionRule, TrialScores, tradeoff
from pare.vocabulary.model import Vocabulary

SCHEMA = "pare-eval-run/1"
NOT_RECOGNISED = "__not_recognised__"


@dataclass(frozen=True)
class Metric:
    name: str
    numerator: int
    denominator: int
    value: float | None
    ci95: tuple[float, float] | None
    ci95_wilson: tuple[float, float] | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "numerator": self.numerator,
            "denominator": self.denominator,
            "value": self.value,
            "ci95": list(self.ci95) if self.ci95 else None,
            "ci95_wilson": list(self.ci95_wilson) if self.ci95_wilson else None,
        }


def rate(
    name: str,
    outcomes: Sequence[TrialOutcome],
    hit: Callable[[TrialOutcome], bool],
    *,
    resamples: int = 2000,
    seed: int = 0,
) -> Metric:
    """``hit`` rate with a speaker-cluster bootstrap and a Wilson interval."""
    n = len(outcomes)
    x = sum(1 for o in outcomes if hit(o))
    if n == 0:
        return Metric(name, 0, 0, None, None, None)
    per: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for o in outcomes:
        per[o.trial.speaker][0] += int(hit(o))
        per[o.trial.speaker][1] += 1
    clusters = [(v[0], v[1]) for _, v in sorted(per.items())]
    return Metric(
        name,
        x,
        n,
        round(x / n, 6),
        cluster_bootstrap(clusters, resamples=resamples, seed=seed),
        wilson(x, n),
    )


def _top1(o: TrialOutcome) -> bool:
    return o.top_word == o.trial.truth


def _top3(o: TrialOutcome) -> bool:
    return o.trial.truth in [c[0] for c in o.candidates[:3]]


def _not_recognised(o: TrialOutcome) -> bool:
    return o.outcome != "recognised"


def _recognised_correct(o: TrialOutcome) -> bool:
    return o.outcome == "recognised" and _top1(o)


def group_metrics(outcomes: Sequence[TrialOutcome], **kw: Any) -> dict[str, Any]:
    """The five Phase 2 rates (research R2-008 metric definitions) over one group."""
    invocab = [o for o in outcomes if o.trial.category == "invocab"]
    unknown = [o for o in outcomes if o.trial.category != "invocab"]
    metrics = [
        rate("top1", invocab, _top1, **kw),
        rate("top3", invocab, _top3, **kw),
        rate("invocab_false_rejection", invocab, _not_recognised, **kw),
        rate("recognised_and_correct", invocab, _recognised_correct, **kw),
        rate("unknown_rejection", unknown, _not_recognised, **kw),
    ]
    return {
        "n_trials": len(outcomes),
        "n_speakers": len({o.trial.speaker for o in outcomes}),
        "crashes": sum(1 for o in outcomes if o.outcome == "error"),
        "refused": sum(1 for o in outcomes if o.outcome == "refused"),
        "metrics": {m.name: m.to_dict() for m in metrics},
    }


def compute_metrics(
    outcomes: Sequence[TrialOutcome], rule: RejectionRule | None, **kw: Any
) -> dict[str, Any]:
    """Per condition x source groups, plus the frozen rule's operating point (clean, enrolled)."""
    groups: dict[str, dict[str, list[TrialOutcome]]] = defaultdict(lambda: defaultdict(list))
    for o in outcomes:
        groups[o.condition][o.trial.source].append(o)
    by_condition = {
        cond: {src: group_metrics(items, **kw) for src, items in sorted(sources.items())}
        for cond, sources in sorted(groups.items())
    }
    point: dict[str, Any] | None = None
    if rule is not None:
        clean = [o for o in outcomes if o.condition == "clean"]
        enrolled = [o for o in clean if o.trial.source != "synthetic_unseen"]
        inv = [o for o in enrolled if o.trial.category == "invocab"]
        unk = [o for o in enrolled if o.trial.category != "invocab"]
        point = {
            "tau_distance": rule.tau_distance,
            "tau_margin": rule.tau_margin,
            "population": "clean condition, every source except synthetic_unseen",
            "unknown_rejection": rate("unknown_rejection", unk, _not_recognised, **kw).to_dict(),
            "invocab_false_rejection": rate(
                "invocab_false_rejection", inv, _not_recognised, **kw
            ).to_dict(),
        }
    return {"by_condition": by_condition, "operating_point": point}


def decided_label(o: TrialOutcome) -> str:
    return o.top_word or NOT_RECOGNISED if o.outcome == "recognised" else NOT_RECOGNISED


def confusion_rows(outcomes: Iterable[TrialOutcome]) -> list[list[str]]:
    """Truth x decision (recognised word, or ``__not_recognised__``) counts, clean condition."""
    counts: Counter[tuple[str, str]] = Counter(
        (o.trial.truth, decided_label(o)) for o in outcomes if o.condition == "clean"
    )
    truths = sorted({t for t, _ in counts})
    labels = [*sorted({p for _, p in counts} - {NOT_RECOGNISED}), NOT_RECOGNISED]
    rows = [["truth", *labels]]
    rows += [[t, *(str(counts[(t, p)]) for p in labels)] for t in truths]
    return rows


def per_speaker_rows(outcomes: Iterable[TrialOutcome]) -> list[list[str]]:
    groups: dict[tuple[str, str, str], list[TrialOutcome]] = defaultdict(list)
    for o in outcomes:
        groups[(o.condition, o.trial.source, o.trial.speaker)].append(o)
    rows = [
        [
            "condition",
            "source",
            "speaker",
            "n_invocab",
            "top1",
            "top3",
            "invocab_false_rejection",
            "n_unknown",
            "unknown_rejection",
        ]
    ]
    for (cond, src, spk), items in sorted(groups.items()):
        inv = [o for o in items if o.trial.category == "invocab"]
        unk = [o for o in items if o.trial.category != "invocab"]

        def frac(xs: list[TrialOutcome], f: Callable[[TrialOutcome], bool]) -> str:
            return f"{sum(map(f, xs)) / len(xs):.6f}" if xs else ""

        rows.append(
            [
                cond,
                src,
                spk,
                str(len(inv)),
                frac(inv, _top1),
                frac(inv, _top3),
                frac(inv, _not_recognised),
                str(len(unk)),
                frac(unk, _not_recognised),
            ]
        )
    return rows


def as_scores(outcomes: Iterable[TrialOutcome]) -> list[TrialScores]:
    return [
        TrialScores(
            sample_id=o.trial.sample_id,
            truth=o.trial.truth,
            category=o.trial.category,
            source=o.trial.source,
            role=o.trial.role,
            status=o.status,  # type: ignore[arg-type]
            top_word=o.top_word,
            d1=o.d1,
            margin=o.margin,
        )
        for o in outcomes
    ]


def _csv(rows: list[list[str]]) -> str:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    return buf.getvalue()


def run_id_for(identity: dict[str, Any]) -> str:
    digest = sha256_bytes(canonical_json(identity)).removeprefix("sha256:")[:12]
    label = str(identity["representation"]).replace(":", "-")
    return f"{identity['split_id']}.{label}.{identity['role']}.{digest}"


@dataclass(frozen=True)
class EvalRun:
    run_id: str
    directory: Path
    run: dict[str, Any]
    metrics: dict[str, Any]
    outcomes: tuple[TrialOutcome, ...]


def run_evaluation(
    split_id: str,
    store: CorpusStore,
    vocabulary: Vocabulary,
    dictionary: LoadedDictionary,
    *,
    matcher: Matcher,
    cfg: ProjectConfig,
    rule: RejectionRule | None,
    out_dir: Path,
    role: Role = "test",
    representation: str = "primary:pxr",
    conditions: Sequence[Condition] = ("clean",),
    jobs: int = 1,
    env_id: str | None = None,
    trials: Sequence[Trial] | None = None,
) -> EvalRun:
    """Score every trial of ``role`` and write the EvalRun files (see module docstring)."""
    representation = check_representation(representation)
    for cond in conditions:
        if cond not in CONDITIONS:
            from pare.errors import ConfigError

            raise ConfigError(
                "E-CONFIG-INVALID",
                "unknown condition",
                field="conditions",
                found=cond,
                required=list(CONDITIONS),
            )
    if rule is not None:
        rule.check(
            matcher_id=matcher.matcher_id,
            dictionary_sha256=dictionary.header.content_sha256,
            frontend_id=DEFAULT_FRONTEND.frontend_id,
            representation=representation,
        )
    if "bg10db" in conditions and not any(
        s.accepted and s.synthesis_settings.get("trial_source") == "real_noise"
        for s in store.samples()
    ):
        from pare.errors import CorpusRefused

        raise CorpusRefused(
            "E-CORPUS-STATE",
            "the bg10db condition needs real background-noise samples in the corpus",
            field="conditions",
            found="bg10db",
            required="samples with trial_source real_noise (pare corpus segment-noise)",
        )
    frozen = frozen_split(split_id, store)
    trial_list = (
        list(trials) if trials is not None else build_trials(frozen, role, store, vocabulary)
    )
    if env_id is None:
        from pare.provenance.env import environment_fingerprint

        env_id = environment_fingerprint().env_id
    identity = {
        "split_id": split_id,
        "split_frozen_sha256": frozen.frozen_sha256,
        "role": role,
        "trial_set_sha256": trials_sha256(trial_list),
        "representation": representation,
        "conditions": list(conditions),
        "dictionary_id": dictionary.header.dictionary_id,
        "dictionary_sha256": dictionary.header.content_sha256,
        "matcher_id": matcher.matcher_id,
        "matcher_params": dict(matcher.params),
        "frontend_id": DEFAULT_FRONTEND.frontend_id,
        "rule_sha256": rule.content_sha256 if rule is not None else None,
        "rule_state": rule.state if rule is not None else None,
    }
    run_id = run_id_for(identity)
    items = [(t, c) for c in conditions for t in trial_list]
    outcomes = tuple(
        score_many(
            items,
            representation=representation,
            store=store,
            dictionary=dictionary,
            matcher=matcher,
            cfg=cfg,
            rule=rule,
            jobs=jobs,
        )
    )
    metrics = compute_metrics(outcomes, rule)
    run = {
        "schema": SCHEMA,
        "run_id": run_id,
        **identity,
        "env_id": env_id,
        "n_trials": len(trial_list),
    }
    target = Path(out_dir) / run_id
    target.mkdir(parents=True, exist_ok=True)
    (target / "run.json").write_text(
        json.dumps(run, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    (target / "metrics.json").write_text(
        json.dumps({"run_id": run_id, **metrics}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (target / "trials.jsonl").write_text(
        "".join(json.dumps(o.to_dict(), sort_keys=True) + "\n" for o in outcomes),
        encoding="utf-8",
        newline="\n",
    )
    (target / "confusion.csv").write_text(
        _csv(confusion_rows(outcomes)), encoding="utf-8", newline="\n"
    )
    (target / "per_speaker.csv").write_text(
        _csv(per_speaker_rows(outcomes)), encoding="utf-8", newline="\n"
    )
    clean = [o for o in outcomes if o.condition == "clean" and o.trial.source != "synthetic_unseen"]
    curve = tradeoff(as_scores(clean), tau_margin=rule.tau_margin if rule else 0.0)
    rows = [["threshold", "unknown_rejection", "invocab_false_rejection"]]
    rows += [
        [
            f"{r['threshold']:.6f}",
            f"{r['unknown_rejection']:.6f}",
            f"{r['invocab_false_rejection']:.6f}",
        ]
        for r in curve
    ]
    (target / "tradeoff.csv").write_text(_csv(rows), encoding="utf-8", newline="\n")
    return EvalRun(run_id, target, run, metrics, outcomes)


COMPARE_KEYS = ("split_frozen_sha256", "role", "trial_set_sha256", "conditions")
COMPARE_METRICS = (
    "top1",
    "top3",
    "invocab_false_rejection",
    "recognised_and_correct",
    "unknown_rejection",
)


def load_run(directory: Path | str) -> tuple[dict[str, Any], dict[str, Any]]:
    root = Path(directory)
    run = json.loads((root / "run.json").read_text(encoding="utf-8"))
    metrics = json.loads((root / "metrics.json").read_text(encoding="utf-8"))
    return run, metrics


def compare_runs(
    directories: Sequence[Path | str], *, conditions_must_match: bool = True
) -> dict[str, Any]:
    """Side-by-side metrics of runs over the identical trial set (else ``E-EVAL-INCOMPARABLE``).

    Rows are ``(condition, source, metric)``; each run contributes its value and Wilson interval,
    and every run after the first its difference from the first run. With
    ``conditions_must_match=False`` runs may cover different condition lists; rows then cover
    only the conditions every run evaluated.
    """
    from pare.errors import RecognitionRefused

    loaded = [load_run(d) for d in directories]
    if len(loaded) < 2:
        raise RecognitionRefused(
            "E-EVAL-INCOMPARABLE",
            "comparison needs at least two runs",
            field="runs",
            found=len(loaded),
            required=">= 2",
        )
    base = loaded[0][0]
    keys_checked = [k for k in COMPARE_KEYS if conditions_must_match or k != "conditions"]
    for run, _ in loaded[1:]:
        for key in keys_checked:
            if run.get(key) != base.get(key):
                raise RecognitionRefused(
                    "E-EVAL-INCOMPARABLE",
                    "evaluation runs differ in split hash or trial set",
                    field=key,
                    found=f"{run['run_id']}: {run.get(key)}",
                    required=f"{base['run_id']}: {base.get(key)}",
                )
    columns = [r["representation"] for r, _ in loaded]
    rows: list[dict[str, Any]] = []
    keys: set[tuple[str, str]] = set()
    shared = set.intersection(*(set(r["conditions"]) for r, _ in loaded))
    for _, metrics in loaded:
        for cond, sources in metrics["by_condition"].items():
            if cond in shared:
                keys.update((cond, src) for src in sources)
    for cond, src in sorted(keys):
        for name in COMPARE_METRICS:
            cells = []
            for _, metrics in loaded:
                group = metrics["by_condition"].get(cond, {}).get(src)
                cells.append(group["metrics"][name] if group else None)
            first = cells[0]["value"] if cells[0] else None
            rows.append(
                {
                    "condition": cond,
                    "source": src,
                    "metric": name,
                    "denominator": cells[0]["denominator"] if cells[0] else None,
                    "values": [c["value"] if c else None for c in cells],
                    "ci95_wilson": [c["ci95_wilson"] if c else None for c in cells],
                    "ci95": [c["ci95"] if c else None for c in cells],
                    "difference_from_first": [
                        None
                        if (c is None or c["value"] is None or first is None)
                        else round(c["value"] - first, 6)
                        for c in cells
                    ],
                }
            )
    return {
        "runs": [r["run_id"] for r, _ in loaded],
        "representations": columns,
        **{k: base.get(k) for k in COMPARE_KEYS},
        "shared_conditions": sorted(shared),
        "rows": rows,
    }
