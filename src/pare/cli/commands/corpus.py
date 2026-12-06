"""``pare corpus ...`` - plan, generate, import, export, dedupe, validate, coverage, split, freeze,
audit, segment-noise, record-script and the network-gated Speech Commands fetch (cli.md)."""

from __future__ import annotations

import argparse
import signal
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pare.cli.output import Result
from pare.corpus import (
    CorpusStore,
    assign_splits,
    export_bundle,
    find_duplicates,
    freeze,
    generate,
    import_bundle,
    import_samples,
    leakage_audit,
    load_frozen,
    load_inventory,
    load_manifest,
    load_rights,
    load_split_policy,
    mark_compromised,
    phonetic_coverage,
    plan,
    store_frozen,
)
from pare.corpus.coverage import vocabulary_coverage
from pare.corpus.importer import evidence_eligible
from pare.corpus.providers import PROVIDERS, CachedProvider, SynthesisProvider, get_provider
from pare.corpus.runner import Budget
from pare.errors import ConfigError
from pare.guards.network import require_network
from pare.pipeline import CancelToken
from pare.provenance.canonical_json import canonical_json
from pare.provenance.store import write_bytes_atomic

if TYPE_CHECKING:
    from pare.cli.main import Context


def _json_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true", default=argparse.SUPPRESS)


def register(sub: Any, name: str, help_text: str) -> None:
    corpus = sub.add_parser(name, help=help_text)
    actions = corpus.add_subparsers(dest="corpus_action", metavar="<action>", required=True)

    p = actions.add_parser("plan", help="expand a manifest into planned items (no synthesis)")
    p.add_argument("manifest", type=Path)
    p.add_argument("--out", type=Path, default=None)
    p.set_defaults(handler=run_plan)

    g = actions.add_parser("generate", help="run or resume generation with budget and retries")
    g.add_argument("manifest", type=Path)
    g.add_argument("--provider", default=None, help=f"one of {', '.join(PROVIDERS)}")
    g.add_argument("--resume", default=None, metavar="RUN_ID")
    g.add_argument("--cache-only", action="store_true", help="replay cached assets only")
    g.add_argument("--max-requests", type=int, default=None)
    g.set_defaults(handler=run_generate)

    i = actions.add_parser("import", help="import audio with a rights record, or a bundle")
    i.add_argument("source", type=Path, nargs="?")
    i.add_argument("--rights", type=Path, default=None)
    i.add_argument("--kind", choices=["human", "synthetic"], default="human")
    i.add_argument("--language", default="en-US")
    i.add_argument("--bundle", type=Path, default=None)
    i.add_argument("--roles", type=Path, default=None, help="JSON {relative path: role}")
    i.set_defaults(handler=run_import)

    e = actions.add_parser("export", help="write a self-contained hash-listed bundle")
    e.add_argument("--out", type=Path, required=True)
    e.add_argument("--split", default=None)
    e.set_defaults(handler=run_export)

    d = actions.add_parser("dedupe", help="build exact and near-duplicate families")
    d.add_argument("--threshold-db", type=float, default=1.0)
    d.set_defaults(handler=run_dedupe)

    v = actions.add_parser("validate", help="metadata completeness, rights and audio checks")
    v.set_defaults(handler=run_validate)

    c = actions.add_parser("coverage", help="phone x context x source and vocabulary coverage")
    c.add_argument("--manifest", type=Path, default=None)
    c.add_argument("--source", choices=["synthetic", "human", "augmented", "all"], default="all")
    c.set_defaults(handler=run_coverage)

    s = actions.add_parser("split", help="assign roles by group hash (draft split)")
    s.add_argument("--policy", type=Path, required=True)
    s.add_argument("--id", default=None)
    s.set_defaults(handler=run_split)

    f = actions.add_parser("freeze", help="write the immutable hashed frozen manifest")
    f.add_argument("--split", required=True)
    f.set_defaults(handler=run_freeze)

    a = actions.add_parser("audit", help="leakage audit of a frozen split")
    a.add_argument("--frozen", required=True)
    a.add_argument("--mark-compromised", action="store_true")
    a.add_argument("--reason", default=None)
    a.set_defaults(handler=run_audit)

    n = actions.add_parser(
        "fetch-speech-commands", help="network: fetch a small attributed Speech Commands subset"
    )
    n.add_argument("--out", type=Path, required=True)
    n.add_argument("--words", default="yes,no,up,down,left,right,on,off,stop,go")
    n.add_argument("--max-clips", type=int, default=20)
    n.add_argument(
        "--phase2-selection",
        type=Path,
        default=None,
        metavar="FILE",
        help="Phase 2 mode (T058): the vocabulary's Speech Commands words, 3 speakers x 5 takes "
        "with declared roles, plus the background-noise files; writes the selection record here",
    )
    n.set_defaults(handler=run_fetch)

    tp = actions.add_parser("to-pxr", help="convert every sample of a frozen split to PXR")
    tp.add_argument("--split", required=True, help="frozen split id")
    tp.add_argument("--jobs", type=int, default=1, help="worker processes (default 1)")
    tp.set_defaults(handler=run_to_pxr)
    sn = actions.add_parser("segment-noise", help="cut noise files into 1 s non-speech segments")
    sn.add_argument("files", type=Path, nargs="+")
    sn.add_argument("--rights", type=Path, required=True)
    sn.add_argument("--segment-s", type=float, default=1.0)
    sn.set_defaults(handler=run_segment_noise)

    rs = actions.add_parser("record-script", help="prompt lists and folders for cohort speakers")
    rs.add_argument("--speakers", required=True, help="comma-separated pseudonymous ids")
    rs.add_argument("--vocabulary", default=None, help="vocabulary id or TOML (default: config)")
    rs.add_argument("--oov", type=int, default=10, help="number of OOV words (default 10)")
    rs.add_argument("--seed", type=int, default=0)
    rs.add_argument("--out", type=Path, required=True)
    rs.set_defaults(handler=run_record_script)

    for parser in (p, g, i, e, d, v, c, s, f, a, n, sn, rs):
        _json_flag(parser)


