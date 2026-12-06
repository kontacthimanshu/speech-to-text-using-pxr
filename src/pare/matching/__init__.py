"""Transparent classical matchers over decoded PXR: frontend, DTW, segment means (R2-006)."""

from pare.matching.base import (
    AlignmentPath,
    Matcher,
    PreparedDictionary,
    TemplateScore,
    WordScore,
    aggregate_words,
    prepare_dictionary,
)
from pare.matching.dtw import dtw_align, dtw_distance
from pare.matching.frontend import (
    DEFAULT_FRONTEND,
    FeatureMatrix,
    FrontendConfig,
    PreparedUtterance,
    prepare,
)
from pare.matching.registry import get_matcher, matcher_ids

__all__ = [
    "DEFAULT_FRONTEND",
    "AlignmentPath",
    "FeatureMatrix",
    "FrontendConfig",
    "Matcher",
    "PreparedDictionary",
    "PreparedUtterance",
    "TemplateScore",
    "WordScore",
    "aggregate_words",
    "dtw_align",
    "dtw_distance",
    "get_matcher",
    "matcher_ids",
    "prepare",
    "prepare_dictionary",
]
