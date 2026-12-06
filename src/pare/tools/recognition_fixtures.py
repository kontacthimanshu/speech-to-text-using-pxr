"""Recognition fixture corpora: a transparent formant-style word synthesizer (task T018).

These are test doubles, never generated-speech evidence (provider ``fake``). Each letter of a word
becomes a short segment: vowels and sonorants are voiced harmonic spectra shaped by three formants,
fricatives are band-limited noise, stops are a closure followed by a burst. Formant tracks are
smoothed so neighbouring segments glide into each other. A *voice* fixes the pitch and a formant
scale (vocal-tract length); a *realisation* changes rate, pitch jitter, level and the noise seed.
Everything is seeded, so the same request always gives the same samples.

:func:`build_store` registers synthesised samples in a :class:`~pare.corpus.registry.CorpusStore`,
converts each one to PXR with the Phase 1 pipeline and freezes a split with explicit roles.
"""

from __future__ import annotations

import hashlib
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
from numpy.typing import NDArray

from pare.audio.encode import pcm16_wav_bytes
from pare.config.loader import config_from_dict
from pare.corpus.freeze import FrozenManifest, freeze, store_frozen
from pare.corpus.pxr_store import CorpusPxr
from pare.corpus.records import AugmentationLineage, CorpusSample
from pare.corpus.registry import CorpusStore
from pare.corpus.splits import ROLES, CorpusSplit, now_utc
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes

SR = 16000
GENERATOR = "pare-formant-fixture/1"
Role = Literal["reference", "validation", "test"]

# (kind, F1, F2, F3, amplitude) for voiced letters; noise bands (low, high, amplitude) otherwise.
_VOWELS: dict[str, tuple[float, float, float]] = {
    "a": (700, 1220, 2600),
    "e": (530, 1840, 2480),
    "i": (300, 2300, 3000),
    "o": (570, 840, 2410),
    "u": (300, 870, 2240),
    "y": (400, 2000, 2700),
}
_SONORANTS: dict[str, tuple[float, float, float, float]] = {
    "l": (360, 1300, 2700, 0.5),
    "r": (420, 1300, 1600, 0.5),
    "w": (300, 700, 2200, 0.5),
    "m": (250, 1000, 2200, 0.35),
    "n": (250, 1700, 2500, 0.35),
}
_FRICATIVES: dict[str, tuple[float, float, float, bool]] = {
    "s": (4500, 7500, 0.30, False),
    "z": (4500, 7500, 0.22, True),
    "f": (1500, 7500, 0.10, False),
    "v": (1500, 7500, 0.08, True),
    "h": (500, 3500, 0.12, False),
}
_STOPS: dict[str, tuple[float, bool]] = {
    "b": (900, True),
    "p": (900, False),
    "d": (4000, True),
    "t": (4000, False),
    "g": (2000, True),
    "k": (2000, False),
    "c": (2000, False),
    "q": (2000, False),
    "j": (3000, True),
    "x": (2000, False),
}
_DUR = {"vowel": 0.11, "sonorant": 0.07, "fricative": 0.09, "stop": 0.05}


@dataclass(frozen=True)
class FixtureVoice:
    voice_id: str
    identity_group: str
    f0: float
    formant_scale: float
    fixed_role: Literal["validation", "test"] | None = None


@dataclass(frozen=True)
class FixtureItem:
    """One sample to synthesise: a word (``kind="word"``) or a non-speech clip."""

    text: str
    voice: FixtureVoice | None
    role: Role
    rate: float = 1.0
    seed: int = 0
    kind: Literal["word", "non_speech"] = "word"

    @property
    def key(self) -> str:
        voice = self.voice.voice_id if self.voice else "none"
        return f"{self.kind}|{self.text}|{voice}|{self.role}|{self.rate:.4f}|{self.seed}"


