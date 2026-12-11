from dejafix.categorize import categorize
from dejafix.fingerprint import fingerprint, normalize_error


def test_same_ssh_error_in_different_projects_matches() -> None:
    a = "git@gitlab.com: Permission denied (publickey).\nfatal: Could not read from remote repository."
    b = "git@gitlab.com: Permission denied (publickey).  fatal: Could not read from remote repository"
    assert fingerprint(a) == fingerprint(b)


def test_paths_and_line_numbers_are_ignored() -> None:
    a = 'File "C:\\Users\\ayman\\proj-a\\app\\main.py", line 12, in <module>\nModuleNotFoundError: No module named \'fastapi\''
    b = 'File "/home/runner/work/proj-b/src/main.py", line 98, in <module>\nModuleNotFoundError: No module named \'fastapi\''
    assert fingerprint(a) == fingerprint(b)


def test_ports_ids_and_timestamps_are_ignored() -> None:
    a = ("2026-08-01T10:22:01Z Error response from daemon: driver failed: Bind for 0.0.0.0:5432 failed: "
         "port is already allocated (container 3f2a9c1b7d4e)")
    b = ("2026-11-20T08:01:59Z Error response from daemon: driver failed: Bind for 0.0.0.0:3000 failed: "
         "port is already allocated (container 9e8d7c6b5a41)")
    assert fingerprint(a) == fingerprint(b)


def test_remote_urls_with_different_repos_match() -> None:
    a = "remote: The project you were looking for could not be found. fatal: repository 'https://gitlab.com/ayman/shop-api.git/' not found"
    b = "remote: The project you were looking for could not be found. fatal: repository 'https://gitlab.com/team/portfolio.git/' not found"
    assert fingerprint(a) == fingerprint(b)


def test_uuid_and_username_are_ignored() -> None:
    a = "request 123e4567-e89b-12d3-a456-426614174000 failed for alice@example.com"
    b = "request 9f1c2b3a-0000-4000-8000-000000000001 failed for bob@example.com"
    assert fingerprint(a) == fingerprint(b)


def test_different_errors_differ() -> None:
    assert fingerprint("No module named 'fastapi'") != fingerprint("No module named 'requests'")
    assert fingerprint("Permission denied (publickey)") != fingerprint("Connection refused")


def test_normalize_is_lowercase_and_collapsed() -> None:
    assert normalize_error("  FATAL:\n\n  Boom  ") == "fatal: boom"


def test_fingerprint_is_short_hex() -> None:
    fp = fingerprint("anything")
    assert len(fp) == 16 and all(c in "0123456789abcdef" for c in fp)


def test_categorize() -> None:
    assert categorize("git@gitlab.com: Permission denied (publickey).") == "git"
    assert categorize("npm ERR! ERESOLVE unable to resolve dependency tree") == "dependency"
    assert categorize("blocked by CORS policy: No 'Access-Control-Allow-Origin' header") == "network"
    assert categorize("KeyError: 'DATABASE_URL' environment variable not set") == "config"
    assert categorize("HTTP 401 Unauthorized") == "auth"
    assert categorize("something odd happened") == "other"
    # Regressions found on the demo data:
    assert categorize("Access to fetch at 'http://x' from origin 'http://y' has been blocked by CORS policy") == "network"
    assert categorize("TypeError: Cannot read properties of undefined (reading 'map')",
                      cause="component rendered before the fetch resolved") == "runtime"
    assert categorize("ERROR: failed to solve: failed to compute cache key") == "build"
    assert categorize("pip SSLError: CERTIFICATE_VERIFY_FAILED") == "network"
    assert categorize("'claude' is not recognized as an internal or external command") == "config"
    assert categorize("To gitlab.com:a/b.git\n ! [rejected] main -> main (fetch first)") == "git"
    assert categorize("weird failure", cause="the .env file was missing") == "config"
