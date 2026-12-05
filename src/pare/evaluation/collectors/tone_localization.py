"""SC-103: tone peaks land in the analytically expected STFT bin (+/-1) and, where unambiguous,
the expected Mel band; two-tone fixtures must show both peaks."""

from __future__ import annotations

import numpy as np

from pare.audio import load_wav, normalize
from pare.evaluation.collectors.base import CollectContext, Evidence, rate
from pare.features import REFERENCE_CONFIG, log_mel_db, stft_power

NAME = "tone_localization"


def collect(ctx: CollectContext) -> Evidence:
    checks = []
    for name, spec in sorted(ctx.signal_expectations().items()):
        kind = spec.get("kind")
        if kind not in ("tone", "two_tone"):
            continue
        pcm = normalize(load_wav(ctx.fixtures / "signals" / name, ctx.cfg.limits)).samples
        power = stft_power(pcm, REFERENCE_CONFIG)
        middle = power.shape[0] // 2
        spectrum = power[middle]
        if kind == "tone":
            peak = int(spectrum.argmax())
            ok = abs(peak - spec["expected_fft_bin"]) <= 1
            if ok and spec.get("mel_band_unambiguous"):
                band = int(log_mel_db(pcm, REFERENCE_CONFIG).db[:, middle].argmax())
                ok = band == spec["expected_mel_band"]
            checks.append(
                {"file": name, "peak_bin": peak, "expected": spec["expected_fft_bin"], "ok": ok}
            )
        else:
            top = sorted(int(i) for i in np.argsort(spectrum)[-6:])
            ok = all(any(abs(t - b) <= 1 for t in top) for b in spec["expected_fft_bins"])
            checks.append(
                {"file": name, "peak_bins": top, "expected": spec["expected_fft_bins"], "ok": ok}
            )
    good = sum(c["ok"] for c in checks)
    return Evidence(
        collector=NAME,
        status="ok",
        metrics={"tone_localized_rate": rate(good, len(checks))},
        evidence=["fixtures/signals/expected.json"],
        details={"checks": checks, "tolerance_bins": 1},
    )