def _store(ctx: Context) -> CorpusStore:
    return CorpusStore(ctx.config.paths.data_root)


def run_plan(ctx: Context) -> Result:
    manifest = load_manifest(ctx.args.manifest)
    p = plan(manifest)
    if ctx.args.out is not None:
        write_bytes_atomic(ctx.args.out, canonical_json(p.to_dict()), force=True)
    payload = {
        "status": "ok",
        "manifest_id": manifest.manifest_id,
        "manifest_sha256": manifest.manifest_sha256,
        "plan_sha256": p.plan_sha256,
        "items": len(p.items),
        "skipped": len(p.skipped),
        "unsupported_contexts": p.unsupported_contexts,
        "out": str(ctx.args.out) if ctx.args.out else None,
    }
    human = [
        f"{manifest.manifest_id}: {len(p.items)} items, {len(p.skipped)} skipped "
        f"(not distinct), {len(p.unsupported_contexts)} unsupported contexts",
        f"plan {p.plan_sha256}",
    ]
    return Result(0, payload, human)


def _provider(ctx: Context) -> SynthesisProvider:
    cfg = ctx.config
    args = ctx.args
    if args.cache_only:
        return CachedProvider(cfg.paths.cache_root)
    name = args.provider or "cached"
    if name == "cached":
        return CachedProvider(cfg.paths.cache_root)
    if name not in PROVIDERS:
        raise ConfigError(
            "E-ARGS",
            "unknown provider",
            field="--provider",
            found=name,
            required=" | ".join(PROVIDERS),
        )
    pcfg = cfg.providers.get(name)
    if pcfg is not None and pcfg.network:
        require_network(cfg, allow_network=ctx.allow_network, purpose=f"provider {name}")
    options: dict[str, Any] = {}
    if pcfg is not None and name in ("piper", "espeak-ng") and pcfg.executable:
        options["executable"] = pcfg.executable
    if pcfg is not None and name == "piper" and pcfg.model_dir is not None:
        options["model_dir"] = pcfg.model_dir
    return get_provider(name, **options)


