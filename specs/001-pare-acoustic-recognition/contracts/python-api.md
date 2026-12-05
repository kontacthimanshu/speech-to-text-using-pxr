# Contract: `pare` Python Library Public API (increment 001)

**Feature**: `001-pare-acoustic-recognition` | **Status**: Normative for increment 001

Public names are exported from the listed modules and covered by contract tests
(`tests/contract/`). Anything not listed is private (`_`-prefixed modules). Signatures are typed;
`mypy --strict` clean. All failures raise subclasses of `pare.errors.PareError`, which carry the
structured refusal `{code, message, field, found, required}`.

## `pare.audio`

```python
# Header-only validation; raises AudioRefused before reading sample data.
def inspect_wav(path: PathLike, limits: Limits) -> WavInfo: ...
def load_wav(path: PathLike, limits: Limits) -> RawAudio: ...
def normalize(audio: RawAudio, rules: NormalizationRules = REFERENCE_RULES) -> NormalizedAudio: ...
```

## `pare.features`

```python
REFERENCE_CONFIG: AcousticFeatureConfig  # "pare-logmel-ref-v1"


def load_feature_config(config_id_or_path: str) -> AcousticFeatureConfig: ...
def stft_power(pcm: NDArray[np.float64], cfg: AcousticFeatureConfig) -> NDArray[np.float64]: ...
def mel_filterbank(cfg: AcousticFeatureConfig) -> NDArray[np.float64]: ...  # (n_mels, n_fft//2+1)
def log_mel_db(pcm: NDArray[np.float64], cfg: AcousticFeatureConfig) -> FloatLogMel: ...
```

## `pare.quantize`

```python
def to_gray(
    m: FloatLogMel, mapping: GrayscaleMapping
) -> tuple[NDArray[np.uint8], QuantizationStats]: ...
def from_gray(v: NDArray[np.uint8], mapping: GrayscaleMapping) -> NDArray[np.float32]: ...
```

## `pare.pxr`

```python
class PxrCodec(Protocol):
    name: str
    version: str

    def encode(
        self, rgb: NDArray[np.uint8], *, profile: Literal["readable", "compact"] = "readable"
    ) -> bytes: ...
    def decode(self, data: bytes, *, limits: PxrLimits) -> NDArray[np.uint8]: ...  # (H, W, 3)


def get_codec(backend: Literal["native", "reference"], **opts: Any) -> PxrCodec: ...
def write_acoustic_pxr(
    gray: NDArray[np.uint8], meta: SidecarInput, out: PathLike, codec: PxrCodec
) -> PXRArtifact: ...
def read_acoustic_pxr(
    pxr: PathLike, sidecar: PathLike | None, limits: PxrLimits
) -> DecodedPxrMatrix: ...
```

`DecodedPxrMatrix` (frozen dataclass: `gray: uint8[n_mels, n_frames]`, `timing: TimingMap`,
`sidecar: Sidecar`, `pxr_sha256: str`) has a private constructor token; only `read_acoustic_pxr`
creates it. Later-phase recognizers accept only this type.

`pare.pxr.png` (internal to the reference backend, contract-tested): `write_png_rgb8(rgb) -> bytes`,
`read_png(data, limits) -> NDArray[np.uint8]` (8-bit RGB/RGBA, non-interlaced, all filters; others
refused with `E-PNG-UNSUPPORTED`).

## `pare.provenance.retention`

```python
class RetentionPolicy(StrEnum):
    RETAIN = "retain"
    DELETE_AFTER_FEATURES = "delete_after_features"


def store_originals(
    recording: RawAudio, normalized: NormalizedAudio, store: ContentStore
) -> StoredOriginals: ...
def apply_retention(record: ConversionRecord, store: ContentStore) -> list[RetentionEvent]: ...
def is_deleted(sha256: str, store: ContentStore) -> bool: ...
```

## `pare.pipeline`

```python
def convert(wav: PathLike, out_dir: PathLike, cfg: ProjectConfig) -> ConversionRecord: ...
def convert_batch(
    items: Iterable[PathLike],
    out_dir: PathLike,
    cfg: ProjectConfig,
    *,
    jobs: int = 1,
    cancel: CancelToken | None = None,
) -> BatchReport: ...
def reconstruct(pxr: PathLike, sidecar: PathLike) -> Reconstruction: ...  # no audio access
```

## `pare.corpus`

```python
class SynthesisProvider(Protocol):
    provider_id: str

    def capabilities(self) -> ProviderCapabilities: ...
    def list_voices(self) -> list[VoiceProfile]: ...
    def synthesize(self, req: SynthesisRequest, *, timeout_s: float) -> SynthesisResult:
        ...
        # raises TransientProviderError | PermanentProviderError | QuotaExceeded


def load_manifest(path: PathLike) -> GenerationManifest: ...
def plan(manifest: GenerationManifest) -> GenerationPlan: ...  # deterministic
def generate(
    plan: GenerationPlan,
    provider: SynthesisProvider,
    store: CorpusStore,
    *,
    budget: Budget,
    concurrency: int = 1,
    cancel: CancelToken | None = None,
    resume_run_id: str | None = None,
) -> GenerationRun: ...
def import_samples(source: PathLike, rights: RightsRecord, store: CorpusStore) -> ImportReport: ...
def find_duplicates(store: CorpusStore, threshold_db: float) -> list[DuplicateFamily]: ...
def assign_splits(store: CorpusStore, policy: SplitPolicy) -> CorpusSplit: ...
def freeze(split: CorpusSplit) -> FrozenManifest: ...
def leakage_audit(frozen: FrozenManifest, store: CorpusStore) -> LeakageAudit: ...
def phonetic_coverage(
    store: CorpusStore, inventory: PhonemeInventory, manifest: GenerationManifest | None = None
) -> CoverageReport: ...
def vocabulary_coverage(
    store: CorpusStore, manifest: GenerationManifest, source_type: str = "human"
) -> list[VocabularyCoverage]: ...
def export_bundle(
    store: CorpusStore, out: PathLike, *, split_id: str | None = None
) -> ExportBundle: ...
def import_bundle(bundle: PathLike, store: CorpusStore) -> ImportReport: ...
```

`generate` enforces `budget`, `concurrency` and the manifest's `max_requests_per_s` token bucket;
its clock is injectable for tests.

Providers shipped: `PiperProvider`, `EspeakNgProvider`, `CachedProvider`, `FakeProvider`
(test double; samples it produces carry `source_type="synthetic"`, `provider="fake"` and are rejected
by gate evidence collectors).

## `pare.evaluation`

```python
def run_gate(phase: int, gate_config: PathLike, ctx: GateContext) -> EvidenceReport: ...
def write_reports(report: EvidenceReport, out_dir: PathLike) -> tuple[Path, Path]: ...  # json, md
def environment_fingerprint() -> EnvironmentFingerprint: ...
```

## Stability

Pre-1.0 (`0.x`): breaking changes allowed between increments but MUST be listed in `CHANGELOG.md`
and covered by updated contract tests. Persisted schemas (sidecar, manifests, gate report) are
versioned independently and never silently reinterpreted.
