from __future__ import annotations

import json
from pathlib import Path

import pytest

from dejafix.cli import main
from dejafix.store import Store


def test_add_search_import_export_seed(store: Store, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    main(["add", "-p", "shop-api", "-e", "git@gitlab.com: Permission denied (publickey).",
          "-c", "agent empty", "-f", "ssh-add", "--commands", "ssh-add ~/.ssh/id_ed25519", "-t", "ssh"])
    assert "Saved new fix #1" in capsys.readouterr().out

    main(["search", "publickey"])
    out = capsys.readouterr().out
    assert "#1" in out and "$ ssh-add ~/.ssh/id_ed25519" in out

    main(["search", "publickey", "--json"])
    assert json.loads(capsys.readouterr().out)[0]["fix"]["fix"] == "ssh-add"

    f = tmp_path / "fixes.json"
    f.write_text(json.dumps({"fixes": [
        {"project": "b", "error": "git@gitlab.com: Permission denied (publickey).", "fix": "ssh-add",
         "seen_at": "2026-09-01T00:00:00Z"},
        {"project": "b", "error_message": "KeyError: 'DATABASE_URL'", "fix": "cp .env.example .env"},
    ]}))
    main(["import", str(f)])
    assert "2 entries: 1 new fixes, 1 repeats" in capsys.readouterr().out
    assert store.count() == 2

    main(["export"])
    exported = json.loads(capsys.readouterr().out)
    assert len(exported) == 3 and {e["project"] for e in exported} == {"shop-api", "b"}
    assert [e["seen_at"] for e in exported] == sorted(e["seen_at"] for e in exported)  # chronological
    assert all(e["uid"] for e in exported)

    with pytest.raises(SystemExit):
        main(["seed"])  # refuses to overwrite existing data
    main(["seed", "--reset"])
    assert "Seeded" in capsys.readouterr().out
    main(["stats"])
    assert "repeats caught" in capsys.readouterr().out


def test_import_rejects_bad_file(store: Store, tmp_path: Path) -> None:
    f = tmp_path / "bad.json"
    f.write_text(json.dumps([{"project": "x"}]))
    with pytest.raises(SystemExit, match="missing field"):
        main(["import", str(f)])
