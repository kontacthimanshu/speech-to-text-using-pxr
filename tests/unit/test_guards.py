"""T013 - network guard and forbidden-import guard (research R-016, NFR-001, SC-071)."""

from __future__ import annotations

import sys
import types

import pytest

from pare.config.schemas import NetworkConfig, ProjectConfig
from pare.errors import NetworkDisabledError, exit_code_for
from pare.guards.forbidden import FORBIDDEN_MODULES, assert_no_forbidden_imports
from pare.guards.network import require_network


def _cfg(enabled: bool) -> ProjectConfig:
    return ProjectConfig(network=NetworkConfig(enabled=enabled))


@pytest.mark.parametrize(("enabled", "allow"), [(False, False), (True, False), (False, True)])
def test_network_refused_unless_both_enabled_and_allowed(enabled: bool, allow: bool) -> None:
    with pytest.raises(NetworkDisabledError) as info:
        require_network(_cfg(enabled), allow_network=allow, purpose="synthesis")
    assert exit_code_for(info.value) == 7
    assert info.value.code == "E-NETWORK-DISABLED"


def test_network_permitted_when_enabled_and_allowed() -> None:
    require_network(_cfg(True), allow_network=True, purpose="download")


def test_deny_list_contents() -> None:
    for name in (
        "whisper",
        "vosk",
        "speech_recognition",
        "transformers",
        "torchaudio",
        "deepspeech",
        "nemo",
        "openai",
    ):
        assert name in FORBIDDEN_MODULES


def test_clean_process_passes() -> None:
    import pare  # noqa: F401

    assert_no_forbidden_imports()


def test_forbidden_module_is_detected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "whisper", types.ModuleType("whisper"))
    with pytest.raises(RuntimeError, match="whisper"):
        assert_no_forbidden_imports()


def test_forbidden_submodule_is_detected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "torchaudio.pipelines", types.ModuleType("x"))
    with pytest.raises(RuntimeError, match="torchaudio"):
        assert_no_forbidden_imports()