def run_generate(ctx: Context) -> Result:
    args = ctx.args
    manifest = load_manifest(args.manifest)
    provider = _provider(ctx)
    p = plan(manifest)
    if provider.provider_id != "cached":
        p = p.for_provider(provider.provider_id)
    budget = Budget.from_spec(manifest.budget)
    if args.max_requests is not None:
        budget = Budget(args.max_requests, budget.max_cost_units, budget.max_wall_s)
    token = CancelToken()
    previous = signal.signal(signal.SIGINT, lambda *_: token.cancel())
    try:
        run = generate(
            p,
            provider,
            _store(ctx),
            budget=budget,
            cancel=token,
            resume_run_id=args.resume,
            cache_root=ctx.config.paths.cache_root,
            limits=ctx.config.limits,
        )
    finally:
        signal.signal(signal.SIGINT, previous)
    summary = {
        "run_id": run.run_id,
        "status": run.status,
        "provider": run.provider,
        "budget_used": run.budget_used,
        "counts": run.counts,
        "exit_code": run.exit_code,
    }
    human = [
        f"run {run.run_id}: {run.status} ({run.provider}), {run.budget_used} requests",
        ", ".join(f"{k}={v}" for k, v in sorted(run.counts.items())),
    ]
    if run.exit_code == 6:
        human.append(f"resume with: pare corpus generate {args.manifest} --resume {run.run_id}")
    status = "ok" if run.exit_code == 0 else run.status
    return Result(run.exit_code, {"status": status, "run": summary}, human)


def run_import(ctx: Context) -> Result:
    args = ctx.args
    store = _store(ctx)
    if args.bundle is not None:
        report = import_bundle(args.bundle, store)
    else:
        if args.source is None:
            raise ConfigError(
                "E-ARGS",
                "import needs a source directory or --bundle",
                field="source",
                found=None,
                required="<source> | --bundle DIR",
            )
        rights = load_rights(args.rights) if args.rights is not None else None
        roles = None
        if args.roles is not None:
            import json

            roles = json.loads(args.roles.read_text(encoding="utf-8"))
        report = import_samples(
            args.source,
            rights,
            store,
            kind=args.kind,
            language=args.language,
            limits=ctx.config.limits,
            roles=roles,
        )
    code = 2 if report.refused else 0
    payload = {"status": "ok" if code == 0 else "partial", **report.to_dict()}
    human = [
        f"imported {report.imported}, unchanged {report.unchanged}, refused {len(report.refused)}"
    ]
    if args.bundle is None and args.rights is None:
        human.append("no rights record: samples are registered as invalid (never evidence)")
    return Result(code, payload, human)


def run_export(ctx: Context) -> Result:
    bundle = export_bundle(_store(ctx), ctx.args.out, split_id=ctx.args.split)
    payload = {
        "status": "ok",
        "bundle": str(ctx.args.out),
        "files": len(bundle.files),
        "excluded": bundle.excluded,
    }
    return Result(
        0,
        payload,
        [f"bundle {ctx.args.out}: {len(bundle.files)} files, {len(bundle.excluded)} excluded"],
    )


def run_dedupe(ctx: Context) -> Result:
    from pare.corpus.dedupe import select_cells

    store = _store(ctx)
    families = find_duplicates(store, threshold_db=ctx.args.threshold_db)
    selection = select_cells(store)
    members = sum(len(f.members) for f in families)
    payload = {
        "status": "ok",
        "families": len(families),
        "members": members,
        "threshold_db": ctx.args.threshold_db,
        "tiers": dict(Counter(t for f in families for t in f.tiers)),
        "selection": selection.to_dict(),
    }
    human = [
        f"{len(families)} duplicate families ({members} samples), "
        f"threshold {ctx.args.threshold_db} dB"
    ]
    if any(selection.counts.values()):
        human.append(
            "grid selection: "
            + ", ".join(f"{k}={v}" for k, v in selection.counts.items())
            + f"; {len(selection.deficiencies)} deficient cells"
        )
    return Result(0, payload, human)


def run_segment_noise(ctx: Context) -> Result:
    from pare.corpus.noise_segments import segment_file

    store = _store(ctx)
    rights = load_rights(ctx.args.rights)
    per_file: dict[str, dict[str, int]] = {}
    for path in ctx.args.files:
        samples = segment_file(path, store, rights, segment_s=ctx.args.segment_s)
        per_file[path.name] = dict(Counter(str(s.synthesis_settings["grid_role"]) for s in samples))
    total = Counter[str]()
    for counts in per_file.values():
        total.update(counts)
    human = [f"{name}: {counts}" for name, counts in per_file.items()]
    human.append(f"total: {dict(total)}")
    return Result(0, {"status": "ok", "files": per_file, "total": dict(total)}, human)


