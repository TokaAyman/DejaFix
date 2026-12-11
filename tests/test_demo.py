"""The demo seed doubles as a realistic fingerprinting benchmark."""

from dejafix.demo import ENTRIES, seed
from dejafix.fingerprint import is_same_error
from dejafix.store import Store


def test_seed_groups_realistic_repeats(store: Store) -> None:
    n = seed(store)
    assert n == len(ENTRIES)
    ssh = next(o for o in store.repeat_offenders(20) if "(publickey)" in o.error_message)
    assert ssh.times_seen == 4
    assert ssh.projects == ["shop-api", "ml-notebook", "chat-bot", "portfolio-site"]
    docker = next(o for o in store.repeat_offenders(20) if "port is already allocated" in o.error_message)
    assert docker.times_seen == 3
    stats = store.stats()
    assert stats.total_projects == 6
    assert stats.repeats_caught >= 15
    assert stats.fixes_this_week > 0  # demo is relative to "now", never looks stale


def test_seed_reset_is_idempotent(store: Store) -> None:
    seed(store)
    first = store.count()
    seed(store, reset=True)
    assert store.count() == first


def test_near_duplicate_boundaries() -> None:
    a = "Traceback ...\nModuleNotFoundError: No module named 'dotenv'"
    b = "Traceback ...\nKeyError: 'DATABASE_URL' while loading settings module"
    assert not is_same_error(a, b)
    assert not is_same_error("boom", "boom")  # too short to judge fuzzily (exact hash handles it)
    long = "git@gitlab.com: Permission denied (publickey).\nfatal: Could not read from remote repository.\nPlease make sure you have the correct access rights and the repository exists."
    short = "git@gitlab.com: Permission denied (publickey).\nfatal: Could not read from remote repository."
    assert is_same_error(long, short)
    nr1 = "'claude' is not recognized as an internal or external command, operable program or batch file."
    nr2 = "'\"D:documentsDejaFix.venvScriptsdejafix-mcp.exe\"' is not recognized as an internal or external command, operable program or batch file."
    assert not is_same_error(nr1, nr2)  # same shape, different root cause


def test_search_first_line_excerpt_is_same_error(store: Store) -> None:
    seed(store)
    hits = store.search("git@gitlab.com: Permission denied (publickey)")
    assert hits[0].match == "near" and "(publickey)" in hits[0].fix.error_message
    # short generic queries stay "related", never claimed as the same error
    assert all(h.match == "text" for h in store.search("permission denied"))


def test_search_reports_near_match(store: Store) -> None:
    seed(store)
    hits = store.search("Bind for 0.0.0.0:9999 failed: port is already allocated on endpoint my-new-thing "
                        "Error response from daemon: driver failed programming external connectivity")
    assert hits[0].match in ("exact", "near")
    assert "port is already allocated" in hits[0].fix.error_message
