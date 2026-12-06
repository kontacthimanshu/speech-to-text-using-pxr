"""T007 - recognition vocabularies (data-model §1, research R2-001)."""

from __future__ import annotations

from pathlib import Path

import pytest

from pare.errors import ConfigError, VocabularyRefused
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes
from pare.vocabulary import load_vocabulary, validate_vocabulary, vocabulary_lexicon

SPEECH_COMMANDS = [
    "yes",
    "no",
    "up",
    "down",
    "left",
    "right",
    "on",
    "off",
    "stop",
    "go",
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "bed",
    "bird",
    "cat",
    "dog",
    "happy",
    "house",
    "marvin",
    "sheila",
    "tree",
    "wow",
    "backward",
    "forward",
    "follow",
    "learn",
    "visual",
]
ADDITIONS = [
    "bad",
    "bet",
    "bat",
    "bit",
    "pat",
    "hat",
    "log",
    "word",
    "mouse",
    "free",
    "fine",
    "sip",
    "zip",
    "cup",
    "ten",
]
GROUPS = [
    {"bed", "bad", "bet"},
    {"bat", "bit", "bet", "pat", "hat", "cat"},
    {"dog", "log"},
    {"bird", "word"},
    {"house", "mouse"},
    {"tree", "free", "three"},
    {"five", "fine", "nine"},
    {"sip", "zip", "six"},
    {"up", "cup"},
    {"ten", "two"},
]


def test_phase2_v1_has_the_declared_50_words() -> None:
    vocab = load_vocabulary("phase2-v1")
    ids = [w.word_id for w in vocab.words]
    assert vocab.vocabulary_id == "phase2-v1"
    assert len(ids) == 50 == len(set(ids))
    assert set(ids) == set(SPEECH_COMMANDS) | set(ADDITIONS)
    assert len(vocab.oov_words) == 40
    assert not set(vocab.oov_words) & set(ids)


def test_phase2_v1_confusable_groups_and_human_sources() -> None:
    vocab = load_vocabulary("phase2-v1")
    by_id = {w.word_id: w for w in vocab.words}
    for group in GROUPS:
        for word in group:
            assert group - {word} <= set(by_id[word].confusable_with), word
    for word in SPEECH_COMMANDS:
        assert by_id[word].human_sources == ["rights_speech_commands_v002"]
    for word in ADDITIONS:
        assert by_id[word].human_sources == []


def test_every_pronunciation_uses_arpabet39_without_stress() -> None:
    vocab = load_vocabulary("phase2-v1")
    lexicon = vocabulary_lexicon(vocab)
    assert lexicon.inventory == "en-US-arpabet39-v1"
    for word in vocab.words:
        assert word.pronunciations, word.word_id
        for pron in word.pronunciations:
            assert all(p.isalpha() and p.isupper() for p in pron)


def test_content_hash_is_canonical_and_stable() -> None:
    a = load_vocabulary("phase2-v1")
    b = load_vocabulary("phase2-v1")
    body = a.model_dump(mode="json", exclude={"content_sha256"})
    assert a.content_sha256 == b.content_sha256 == sha256_bytes(canonical_json(body))


# --- refusals on small hand-written vocabularies -------------------------------------------------

LEXICON = """
lexicon_id = "lex-test"
inventory = "en-US-arpabet39-v1"
source = "test"
cmudict_revision = "n/a"
licence = "test"

[entries]
{entries}
"""


def _write(
    tmp_path: Path,
    words: dict[str, list[str]],
    entries: dict[str, str],
    oov: list[str],
) -> Path:
    lex_lines = "\n".join(f'{w} = ["{p}"]' for w, p in entries.items())
    (tmp_path / "lex-test.toml").write_text(LEXICON.format(entries=lex_lines), encoding="utf-8")
    blocks = "\n".join(
        f'[[words]]\nword_id = "{w}"\nconfusable_with = {conf!r}\nhuman_sources = []\n'.replace(
            "'", '"'
        )
        for w, conf in words.items()
    )
    oov_list = ", ".join(f'"{o}"' for o in oov)
    text = (
        f'vocabulary_id = "t"\nversion = "1.0.0"\nlexicon = "lex-test.toml"\n'
        f"word_count = {len(words)}\noov_words = [{oov_list}]\n\n{blocks}"
    )
    path = tmp_path / "t.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_small_valid_vocabulary_loads(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        {"bed": ["bad"], "bad": ["bed"]},
        {"bed": "B EH1 D", "bad": "B AE1 D", "table": "T EY1 B AH0 L"},
        ["table"],
    )
    vocab = load_vocabulary(path)
    assert [w.word_id for w in vocab.words] == ["bed", "bad"]
    assert vocab.words[0].pronunciations == [["B", "EH", "D"]]
    validate_vocabulary(vocab, vocabulary_lexicon(vocab))


def test_homophones_are_refused(tmp_path: Path) -> None:
    path = _write(tmp_path, {"two": [], "too": []}, {"two": "T UW1", "too": "T UW0"}, [])
    with pytest.raises(VocabularyRefused) as err:
        load_vocabulary(path)
    assert err.value.code == "E-VOCAB-HOMOPHONE"


