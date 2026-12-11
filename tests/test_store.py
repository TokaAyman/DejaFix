import pytest

from dejafix.store import NotFoundError, Store

SSH = "git@gitlab.com: Permission denied (publickey).\nfatal: Could not read from remote repository."


def test_save_new_fix(store: Store) -> None:
    r = store.save_fix("shop-api", SSH, fix="Add key with ssh-add", cause="ssh-agent empty")
    assert r.is_new and r.times_seen == 1 and r.category == "git"
    fix = store.get_fix(r.id)
    assert fix.project == "shop-api" and len(fix.occurrences) == 1


def test_repeat_across_projects_dedupes(store: Store) -> None:
    a = store.save_fix("shop-api", SSH, fix="ssh-add ~/.ssh/id_ed25519", seen_at="2026-08-01T10:00:00Z")
    b = store.save_fix("portfolio", SSH.replace("\n", " "), fix="ssh-add the key again",
                       tags="ssh", seen_at="2026-10-01T10:00:00Z")
    c = store.save_fix("ml-notes", SSH, fix="ssh-add, then test with ssh -T git@gitlab.com",
                       seen_at="2026-12-01T10:00:00Z")
    assert a.id == b.id == c.id
    assert (b.is_new, b.times_seen) == (False, 2)
    assert c.times_seen == 3
    assert "first fixed in 'shop-api'" in c.message
    detail = store.get_fix(a.id)
    assert detail.projects == ["shop-api", "portfolio", "ml-notes"]
    assert detail.fix.startswith("ssh-add, then test")  # latest fix wins
    assert detail.last_seen_at == "2026-12-01T10:00:00Z"
    assert detail.created_at == "2026-08-01T10:00:00Z"
    assert "ssh" in detail.tags


def test_secrets_redacted_before_storage(store: Store) -> None:
    token = "glpat-" + "aaaaBBBBccccDDDD1234"
    r = store.save_fix("p", f"push failed https://oauth2:{token}@gitlab.com/x.git", fix=f"rotate {token}")
    assert r.redacted_secrets >= 2
    fix = store.get_fix(r.id)
    assert token not in fix.error_message and token not in fix.fix


def test_validation(store: Store) -> None:
    with pytest.raises(ValueError):
        store.save_fix("", "err", fix="x")
    with pytest.raises(ValueError):
        store.save_fix("p", "  ", fix="x")
    with pytest.raises(ValueError):
        store.save_fix("p", "err", fix="")


def test_search_exact_match_ranks_first(store: Store) -> None:
    store.save_fix("a", "npm ERR! ERESOLVE unable to resolve dependency tree", fix="--legacy-peer-deps")
    store.save_fix("a", "Permission denied while writing log file", fix="chmod")
    target = store.save_fix("b", SSH, fix="ssh-add")
    hits = store.search(SSH.replace("gitlab.com", "gitlab.com"))
    assert hits[0].fix.id == target.id and hits[0].match == "exact"


def test_search_bm25_relevance(store: Store) -> None:
    store.save_fix("a", "Access to fetch blocked by CORS policy: No 'Access-Control-Allow-Origin' header",
                   fix="Add CORSMiddleware with the frontend origin")
    store.save_fix("a", "Bind for 0.0.0.0:5432 failed: port is already allocated", fix="docker ps; stop container")
    store.save_fix("a", "KeyError: 'DATABASE_URL'", fix="copy .env.example to .env")
    hits = store.search("CORS policy blocked my request")
    assert hits and "CORS" in hits[0].fix.error_message
    assert all(h.match == "text" for h in hits)
    assert store.search("port already allocated")[0].fix.fix.startswith("docker ps")


def test_search_feedback_lowers_bad_fixes(store: Store) -> None:
    bad = store.save_fix("a", "pip install fails: ResolutionImpossible numpy pandas", fix="downgrade everything")
    good = store.save_fix("b", "pip install fails: ResolutionImpossible numpy scipy", fix="use a fresh venv")
    store.mark_fix_result(bad.id, worked=False)
    store.mark_fix_result(good.id, worked=True)
    hits = store.search("pip ResolutionImpossible numpy")
    assert [h.fix.id for h in hits[:2]] == [good.id, bad.id]


def test_search_project_filter_and_empty(store: Store) -> None:
    store.save_fix("a", "vite build failed: Cannot find module", fix="npm ci")
    store.save_fix("b", "vite build failed: out of memory", fix="NODE_OPTIONS")
    assert {h.fix.project for h in store.search("vite build", project="b")} == {"b"}
    assert store.search("") == []
    assert store.search("zzzznotfound") == []


def test_search_survives_fts_special_characters(store: Store) -> None:
    store.save_fix("a", 'TypeError: "x" is not a function (AND OR NOT *)', fix="check import")
    assert store.search('"x" AND (OR) NOT * ^ -- near/3')  # must not raise


def test_mark_fix_result_and_not_found(store: Store) -> None:
    r = store.save_fix("a", "boom", fix="restart")
    f = store.mark_fix_result(r.id, True)
    assert f.worked is True and f.worked_count == 1
    with pytest.raises(NotFoundError):
        store.mark_fix_result(9999, True)
    with pytest.raises(NotFoundError):
        store.get_fix(9999)


def test_projects_timeline_offenders_stats(store: Store) -> None:
    store.save_fix("shop-api", SSH, fix="ssh-add", seen_at="2026-08-01T10:00:00Z")
    store.save_fix("shop-api", "KeyError: 'DATABASE_URL'", fix=".env", seen_at="2026-08-02T10:00:00Z")
    store.save_fix("portfolio", SSH, fix="ssh-add", seen_at="2026-10-01T10:00:00Z")

    projects = {p.project: p for p in store.list_projects()}
    assert projects["shop-api"].fix_count == 2
    assert projects["portfolio"].repeats_from_elsewhere == 1

    tl = store.timeline("portfolio")
    assert len(tl) == 1 and tl[0].kind == "repeat" and tl[0].origin_project == "shop-api"
    assert [e.kind for e in store.timeline("shop-api")] == ["new", "new"]

    off = store.repeat_offenders()
    assert len(off) == 1 and off[0].times_seen == 2 and off[0].projects == ["shop-api", "portfolio"]

    s = store.stats()
    assert (s.total_fixes, s.total_occurrences, s.repeats_caught, s.total_projects) == (2, 3, 1, 2)
    assert s.time_saved_minutes == 15
    assert len(s.weekly) == 16

    assert [e.occurrence_id for e in store.events_after(1)] == [2, 3]
    assert store.latest_occurrence_id() == 3


def test_list_fixes_filters(store: Store) -> None:
    store.save_fix("a", SSH, fix="ssh-add", seen_at="2026-08-01T10:00:00Z")
    store.save_fix("b", "npm ERR! ERESOLVE", fix="legacy peer deps", seen_at="2026-11-01T10:00:00Z")
    assert len(store.list_fixes()) == 2
    assert [f.project for f in store.list_fixes(category="dependency")] == ["b"]
    assert [f.project for f in store.list_fixes(date_from="2026-10-01")] == ["b"]
    assert [f.project for f in store.list_fixes(q="publickey")] == ["a"]