def run_record_script(ctx: Context) -> Result:
    from pare.corpus.record_script import make_plan, write_skeleton
    from pare.vocabulary import load_vocabulary

    args = ctx.args
    vocabulary = load_vocabulary(args.vocabulary or ctx.config.recognition.vocabulary)
    speakers = [x.strip() for x in args.speakers.split(",") if x.strip()]
    oov = list(vocabulary.oov_words)[: args.oov]
    plan = make_plan(speakers, vocabulary.word_ids, oov, seed=args.seed)
    path = write_skeleton(plan, args.out)
    n = len(plan.prompts[speakers[0]]) if speakers else 0
    human = [
        f"record plan for {len(speakers)} speakers, {n} prompts each: {path}",
        *(f"  prompts: {args.out / s / 'prompts.txt'}" for s in speakers),
        f"then: pare corpus import {args.out} --kind human --rights <consent.toml>",
    ]
    payload = {"status": "ok", "plan": path.as_posix(), "speakers": speakers, "prompts_each": n}
    return Result(0, payload, human)


def run_validate(ctx: Context) -> Result:
    store = _store(ctx)
    quarantined: Counter[str] = Counter()
    problems: list[dict[str, str]] = []
    accepted = invalid = not_eligible = total = 0
    for sample in store.samples():
        total += 1
        if sample.accepted:
            accepted += 1
            if not store.audio_verifies(sample.checksums["wav"]):
                problems.append({"sample_id": sample.sample_id, "problem": "audio_missing"})
            if not evidence_eligible(sample, store):
                not_eligible += 1
        elif sample.quality_disposition == "invalid":
            invalid += 1
        else:
            quarantined[sample.quality_disposition.split(":", 1)[1]] += 1
    code = 2 if problems else 0
    payload = {
        "status": "ok" if code == 0 else "failed",
        "samples": total,
        "accepted": accepted,
        "quarantined": dict(sorted(quarantined.items())),
        "invalid": invalid,
        "not_evidence_eligible": not_eligible,
        "problems": problems,
    }
    human = [
        f"{total} samples: {accepted} accepted, {sum(quarantined.values())} quarantined, "
        f"{invalid} invalid, {not_eligible} accepted but not evidence-eligible",
        *(f"quarantined:{k} = {v}" for k, v in sorted(quarantined.items())),
        *(f"PROBLEM {p['sample_id']}: {p['problem']}" for p in problems),
    ]
    return Result(code, payload, human)


def run_coverage(ctx: Context) -> Result:
    args = ctx.args
    store = _store(ctx)
    manifest = (
        load_manifest(args.manifest, require_approved=False) if args.manifest is not None else None
    )
    inventory = load_inventory(manifest.phone_inventory if manifest else "en-US-arpabet39-v1")
    report = phonetic_coverage(store, inventory, manifest, source_type=args.source)
    data = report.to_dict()
    if manifest is not None and args.source not in ("human", "all"):
        data["vocabulary"] = [
            v.to_dict() for v in vocabulary_coverage(store, manifest, args.source)
        ]
    human = [
        f"phones covered: {len(report.matrix)}/{len(inventory.phones)}",
        f"gaps (phone classes): {', '.join(report.gaps) or 'none'}",
        *(f"unsupported: {u['target_id']} ({u['reason']})" for u in report.unsupported_contexts),
        *(
            f"human vocabulary {v.item}: {v.clips} clips, {v.speakers} speakers"
            for v in report.human_vocabulary
        ),
    ]
    return Result(0, {"status": "ok", **data}, human)