def _segments(word: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for ch in word.lower():
        if ch in _VOWELS:
            out.append(("vowel", ch))
        elif ch in _SONORANTS:
            out.append(("sonorant", ch))
        elif ch in _FRICATIVES:
            out.append(("fricative", ch))
        elif ch in _STOPS:
            out.append(("stop", ch))
    return out


def _band_noise(n: int, low: float, high: float, rng: np.random.Generator) -> NDArray[np.float64]:
    spec = np.fft.rfft(rng.normal(size=n))
    freqs = np.fft.rfftfreq(n, 1 / SR)
    spec[(freqs < low) | (freqs > high)] = 0
    noise = np.fft.irfft(spec, n)
    peak = float(np.max(np.abs(noise))) or 1.0
    return noise / peak


def _smooth(x: NDArray[np.float64], width: int) -> NDArray[np.float64]:
    kernel = np.ones(width) / width
    padded = np.pad(x, (width // 2, width - width // 2 - 1), mode="edge")
    return np.convolve(padded, kernel, mode="valid")


def synth_word(word: str, voice: FixtureVoice, *, rate: float = 1.0, seed: int = 0) -> NDArray[Any]:
    """Synthesise ``word`` for ``voice``; float samples in [-1, 1) at 16 kHz."""
    rng = np.random.default_rng(
        int(hashlib.sha256(f"{word}|{voice.voice_id}|{seed}".encode()).hexdigest()[:8], 16)
    )
    segs = _segments(word)
    lead = int(0.12 * SR)
    lengths = [max(1, int(_DUR[kind] * SR / rate)) for kind, _ in segs]
    total = lead * 2 + sum(lengths)
    f_tracks = np.zeros((3, total))
    voiced = np.zeros(total)
    noise = np.zeros(total)
    pos = lead
    last = (500.0, 1500.0, 2500.0)
    scale = voice.formant_scale
    for (kind, ch), n in zip(segs, lengths, strict=True):
        sl = slice(pos, pos + n)
        if kind == "vowel":
            last = _VOWELS[ch]
            voiced[sl] = 1.0
        elif kind == "sonorant":
            f1, f2, f3, amp = _SONORANTS[ch]
            last = (f1, f2, f3)
            voiced[sl] = amp
        elif kind == "fricative":
            low, high, amp, is_voiced = _FRICATIVES[ch]
            noise[sl] = amp * _band_noise(n, low * scale, min(high * scale, 7900.0), rng)
            noise[sl] *= np.hanning(n)
            if is_voiced:
                voiced[sl] = 0.15
        else:
            centre, is_voiced = _STOPS[ch]
            burst = max(1, n // 3)
            start = pos + n - burst
            band = _band_noise(burst, centre * 0.7 * scale, min(centre * 1.4 * scale, 7900.0), rng)
            noise[start : pos + n] = 0.35 * band * np.hanning(burst)
            if is_voiced:
                voiced[pos:start] = 0.08
        f_tracks[:, sl] = np.array(last)[:, None] * scale
        pos += n
    for i in range(3):  # hold the edge values in the leading and trailing silence, then glide
        f_tracks[i, :lead] = f_tracks[i, lead]
        f_tracks[i, pos:] = f_tracks[i, pos - 1]
        f_tracks[i] = _smooth(f_tracks[i], int(0.03 * SR))
    voiced = _smooth(voiced, int(0.012 * SR))
    jitter = 1.0 + 0.03 * (rng.random() - 0.5)
    f0 = voice.f0 * jitter * np.linspace(1.04, 0.96, total)
    phase = 2 * np.pi * np.cumsum(f0) / SR
    out = np.zeros(total)
    bandwidths = (80.0, 100.0, 150.0)
    gains = (1.0, 0.6, 0.3)
    for k in range(1, int(7600 / voice.f0)):
        freq = k * f0
        env = sum(
            g / (1.0 + ((freq - f_tracks[i]) / bw) ** 2)
            for i, (g, bw) in enumerate(zip(gains, bandwidths, strict=True))
        )
        out += env * np.sin(k * phase) / np.sqrt(k)
    out *= voiced
    peak = float(np.max(np.abs(out))) or 1.0
    out = 0.4 * out / peak + noise * 0.4
    level = 10 ** ((rng.random() - 0.5) * 4 / 20)  # +/- 2 dB
    floor = rng.normal(scale=10 ** (-75 / 20), size=total)
    return np.clip(out * level + floor, -0.99, 0.99)


def synth_noise(kind: str, seconds: float = 1.0, *, seed: int = 0) -> NDArray[Any]:
    """Seeded non-speech clips: white, pink or brown noise, digital silence or near-silence."""
    n = int(seconds * SR)
    rng = np.random.default_rng(seed)
    if kind == "silence":
        return np.zeros(n)
    if kind == "near_silence":
        return rng.normal(scale=1e-4, size=n)
    white = rng.normal(size=n)
    if kind == "white":
        x = white
    elif kind == "pink":
        spec = np.fft.rfft(white)
        freqs = np.fft.rfftfreq(n, 1 / SR)
        spec[1:] /= np.sqrt(freqs[1:])
        x = np.fft.irfft(spec, n)
    elif kind == "brown":
        x = np.cumsum(white)
        x -= x.mean()
    else:
        raise ValueError(f"unknown noise kind {kind!r}")
    return 0.1 * x / (float(np.max(np.abs(x))) or 1.0)


def _hex(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()[:26]


def item_sample(item: FixtureItem) -> tuple[CorpusSample, bytes]:
    """The (unregistered) sample record and WAV bytes of one fixture item."""
    if item.kind == "word":
        if item.voice is None:
            raise RuntimeError(f"fixture word {item.text!r} has no voice")
        samples = synth_word(item.text, item.voice, rate=item.rate, seed=item.seed)
        voice_id, group = item.voice.voice_id, item.voice.identity_group
        fixed_role = item.voice.fixed_role
        target_id = f"w-{item.text}"
    else:
        samples = synth_noise(item.text, seed=item.seed)
        voice_id, group, fixed_role = f"noise:{item.text}", f"noise-{item.text}", None
        target_id = f"ns-{item.text}"
    hex_ = _hex(item.key)
    settings: dict[str, Any] = {
        "generator": GENERATOR,
        "rate": item.rate,
        "seed": item.seed,
        "grid_role": item.role,
    }
    if fixed_role:
        settings["fixed_role"] = fixed_role
    sample = CorpusSample.model_construct(
        schema_version=1,
        sample_id=f"smp_{hex_}",
        recording_id=None,
        intended_text=item.text,
        normalized_text=item.text if item.kind == "word" else "",
        expected_phones=None,
        pronunciation_variants=[],
        voice_id=voice_id,
        identity_group=group,
        provider="fake",
        provider_model="pare-formant-fixture",
        provider_version=GENERATOR,
        synthesis_settings=settings,
        seed=item.seed,
        source_type="synthetic",
        language="en-US",
        accent="en-US",
        augmentation_lineage=AugmentationLineage(parent_sample_id=None, family_id=f"fam_{hex_}"),
        audio_params={},
        checksums={},
        rights_ref="rights_fake_tones",
        split=item.role,
        duplicate_family_id=None,
        quality_disposition="accepted",
        timings=[],
        target_id=target_id,
        target_kind=item.kind,
        context_type="bare",
    )
    return sample, pcm16_wav_bytes(samples, SR)


def freeze_roles(
    store: CorpusStore, split_id: str, roles: dict[str, list[CorpusSample]]
) -> FrozenManifest:
    """Store and freeze a split whose roles are given explicitly (fixture policy)."""
    policy = {"policy_id": split_id, "kind": "fixture-explicit-roles"}
    split = CorpusSplit(
        split_id=split_id,
        policy=policy,
        policy_sha256=sha256_bytes(canonical_json(policy)),
        roles={
            r: sorted(
                (
                    {"sample_id": s.sample_id, "content_sha256": s.checksums["wav"]}
                    for s in roles.get(r, [])
                ),
                key=lambda e: e["sample_id"],
            )
            for r in ROLES
        },
        history=[{"status": "draft", "at_utc": now_utc(), "reason": "fixture"}],
    )
    store.put_split(split)
    frozen = freeze(split)
    store_frozen(frozen, store)
    return frozen


def build_store(
    data_root: Path, items: Sequence[FixtureItem], *, split_id: str = "fixture"
) -> tuple[CorpusStore, FrozenManifest]:
    """Register, convert to PXR and freeze ``items`` under ``data_root``."""
    store = CorpusStore(data_root)
    pxr = CorpusPxr(data_root)
    roles: dict[str, list[CorpusSample]] = {r: [] for r in ROLES}
    with tempfile.TemporaryDirectory(prefix="pare-fixture-") as scratch:
        cfg = config_from_dict({"paths": {"data_root": "data"}}, Path(scratch))
        for item in items:
            sample, wav = item_sample(item)
            final = store.register_audio(sample, wav)
            pxr.ensure(final, store, cfg)
            roles[item.role].append(final)
    return store, freeze_roles(store, split_id, roles)


# --- the committed fixture corpus ``fixtures/recognition`` (task T018) ---------------------------

FIXTURE_SPLIT = "fixture-v1"
FIXTURE_WORDS = ("bed", "bad", "house", "mouse", "yes", "no")
FIXTURE_OOV = ("table", "paper")
FIXTURE_ENROLLED = (
    FixtureVoice("fixture:low", "fx-low", 110.0, 1.0),
    FixtureVoice("fixture:mid", "fx-mid", 150.0, 1.07),
    FixtureVoice("fixture:high", "fx-high", 205.0, 1.15),
)
FIXTURE_TEST_ONLY = FixtureVoice("fixture:unseen", "fx-unseen", 175.0, 1.1, fixed_role="test")
#: Grid per (enrolled voice, word): role -> rates (3 reference, 1 validation, 2 test).
FIXTURE_GRID: dict[Role, tuple[float, ...]] = {
    "reference": (0.9, 1.0, 1.1),
    "validation": (0.95,),
    "test": (1.05, 0.92),
}
FIXTURE_NOISE: tuple[tuple[str, Role, int], ...] = (
    ("white", "validation", 11),
    ("pink", "validation", 12),
    ("brown", "validation", 13),
    ("near_silence", "validation", 14),
    ("white", "test", 21),
    ("pink", "test", 22),
    ("brown", "test", 23),
    ("silence", "test", 24),
)


def fixture_items() -> list[FixtureItem]:
    items: list[FixtureItem] = []
    for voice in FIXTURE_ENROLLED:
        for word in FIXTURE_WORDS:
            for role, rates in FIXTURE_GRID.items():
                items += [FixtureItem(word, voice, role, r, seed=i) for i, r in enumerate(rates)]
        items.append(FixtureItem(FIXTURE_OOV[0], voice, "validation", 1.0, seed=7))
        items.append(FixtureItem(FIXTURE_OOV[1], voice, "test", 1.0, seed=8))
    for word in (*FIXTURE_WORDS, *FIXTURE_OOV):
        rates = FIXTURE_GRID["test"] if word in FIXTURE_WORDS else (1.0,)
        items += [
            FixtureItem(word, FIXTURE_TEST_ONLY, "test", r, seed=i) for i, r in enumerate(rates)
        ]
    items += [
        FixtureItem(kind, None, role, seed=seed, kind="non_speech")
        for kind, role, seed in FIXTURE_NOISE
    ]
    return items


FIXTURE_VOCABULARY = """# Fixture vocabulary (task T018); never formal evidence.
vocabulary_id = "fixture-v1"
version = "1.0.0"
lexicon = "lexicon-phase2"
word_count = 6
oov_words = ["table", "paper"]

[[words]]
word_id = "bed"
confusable_with = ["bad"]

[[words]]
word_id = "bad"
confusable_with = ["bed"]

[[words]]
word_id = "house"
confusable_with = ["mouse"]

[[words]]
word_id = "mouse"
confusable_with = ["house"]

[[words]]
word_id = "yes"

[[words]]
word_id = "no"
"""
