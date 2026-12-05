"""AI-driven acoustic corpus factory (Principle III, FR-011..FR-024)."""

from pare.corpus.coverage import (
    CoverageReport,
    VocabularyCoverage,
    phonetic_coverage,
    vocabulary_coverage,
)
from pare.corpus.dedupe import DuplicateFamily, find_duplicates, independent_count
from pare.corpus.exporter import ExportBundle, export_bundle, import_bundle
from pare.corpus.freeze import FrozenManifest, freeze, load_frozen, mark_compromised, store_frozen
from pare.corpus.importer import ImportReport, evidence_eligible, import_samples
from pare.corpus.leakage import LeakageAudit, leakage_audit
from pare.corpus.manifest import GenerationManifest, load_manifest, manifest_from_dict
from pare.corpus.phonetics import PhonemeInventory, load_inventory, load_lexicon
from pare.corpus.planner import GenerationPlan, PlanItem, plan
from pare.corpus.providers import (
    CachedProvider,
    EspeakNgProvider,
    FakeProvider,
    PiperProvider,
    ProviderCapabilities,
    SynthesisProvider,
    SynthesisRequest,
    SynthesisResult,
)
from pare.corpus.records import CorpusSample
from pare.corpus.registry import CorpusStore
from pare.corpus.rights import RightsRecord, load_rights
from pare.corpus.runner import Budget, GenerationRun, generate
from pare.corpus.splits import CorpusSplit, SplitPolicy, assign_splits, load_split_policy
from pare.corpus.voices import VoiceProfile, load_voices

__all__ = [
    "Budget",
    "CachedProvider",
    "CorpusSample",
    "CorpusSplit",
    "CorpusStore",
    "CoverageReport",
    "DuplicateFamily",
    "EspeakNgProvider",
    "ExportBundle",
    "FakeProvider",
    "FrozenManifest",
    "GenerationManifest",
    "GenerationPlan",
    "GenerationRun",
    "ImportReport",
    "LeakageAudit",
    "PhonemeInventory",
    "PiperProvider",
    "PlanItem",
    "ProviderCapabilities",
    "RightsRecord",
    "SplitPolicy",
    "SynthesisProvider",
    "SynthesisRequest",
    "SynthesisResult",
    "VocabularyCoverage",
    "VoiceProfile",
    "assign_splits",
    "evidence_eligible",
    "export_bundle",
    "find_duplicates",
    "freeze",
    "generate",
    "import_bundle",
    "import_samples",
    "independent_count",
    "leakage_audit",
    "load_frozen",
    "load_inventory",
    "load_lexicon",
    "load_manifest",
    "load_rights",
    "load_split_policy",
    "load_voices",
    "manifest_from_dict",
    "mark_compromised",
    "phonetic_coverage",
    "plan",
    "store_frozen",
    "vocabulary_coverage",
]
