"""Проверка манифестов: корректные манифесты разбираются, некорректные понятно отклоняются."""

from __future__ import annotations

import pytest

from backend.plugins.errors import PluginManifestError
from backend.plugins.manifest import Manifest
from backend.plugins.tiers import PluginKind


def test_alias_manifest_parses() -> None:
    manifest = Manifest.from_dict(
        {
            "name": "Stats",
            "kind": "alias",
            "members": [
                {"name": "ZScore", "params": [["x", "field"], ["d", "scalar"]], "body": "x / d"}
            ],
        }
    )
    assert manifest.kind is PluginKind.ALIAS
    assert manifest.name == "stats"  # приведено к нижнему регистру
    member = manifest.members[0]
    assert member.name == "zscore" and member.param_names == ("x", "d") and member.body == "x / d"


def test_operator_manifest_parses() -> None:
    manifest = Manifest.from_dict(
        {
            "name": "ind",
            "kind": "operator",
            "members": [
                {"name": "ema", "params": ["field", "scalar"], "result": "field", "entry": "ema"}
            ],
        }
    )
    assert manifest.members[0].entry == "ema"
    assert manifest.members[0].signature is not None


def test_data_manifest_parses() -> None:
    manifest = Manifest.from_dict(
        {"name": "feed", "kind": "data", "members": [{"name": "s", "entry": "get_s"}]}
    )
    assert manifest.members[0].signature is None  # листья data не имеют сигнатуры вызова


@pytest.mark.parametrize(
    "manifest",
    [
        {"kind": "alias", "members": [{"name": "f", "params": [], "body": "1"}]},  # no name
        {"name": "x", "kind": "nope", "members": []},  # bad kind
        {"name": "x", "kind": "alias", "members": []},  # empty members
        {"name": "x", "kind": "alias", "members": [{"name": "f", "body": "1", "params": "x"}]},
        # kind параметра alias должен быть field/scalar, а не number:
        {
            "name": "x",
            "kind": "alias",
            "members": [{"name": "f", "params": [["n", "number"]], "body": "n"}],
        },
        {
            "name": "x",
            "kind": "operator",
            "members": [{"name": "f", "params": ["field"]}],
        },  # no entry
        {"name": "1bad", "kind": "alias", "members": [{"name": "f", "params": [], "body": "1"}]},
        # повторяющееся имя элемента:
        {
            "name": "x",
            "kind": "alias",
            "members": [
                {"name": "f", "params": [], "body": "1"},
                {"name": "f", "params": [], "body": "2"},
            ],
        },
    ],
)
def test_bad_manifests_rejected(manifest: dict[str, object]) -> None:
    with pytest.raises(PluginManifestError):
        Manifest.from_dict(manifest)