def test_unresolved_confusable_is_refused(tmp_path: Path) -> None:
    path = _write(tmp_path, {"bed": ["bud"]}, {"bed": "B EH1 D"}, [])
    with pytest.raises(VocabularyRefused) as err:
        load_vocabulary(path)
    assert err.value.code == "E-VOCAB-REF"


def test_word_missing_from_lexicon_is_refused(tmp_path: Path) -> None:
    path = _write(tmp_path, {"bed": [], "bad": []}, {"bed": "B EH1 D"}, [])
    with pytest.raises(VocabularyRefused) as err:
        load_vocabulary(path)
    assert err.value.code == "E-VOCAB-REF"


def test_oov_sharing_a_vocabulary_pronunciation_is_refused(tmp_path: Path) -> None:
    path = _write(tmp_path, {"two": []}, {"two": "T UW1", "to": "T UW1"}, ["to"])
    with pytest.raises(VocabularyRefused) as err:
        load_vocabulary(path)
    assert err.value.code == "E-VOCAB-OOV"


def test_oov_that_is_a_vocabulary_word_is_refused(tmp_path: Path) -> None:
    path = _write(tmp_path, {"two": []}, {"two": "T UW1"}, ["two"])
    with pytest.raises(VocabularyRefused) as err:
        load_vocabulary(path)
    assert err.value.code == "E-VOCAB-OOV"


def test_declared_word_count_must_match(tmp_path: Path) -> None:
    path = _write(tmp_path, {"bed": []}, {"bed": "B EH1 D"}, [])
    path.write_text(path.read_text(encoding="utf-8").replace("word_count = 1", "word_count = 2"))
    with pytest.raises(ConfigError):
        load_vocabulary(path)


def test_unknown_vocabulary_id_is_a_config_error() -> None:
    with pytest.raises(ConfigError):
        load_vocabulary("no-such-vocabulary")


# --- malformed vocabularies (contracts 002 cli.md §1: exit 2 E-VOCAB-*, exit 4 config) --------


def _valid(tmp_path: Path) -> Path:
    return _write(
        tmp_path,
        {"bed": ["bad"], "bad": ["bed"]},
        {"bed": "B EH1 D", "bad": "B AE1 D", "table": "T EY1 B AH0 L"},
        ["table"],
    )


def test_a_file_that_is_not_toml_is_a_config_error(tmp_path: Path) -> None:
    path = tmp_path / "broken.toml"
    path.write_text("vocabulary_id = \n[[words", encoding="utf-8")
    with pytest.raises(ConfigError) as err:
        load_vocabulary(path)
    assert err.value.code == "E-CONFIG-INVALID"


def test_a_schema_violation_names_the_field(tmp_path: Path) -> None:
    path = _valid(tmp_path)
    path.write_text(
        path.read_text(encoding="utf-8").replace('version = "1.0.0"\n', ""), encoding="utf-8"
    )
    with pytest.raises(ConfigError) as err:
        load_vocabulary(path)
    assert err.value.code == "E-CONFIG-INVALID" and err.value.field == "version"


def test_word_ids_are_lowercase_ascii() -> None:
    from pydantic import ValidationError

    from pare.vocabulary import VocabWord

    with pytest.raises(ValidationError):
        VocabWord(word_id="Bed", spelling="Bed", pronunciations=[["B", "EH", "D"]])


def test_a_duplicate_word_id_is_refused(tmp_path: Path) -> None:
    path = _valid(tmp_path)
    text = path.read_text(encoding="utf-8").replace("word_count = 2", "word_count = 3")
    path.write_text(text + '\n[[words]]\nword_id = "bed"\n', encoding="utf-8")
    with pytest.raises(VocabularyRefused) as err:
        load_vocabulary(path)
    assert err.value.code == "E-VOCAB-REF" and "duplicate" in err.value.message


def test_an_oov_word_needs_a_lexicon_entry(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        {"bed": [], "bad": []},
        {"bed": "B EH1 D", "bad": "B AE1 D"},
        ["chair"],
    )
    with pytest.raises(VocabularyRefused) as err:
        load_vocabulary(path)
    assert err.value.code == "E-VOCAB-REF" and err.value.field == "oov_words"


def test_validation_against_a_lexicon_that_lacks_a_word(tmp_path: Path) -> None:
    from pare.corpus.phonetics import load_lexicon

    vocab = load_vocabulary(_valid(tmp_path))
    other = tmp_path / "other"
    other.mkdir()
    (other / "lex.toml").write_text(
        LEXICON.format(entries='bed = ["B EH1 D"]\ntable = ["T EY1 B AH0 L"]'), encoding="utf-8"
    )
    with pytest.raises(VocabularyRefused) as err:
        validate_vocabulary(vocab, load_lexicon(str(other / "lex.toml")))
    assert err.value.code == "E-VOCAB-REF" and err.value.found == "bad"


def test_word_lookup(tmp_path: Path) -> None:
    vocab = load_vocabulary(_valid(tmp_path))
    assert vocab.word("bad").pronunciations == [["B", "AE", "D"]]
    with pytest.raises(KeyError):
        vocab.word("chair")