def run_split(ctx: Context) -> Result:
    policy = load_split_policy(ctx.args.policy)
    split = assign_splits(_store(ctx), policy, ctx.args.id)
    counts = {role: len(entries) for role, entries in split.roles.items()}
    payload = {
        "status": "ok",
        "split_id": split.split_id,
        "counts": counts,
        "excluded": len(split.excluded),
        "split_status": split.status,
    }
    return Result(
        0,
        payload,
        [
            f"split {split.split_id} (draft): "
            + ", ".join(f"{k}={v}" for k, v in counts.items())
            + f", excluded={len(split.excluded)}"
        ],
    )


def run_freeze(ctx: Context) -> Result:
    store = _store(ctx)
    frozen = freeze(store.get_split(ctx.args.split))
    store_frozen(frozen, store)
    return Result(
        0,
        {"status": "ok", "split_id": frozen.split_id, "frozen_sha256": frozen.frozen_sha256},
        [f"frozen {frozen.split_id}: {frozen.frozen_sha256}"],
    )


def run_audit(ctx: Context) -> Result:
    args = ctx.args
    store = _store(ctx)
    audit = leakage_audit(load_frozen(args.frozen, store), store)
    payload: dict[str, Any] = {"status": "ok" if audit.passed else "failed", **audit.to_dict()}
    human = [
        f"leakage audit {args.frozen}: {'PASS' if audit.passed else 'FAIL'}",
        *(f"  {k}: {v['status']} ({v['count']})" for k, v in audit.checks.items()),
    ]
    if args.mark_compromised:
        if not args.reason:
            raise ConfigError(
                "E-ARGS",
                "--mark-compromised needs --reason",
                field="--reason",
                found=None,
                required="a reason",
            )
        split = mark_compromised(args.frozen, store, args.reason)
        payload["split_status"] = split.status
        human.append(f"split {args.frozen} marked compromised (terminal); results retained")
    return Result(0 if audit.passed else 2, payload, human)


def run_fetch(ctx: Context) -> Result:
    require_network(
        ctx.config, allow_network=ctx.allow_network, purpose="fetching the Speech Commands subset"
    )
    from pare.corpus.fetch import fetch_speech_commands

    if ctx.args.phase2_selection is not None:
        return _fetch_phase2(ctx)
    words = [w.strip() for w in ctx.args.words.split(",") if w.strip()]
    written = fetch_speech_commands(ctx.args.out, words, ctx.args.max_clips)
    return Result(
        0,
        {"status": "ok", "out": str(ctx.args.out), "clips": len(written)},
        [f"wrote {len(written)} clips and ATTRIBUTION.md to {ctx.args.out}"],
    )


def _fetch_phase2(ctx: Context) -> Result:
    import json

    from pare.corpus.fetch import fetch_speech_commands_selection
    from pare.vocabulary import load_vocabulary

    vocabulary = load_vocabulary(ctx.config.recognition.vocabulary)
    words = [w.word_id for w in vocabulary.words if w.human_sources]
    record = fetch_speech_commands_selection(ctx.args.out, words)
    record = {"vocabulary": vocabulary.vocabulary_id, "words": words, **record}
    target: Path = ctx.args.phase2_selection
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(record, indent=2, sort_keys=True) + chr(10), encoding="utf-8", newline="\n"
    )
    roles = record["roles"]
    if not isinstance(roles, dict):
        raise RuntimeError("selection record without a roles mapping")
    roles_path = target.with_suffix(".roles.json")
    roles_path.write_text(
        json.dumps(roles, indent=2, sort_keys=True) + chr(10), encoding="utf-8", newline="\n"
    )
    short = record["words_without_enough_speakers"]
    human = [
        f"selected {len(roles)} clips for {len(words)} words; background noise: "
        f"{len(record['background_noise'])} files",  # type: ignore[arg-type]
        f"words without 3 qualifying speakers: {short or 'none'}",
        f"selection: {target}; roles for import: {roles_path}",
    ]
    return Result(0, {"status": "ok", "selection": target.as_posix(), "clips": len(roles)}, human)


def run_to_pxr(ctx: Context) -> Result:
    from pare.corpus.pxr_store import convert_split

    counts = convert_split(_store(ctx), ctx.config, ctx.args.split, jobs=ctx.args.jobs)
    return Result(
        0,
        {"status": "ok", "split_id": ctx.args.split, **counts},
        [f"{ctx.args.split}: converted {counts['converted']}, already present {counts['present']}"],
    )
