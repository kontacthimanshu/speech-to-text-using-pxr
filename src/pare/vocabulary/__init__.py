"""Versioned recognition vocabularies (data-model §1): words, pronunciations, OOV list."""

from pare.vocabulary.loader import (
    load_vocabulary,
    phones,
    validate_vocabulary,
    vocabulary_lexicon,
)
from pare.vocabulary.model import Vocabulary, VocabWord

__all__ = [
    "VocabWord",
    "Vocabulary",
    "load_vocabulary",
    "phones",
    "validate_vocabulary",
    "vocabulary_lexicon",
]
