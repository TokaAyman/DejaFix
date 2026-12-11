import pytest

from dejafix.redact import redact, redact_with_count

# Fake, well-formed-looking secrets assembled at runtime so no scanner flags this file.
GH = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
GL = "glpat-" + "xY9zAb8CdEfGh7IjKlMn"
SK = "sk-" + "proj-" + "abcDEF123456ghiJKL789mno"
AWS = "AKIA" + "IOSFODNN7EXAMPLE"
JWT = "eyJhbGciOiJIUzI1NiJ9." + "eyJzdWIiOiIxMjM0NTY3ODkwIn0." + "dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U"


@pytest.mark.parametrize("secret", [GH, GL, SK, AWS, JWT])
def test_known_token_formats_are_removed(secret: str) -> None:
    out, n = redact_with_count(f"fatal: auth failed using {secret} for push")
    assert secret not in out
    assert "[REDACTED]" in out
    assert n >= 1


def test_private_key_block_is_removed() -> None:
    key = "-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAE\nAAAA\n-----END OPENSSH PRIVATE KEY-----"
    out = redact(f"my key is\n{key}\nplease help")
    assert "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAE" not in out
    assert "[REDACTED_PRIVATE_KEY]" in out
    assert out.startswith("my key is") and out.endswith("please help")


def test_authorization_header_keeps_scheme() -> None:
    out = redact("curl -H 'Authorization: Bearer abc.def.ghi123' https://api.example.com")
    assert "abc.def.ghi123" not in out
    assert "Authorization: Bearer [REDACTED]" in out


def test_password_and_api_key_assignments() -> None:
    out = redact("DATABASE_PASSWORD=hunter2 api_key: 'zzz999' SECRET_TOKEN=\"t0ps3cret\"")
    assert "hunter2" not in out and "zzz999" not in out and "t0ps3cret" not in out
    assert "DATABASE_PASSWORD=[REDACTED]" in out


def test_credentials_in_git_remote_url() -> None:
    out = redact("fatal: unable to access 'https://oauth2:mytoken123@gitlab.com/team/app.git/'")
    assert "mytoken123" not in out
    assert "https://[REDACTED]@gitlab.com/team/app.git/" in out


def test_long_hex_and_high_entropy_base64() -> None:
    hex_secret = "a" * 10 + "0123456789abcdef" * 3
    b64_secret = "Zm9vYmFyQmF6UXV4MTIzNDU2Nzg5MEFCQ0RFRkdISUpLTE1O"
    out = redact(f"x {hex_secret} y {b64_secret} z")
    assert hex_secret not in out and b64_secret not in out


def test_normal_error_text_is_untouched() -> None:
    texts = [
        "git@gitlab.com: Permission denied (publickey).",
        "ModuleNotFoundError: No module named 'fastapi'",
        "fatal: repository 'https://gitlab.com/ayman/shop-api.git/' not found",
        "File /usr/local/lib/python3.12/site-packages/some_package/module_name/file.py line 3",
        "commit 9fceb02d0ae598e95dc970b74767f19372d61af8",  # 40-char git SHA is not a secret
        "Use the password reset page",
    ]
    for t in texts:
        out, n = redact_with_count(t)
        assert out == t, f"changed: {t!r} -> {out!r}"
        assert n == 0


def test_empty_and_none() -> None:
    assert redact("") == ""
    assert redact(None) == ""
