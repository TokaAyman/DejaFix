"""DejaFix MCP server: exposes the fix-history store to any MCP client.

Run locally over stdio (default):   dejafix-mcp
Run over streamable HTTP:           dejafix-mcp --http --port 8000   (or mount via dejafix.api)
"""

from __future__ import annotations

import argparse
import logging
import sys
from typing import Annotated, Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import Field

from . import __version__, autosync, config
from .digest import build_digest
from .models import Digest, Fix, ProjectSummary, RepeatOffender, SaveResult, SearchResult, TimelineEvent
from .store import NotFoundError, Store

log = logging.getLogger("dejafix.mcp")

REPO_URL = "https://github.com/TokaAyman/DejaFix"

INSTRUCTIONS = """\
DejaFix is the user's memory of errors they have already fixed, across all their projects.
These rules apply in every conversation, including a simple chat question about an error.

1. SEARCH FIRST. Whenever the user mentions an error (pasted, described in their own words, or
   produced by a command you ran), call `search_past_errors` BEFORE you answer, even if you already
   know the solution: the user wants to know whether they solved it before, and how. If a past fix
   matches, lead with it and name the project it came from. Otherwise answer normally.
2. FIND OUT IF IT WORKED. Users often do not say so.
   - Confirmed: the user says it worked (any wording), or you re-ran the command and it succeeded.
     Go to rule 3 without asking.
   - Unclear: the user moves on to another topic, or stops asking about the error. Answer their new
     message, then ask once: "Did this solve your error? If yes, I'll save the fix to DejaFix."
     Save only if they agree. Do not ask again if they ignore it or say no.
   - Not solved: keep helping. Never save a fix that was not confirmed.
3. SAVE. Once confirmed, call `save_fix` without being asked: project (repo/folder name), the original
   error message, root cause, the fix, and the exact commands. Never include secrets; DejaFix also
   redacts tokens and keys.
4. If the fix came from DejaFix, pass its id as `repeat_of` when saving, and also call `mark_fix_result` with worked=true or worked=false.
Keep it quiet: one search per error, at most one question, one save.
"""

# Repeated in every search result, so clients that ignore server instructions still see it.
AFTER_SEARCH = ("Answer the error now, without asking about saving yet. Later: when the user confirms it worked, "
                "call save_fix. If a later message moves on without saying, ask once: \"Did this solve your error? If yes, I'll save the fix to DejaFix.\"")

ReadOnly = ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=False)


def _client_name(ctx: Context | None) -> str | None:
    """Best-effort name of the connected MCP client (e.g. 'claude-code')."""
    if ctx is None:
        return None
    try:
        params = ctx.session.client_params
        info = getattr(params, "client_info", None) or getattr(params, "clientInfo", None)
        return getattr(info, "name", None)
    except Exception:  # noqa: BLE001 - purely informational
        return None


def _user_name(ctx: Context | None) -> str | None:
    """Team mode: the name behind the bearer token of this MCP request (HTTP only)."""
    if ctx is None:
        return None
    try:
        headers = ctx.headers or {}
        auth = headers.get("authorization") or headers.get("Authorization") or ""
        if auth.startswith("Bearer "):
            return config.accepted_tokens().get(auth[7:])
    except Exception:  # noqa: BLE001 - attribution is best-effort
        return None
    return None


def _summarize(hits: list[Any], query: str) -> str:
    if not hits:
        return f"No past fixes found for: {query[:120]!r}. Help the user solve it.\n{AFTER_SEARCH}"
    lines = [f"Found {len(hits)} past fix(es). Best match first:"]
    for i, h in enumerate(hits, 1):
        f = h.fix
        where = ", ".join(h.projects) or f.project
        verdict = {True: " [worked before]", False: " [did NOT work last time]", None: ""}[f.worked]
        lines.append(
            f"{i}. #{f.id} ({h.match}, seen {f.times_seen}x in {where}, last {f.last_seen_at[:10]}){verdict}\n"
            f"   error: {f.error_message[:160]}\n"
            f"   cause: {f.cause[:200] or '-'}\n"
            f"   fix:   {f.fix[:300]}"
            + (f"\n   cmds:  {f.commands[:300]}" if f.commands else "")
        )
    lines.append(AFTER_SEARCH)
    return "\n".join(lines)


