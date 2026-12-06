# Contract: Library API additions (increment 002)

Public names exported from the listed modules. All raise `pare.errors.PareError` subclasses with
the refusal codes listed in [cli.md §8](./cli.md). The increment 001 API is unchanged.

```python
# pare.vocabulary
load_vocabulary(id_or_path: str | Path) -> Vocabulary
validate_vocabulary(v: Vocabulary, lexicon: Lexicon) -> None

# pare.dictionary
build_dictionary(split: FrozenManifest, vocabulary: Vocabulary, store: ArtifactStore,
                 *, dictionary_id: str, out_dir: Path, partial: bool = False) -> DictionaryHeader
load_dictionary(path: Path, *, formal: bool = False,
                expect_vocabulary: Vocabulary | None = None) -> LoadedDictionary
LoadedDictionary.header; .templates (list[TemplateEntry]); .matrix(template_id) -> DecodedPxrMatrix

# pare.matching
prepare(m: DecodedPxrMatrix | FeatureMatrix, cfg: FrontendConfig = DEFAULT) -> PreparedUtterance
get_matcher(matcher_id: str, **params) -> Matcher
class Matcher(Protocol):
    matcher_id: str; version: str; params: Mapping[str, object]
    def score(self, q: PreparedUtterance, d: PreparedDictionary) -> list[TemplateScore]: ...
    def align(self, q: PreparedUtterance, t: PreparedUtterance) -> AlignmentPath: ...
dtw_distance(a: ndarray, b: ndarray, *, band_ratio=0.25, max_length_ratio=2.0) -> tuple[float, float] | None

# pare.recognition
recognise(source: Path | DecodedPxrMatrix, dictionary: LoadedDictionary, *,
          matcher: Matcher | None = None, rule: RejectionRule | None = None,
          top: int = 3, cfg: PareConfig | None = None) -> RecognitionResult
recognise_batch(sources: Iterable[Path], ...) -> Iterator[RecognitionResult]
fit_rejection(trials: Sequence[TrialScores], *, target: FitTarget) -> RejectionRule
load_rule(path: Path) -> RejectionRule

# pare.evaluation.recognition_eval
run_evaluation(split: FrozenManifest, dictionary: LoadedDictionary, rule: RejectionRule, *,
               role: Literal["test", "validation"] = "test",
               representation: Representation = "primary:pxr",
               conditions: Sequence[str] = ("clean",), out_dir: Path) -> EvalRun
compare_runs(runs: Sequence[EvalRun]) -> Comparison
```

**Input-path rule** (Principle I, SC-208): `recognise` called with a `Path` to a `.wav` runs
`pare.pipeline.convert`, then reads only the resulting `.pxr` and sidecar through
`pare.pxr.acoustic.read`. `prepare` accepts `FeatureMatrix` only in the `pare.evaluation.representations`
baselines, never from `recognise`. This is enforced by a type check and an audit-hook test.
