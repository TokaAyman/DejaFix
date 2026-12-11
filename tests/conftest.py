from __future__ import annotations

from pathlib import Path

import pytest

from dejafix.store import Store


@pytest.fixture()
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Store:
    db = tmp_path / "test.db"
    monkeypatch.setenv("DEJAFIX_DB", str(db))
    return Store(db)
