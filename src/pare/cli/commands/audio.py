"""``pare audio validate <wav>...``."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pare.audio import load_wav, quality_flags
from pare.cli.output import Result
from pare.errors import PareError

if TYPE_CHECKING:
    from pare.cli.main import Context


def register(sub: Any, name: str, help_text: str) -> None:
    audio = sub.add_parser(name, help=help_text)
    actions = audio.add_subparsers(dest="audio_action", metavar="<action>", required=True)
    validate = actions.add_parser("validate", help="validate WAV headers, limits and samples")
    validate.add_argument("wavs", nargs="+", type=Path, metavar="wav")
    validate.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    validate.set_defaults(handler=run_validate)


def run_validate(ctx: Context) -> Result:
    results: list[dict[str, Any]] = []
    human: list[str] = []
    limits = ctx.config.limits
    for path in ctx.args.wavs:
        try:
            raw = load_wav(path, limits)
        except PareError as exc:
            results.append({"path": str(path), "status": "refused", "refusal": exc.to_dict()})
            human.append(f"REFUSED {path.name}: {exc.code} {exc.message}")
            continue
        info = raw.info
        mono = raw.samples.mean(axis=1)
        flags = sorted(quality_flags(mono))
        results.append(
            {
                "path": str(path),
                "status": "ok",
                "format_tag": info.format_tag,
                "bits_per_sample": info.bits_per_sample,
                "sample_rate_hz": info.sample_rate_hz,
                "channels": info.channels,
                "frame_count": info.frame_count,
                "duration_s": f"{info.duration:.6f}",
                "byte_length": info.byte_length,
                "wav_sha256": raw.wav_sha256,
                "quality_flags": flags,
            }
        )
        human.append(
            f"ok      {path.name}: {info.format_tag} {info.bits_per_sample}-bit "
            f"{info.sample_rate_hz} Hz x{info.channels}, {info.duration:.3f} s"
            + (f" flags={','.join(flags)}" if flags else "")
        )
    refused = any(r["status"] == "refused" for r in results)
    payload = {"status": "refused" if refused else "ok", "results": results}
    return Result(2 if refused else 0, payload, human)
