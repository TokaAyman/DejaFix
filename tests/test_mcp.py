"""Exercise every MCP tool through a real MCP client session (in-memory transport)."""

from __future__ import annotations

import json
from typing import Any

import anyio
import pytest
from mcp import Client

from dejafix.mcp_server import build_server
from dejafix.store import Store

SSH = "git@gitlab.com: Permission denied (publickey).\nfatal: Could not read from remote repository."


def run(coro_fn: Any) -> Any:
    return anyio.run(coro_fn)


def call(store: Store, name: str, args: dict[str, Any]) -> Any:
    async def go() -> Any:
        async with Client(build_server(store)) as client:
            return await client.call_tool(name, args)
    return run(go)


def structured(result: Any) -> Any:
    assert not result.is_error, result.content
    data = result.structured_content
    return data["result"] if isinstance(data, dict) and set(data) == {"result"} else data


def test_lists_all_tools_with_descriptions(store: Store) -> None:
    async def go() -> Any:
        async with Client(build_server(store)) as client:
            return await client.list_tools(), client.instructions
    tools, instructions = run(go)
    names = {t.name for t in tools.tools}
    assert names == {"save_fix", "search_past_errors", "list_projects", "get_project_timeline",
                     "get_repeat_offenders", "mark_fix_result", "get_weekly_digest"}
    for t in tools.tools:
        assert t.description and len(t.description) > 30
        assert "ctx" not in json.dumps(t.input_schema)  # Context is injected, not a parameter
    assert instructions and "search_past_errors" in instructions
    assert "BEFORE you answer, even if you already" in instructions  # plain chats must search too
    assert "Did this solve your error?" in instructions and "Save only if they agree" in instructions


def test_save_then_repeat(store: Store) -> None:
    first = structured(call(store, "save_fix", {
        "project": "shop-api", "error_message": SSH, "cause": "key not loaded",
        "fix": "ssh-add ~/.ssh/id_ed25519", "tags": ["ssh", "gitlab"]}))
    assert first["is_new"] is True and first["times_seen"] == 1
    again = structured(call(store, "save_fix", {
        "project": "portfolio", "error_message": SSH, "cause": "key not loaded", "fix": "ssh-add"}))
    assert again["is_new"] is False and again["times_seen"] == 2 and again["id"] == first["id"]


def test_save_validation_error_does_not_crash(store: Store) -> None:
    r = call(store, "save_fix", {"project": "", "error_message": "x", "cause": "", "fix": "y"})
    assert r.is_error
    assert "project is required" in r.content[0].text


def test_search_returns_summary_and_hits(store: Store) -> None:
    store.save_fix("shop-api", SSH, fix="ssh-add", cause="agent empty")
    result = call(store, "search_past_errors", {"query": "Permission denied (publickey)"})
    assert result.content[0].text.startswith("Found 1 past fix")  # readable text for the model
    data = structured(result)
    assert data["hits"][0]["fix"]["project"] == "shop-api"
    assert "Found 1 past fix" in data["summary"]
    empty = structured(call(store, "search_past_errors", {"query": "totally unrelated"}))
    assert empty["hits"] == [] and "No past fixes" in empty["summary"]


def test_projects_timeline_offenders(store: Store) -> None:
    store.save_fix("a", SSH, fix="ssh-add", seen_at="2026-08-01T00:00:00Z")
    store.save_fix("b", SSH, fix="ssh-add", seen_at="2026-09-01T00:00:00Z")
    projects = structured(call(store, "list_projects", {}))
    assert {p["project"] for p in projects} == {"a", "b"}
    tl = structured(call(store, "get_project_timeline", {"project": "b"}))
    assert tl[0]["kind"] == "repeat"
    missing = call(store, "get_project_timeline", {"project": "nope"})
    assert missing.is_error and "Known projects" in missing.content[0].text
    off = structured(call(store, "get_repeat_offenders", {"limit": 5}))
    assert off[0]["times_seen"] == 2


def test_mark_fix_result(store: Store) -> None:
    r = store.save_fix("a", "boom", fix="restart")
    data = structured(call(store, "mark_fix_result", {"id": r.id, "worked": True}))
    assert data["worked"] is True
    bad = call(store, "mark_fix_result", {"id": 999, "worked": False})
    assert bad.is_error and "No fix with id 999" in bad.content[0].text


def test_recent_resource_and_prompt(store: Store) -> None:
    store.save_fix("a", "boom", fix="restart")

    async def go() -> Any:
        async with Client(build_server(store)) as client:
            res = await client.read_resource("dejafix://recent")
            prompt = await client.get_prompt("debug_with_memory", {"error": "boom"})
            return res, prompt
    res, prompt = run(go)
    payload = json.loads(res.contents[0].text)
    assert payload[0]["fix"] == "restart"
    assert "search_past_errors" in prompt.messages[0].content.text


@pytest.mark.parametrize("bad_limit", [0, 500])
def test_limit_validation(store: Store, bad_limit: int) -> None:
    r = call(store, "search_past_errors", {"query": "x", "limit": bad_limit})
    assert r.is_error


def test_search_result_reminds_the_ai_to_confirm_before_saving(store: Store) -> None:
    store.save_fix("shop-api", SSH, fix="ssh-add")
    for query in (SSH, "an unknown zzz problem"):  # with and without matches
        text = call(store, "search_past_errors", {"query": query}).content[0].text
        assert "call save_fix" in text and "Did this solve your error?" in text


def test_repeat_of_links_a_reworded_error(store: Store) -> None:
    old = store.save_fix("blog-site", "error: src refspec main does not match any", fix="commit first")
    args = {"project": "landing-page", "error_message": "cannot push: the main branch is missing on this new repo",
            "cause": "no commits", "fix": "commit first"}
    linked = structured(call(store, "save_fix", {**args, "repeat_of": old.id}))
    assert linked["id"] == old.id and linked["is_new"] is False and linked["times_seen"] == 2
    assert store.get_fix(old.id).projects == ["blog-site", "landing-page"]
    unknown = structured(call(store, "save_fix", {**args, "repeat_of": 9999}))  # bad id: normal detection
    assert unknown["is_new"] is True