def build_server(store: Store | None = None) -> MCPServer:
    """Create the MCP server. `store` is injectable for tests."""
    _store = store
    mcp = MCPServer(
        name="dejafix",
        title="DejaFix - error fix memory",
        description="Memory of every error you have already fixed: search past fixes before debugging, "
                    "save new fixes after solving, across all your projects.",
        instructions=INSTRUCTIONS,
        website_url=REPO_URL,
        version=__version__,
    )

    def st() -> Store:
        nonlocal _store
        if _store is None:
            _store = Store()
        return _store

    @mcp.tool(
        title="Save a confirmed fix",
        description="Save an error and how it was fixed. Call this without being asked as soon as the fix is "
                    "confirmed: the user says it worked, or the command now succeeds. If the user moves on "
                    "without saying, ask once whether it solved the error and save only if they agree. If the same error was seen before (in any "
                    "project) it is counted as a repeat instead of a duplicate. Secrets are redacted.",
    )
    def save_fix(
        project: Annotated[str, Field(description="Project/repo name, e.g. the git repo folder name.")],
        error_message: Annotated[str, Field(description="The original error text (key lines of output).")],
        cause: Annotated[str, Field(description="Root cause in one or two sentences.")],
        fix: Annotated[str, Field(description="What fixed it, written so it can be reused next time.")],
        commands: Annotated[str | None, Field(description="Exact shell commands used, one per line.")] = None,
        tags: Annotated[list[str] | None, Field(description="Short keywords, e.g. ['ssh','gitlab'].")] = None,
        category: Annotated[str | None, Field(
            description="Optional: git, auth, network, build, dependency, config, runtime, other. "
                        "Guessed automatically when omitted.")] = None,
        minutes_spent: Annotated[float | None, Field(
            ge=0, le=600, description="Optional: minutes spent debugging, if known. Otherwise DejaFix measures it "
                                     "from the earlier search_past_errors call for this error.")] = None,
        repeat_of: Annotated[int | None, Field(
            description="Id (#number) of the past fix from search_past_errors that solved this error, if you "
                        "reused one. Links this save as a repeat. Only for the same error.")] = None,
        ctx: Context | None = None,
    ) -> SaveResult:
        log.info("tool save_fix project=%s", project)
        try:
            result = st().save_fix(project=project, error_message=error_message, cause=cause, fix=fix,
                                   commands=commands, tags=tags, category=category,
                                   tool_context=_client_name(ctx), minutes_spent=minutes_spent,
                                   saved_by=_user_name(ctx), repeat_of=repeat_of)
        except ValueError as e:
            raise ToolError(str(e)) from e
        if url := autosync.trigger(st(), project, result.id):
            result.message += f" Syncing to the dashboard at {url}."
        return result

    @mcp.tool(
        title="Search past errors",
        description="Search the user's history of fixed errors and bugs: git, docker, npm, pip, build, "
                    "network, SSL, database, config and runtime problems. Call this FIRST whenever the user "
                    "mentions any error, before answering, even if you already know the solution and even in a "
                    "simple chat. Pass the key error text. Returns ranked past fixes (exact repeats first) "
                    "with cause, fix, commands, project and how often it happened.",
        annotations=ReadOnly,
    )
    def search_past_errors(
        query: Annotated[str, Field(description="Error text or a short description of the problem.")],
        project: Annotated[str | None, Field(description="Only search within this project.")] = None,
        limit: Annotated[int, Field(ge=1, le=20, description="Max results.")] = 5,
    ) -> Annotated[CallToolResult, SearchResult]:
        log.info("tool search_past_errors q=%r project=%s", query[:80], project)
        hits = st().search(query, project=project, limit=limit, record=True)
        result = SearchResult(summary=_summarize(hits, query), hits=hits)
        # Text for the model to read; structured data for clients/UIs that use it.
        return CallToolResult(content=[TextContent(type="text", text=result.summary)],
                              structured_content=result.model_dump())

    @mcp.tool(title="List projects", description="List all projects with how many errors were fixed in each.",
              annotations=ReadOnly)
    def list_projects() -> list[ProjectSummary]:
        log.info("tool list_projects")
        return st().list_projects()

    @mcp.tool(
        title="Project timeline",
        description="Chronological list (newest first) of errors fixed or repeated in one project.",
        annotations=ReadOnly,
    )
    def get_project_timeline(
        project: Annotated[str, Field(description="Project name, see list_projects.")],
    ) -> list[TimelineEvent]:
        log.info("tool get_project_timeline project=%s", project)
        events = st().timeline(project)
        if not events:
            known = ", ".join(p.project for p in st().list_projects()) or "none yet"
            raise ToolError(f"No history for project '{project}'. Known projects: {known}")
        return events

    @mcp.tool(
        title="Repeat offenders",
        description="The errors that keep coming back, most frequent first, with the projects they hit.",
        annotations=ReadOnly,
    )
    def get_repeat_offenders(
        limit: Annotated[int, Field(ge=1, le=50, description="Max results.")] = 10,
    ) -> list[RepeatOffender]:
        log.info("tool get_repeat_offenders limit=%s", limit)
        return st().repeat_offenders(limit)

    @mcp.tool(
        title="Mark fix result",
        description="Record whether a reused fix worked. Fixes that failed rank lower in future searches.",
        annotations=ToolAnnotations(idempotentHint=False, destructiveHint=False, openWorldHint=False),
    )
    def mark_fix_result(
        id: Annotated[int, Field(description="Fix id from search_past_errors.")],
        worked: Annotated[bool, Field(description="True if the fix solved the problem again.")],
    ) -> Fix:
        log.info("tool mark_fix_result id=%s worked=%s", id, worked)
        try:
            return st().mark_fix_result(id, worked)
        except NotFoundError as e:
            raise ToolError(str(e)) from e

    @mcp.tool(
        title="Weekly digest",
        description="Summary of the last N days: errors logged, new fixes, repeats caught, the errors that "
                    "kept coming back, and suggestions (e.g. fix a root cause that keeps recurring). "
                    "Use when the user asks what broke recently or wants a standup/retro summary.",
        annotations=ReadOnly,
    )
    def get_weekly_digest(
        days: Annotated[int, Field(ge=1, le=90, description="Period length in days.")] = 7,
    ) -> Annotated[CallToolResult, Digest]:
        log.info("tool get_weekly_digest days=%s", days)
        d = build_digest(st(), days)
        return CallToolResult(content=[TextContent(type="text", text=d.markdown)],
                              structured_content=d.model_dump())

    @mcp.resource("dejafix://recent", name="recent_fixes", title="Recent fixes",
                  description="The 10 most recently seen fixes.", mime_type="application/json")
    def recent_fixes() -> str:
        log.info("resource dejafix://recent")
        import json
        return json.dumps([f.model_dump() for f in st().recent(10)], indent=2)

    @mcp.resource("dejafix://fix/{fix_id}", name="fix_detail", title="Fix detail",
                  description="One fix with every occurrence.", mime_type="application/json")
    def fix_detail(fix_id: int) -> str:
        log.info("resource dejafix://fix/%s", fix_id)
        return st().get_fix(int(fix_id)).model_dump_json(indent=2)

    @mcp.prompt(name="debug_with_memory", title="Debug with DejaFix memory",
                description="Check past fixes for an error before debugging it.")
    def debug_with_memory(error: str) -> str:
        return (f"I hit this error:\n\n{error}\n\nFirst call search_past_errors with the key lines. "
                "If a past fix matches, apply it and tell me which project it came from. Otherwise "
                "debug it. Once I confirm it is fixed, call save_fix with cause, fix and commands. If I move "
                "on without saying, ask me once if it was solved before saving.")

    return mcp


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="dejafix-mcp", description="DejaFix MCP server")
    parser.add_argument("--http", action="store_true", help="Serve streamable HTTP instead of stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    # stdout is the MCP channel in stdio mode, so all logs go to stderr.
    logging.basicConfig(level=logging.INFO, stream=sys.stderr,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    store = Store()
    autosync.trigger(store)  # catch up on anything an earlier session could not send
    server = build_server(store)
    if args.http:
        server.run(transport="streamable-http", host=args.host, port=args.port)
    else:
        server.run()


if __name__ == "__main__":
    main()
