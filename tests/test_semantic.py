"""Optional semantic search: plumbing tested with a tiny deterministic 'concept' embedder."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Sequence

import pytest

from dejafix import semantic
from dejafix.store import Store

CONCEPTS = [
    {"ssh", "publickey", "key", "keys", "agent"},
    {"denied", "refused", "rejected", "permission", "forbidden"},
    {"port", "allocated", "bind", "busy", "occupied"},
    {"cors", "origin", "blocked", "browser"},
    {"env", "environment", "variable", "missing", "database_url"},
]


def fake_embed(texts: Sequence[str]) -> list[list[float]]:
    out = []
    for t in texts:
        words = set(re.findall(r"[a-z_]+", t.lower()))
        out.append([float(len(words & c)) for c in CONCEPTS] + [0.01])
    return out


@pytest.fixture()
def sem_store(tmp_path: Path) -> Store:
    s = Store(tmp_path / "sem.db", embedder=("fake-concepts", fake_embed))
    s.save_fix("shop-api", "git@gitlab.com: Permission denied (publickey).", fix="load it", cause="agent empty")
    s.save_fix("infra", "Bind for 0.0.0.0:5432 failed: port is already allocated", fix="stop old container")
    return s


def test_finds_same_meaning_with_different_words(sem_store: Store) -> None:
    query = "my ssh keys get refused by the server"
    hits = sem_store.search(query)
    assert hits and hits[0].match == "semantic"
    assert "publickey" in hits[0].fix.error_message


def test_disabled_store_has_no_semantic_hits(tmp_path: Path) -> None:
    s = Store(tmp_path / "plain.db", embedder=None)
    s.save_fix("shop-api", "git@gitlab.com: Permission denied (publickey).", fix="load it", cause="agent empty")
    assert all(h.match != "semantic" for h in s.search("my ssh keys get refused by the server"))


def test_embeddings_refresh_when_fix_text_changes(sem_store: Store) -> None:
    sem_store.search("ssh")  # builds vectors
    sem_store.save_fix("web", "git@gitlab.com: Permission denied (publickey).", fix="ssh-add",
                       cause="the environment variable SSH_AUTH_SOCK was missing")
    hits = sem_store.search("environment variable missing")
    assert any("publickey" in h.fix.error_message for h in hits)


def test_broken_embedder_never_breaks_search(tmp_path: Path) -> None:
    def boom(_: Sequence[str]) -> list[list[float]]:
        raise RuntimeError("model crashed")
    s = Store(tmp_path / "b.db", embedder=("broken", boom))
    s.save_fix("a", "Bind for 0.0.0.0:5432 failed: port is already allocated", fix="stop it")
    assert s.search("port already allocated")[0].match in ("text", "near", "exact")


def test_enabled_without_library_falls_back(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    import builtins
    real_import = builtins.__import__

    def no_ml(name: str, *a: object, **k: object) -> object:
        if name in ("sentence_transformers", "fastembed"):
            raise ImportError(name)
        return real_import(name, *a, **k)  # type: ignore[arg-type]
    monkeypatch.setattr(builtins, "__import__", no_ml)
    monkeypatch.setattr(semantic, "_cached", False)
    monkeypatch.setenv("DEJAFIX_EMBEDDINGS", "local")
    assert semantic.get_embedder() is None
    assert "Falling back to full-text search" in caplog.text
    monkeypatch.delenv("DEJAFIX_EMBEDDINGS")
    monkeypatch.setattr(semantic, "_cached", False)
    assert semantic.get_embedder() is None  # off by default


def test_vector_pack_roundtrip_and_cosine() -> None:
    v = [0.5, -1.0, 2.0]
    assert semantic.unpack(semantic.pack(v)) == pytest.approx(v)
    assert semantic.cosine([1, 0], [1, 0]) == pytest.approx(1.0)
    assert semantic.cosine([1, 0], [0, 1]) == pytest.approx(0.0)
    assert semantic.cosine([0, 0], [1, 1]) == 0.0
