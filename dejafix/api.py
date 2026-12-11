"""FastAPI app: REST API for the dashboard + MCP over streamable HTTP at /mcp + static dashboard.

One process, one port, one SQLite file:
    uvicorn dejafix.api:app --port 8000
"""

from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field

from . import __version__, config
from .mcp_server import build_server
from .models import (
    Fix,
    FixDetail,
    ProjectSummary,
    RepeatOffender,
    SaveResult,
    SearchHit,
    Stats,
    TimelineEvent,
)
from .store import NotFoundError, Store

log = logging.getLogger("dejafix.api")

STATIC_DIR = Path(__file__).parent / "static"


class FixIn(BaseModel):
    project: str = Field(min_length=1, max_length=200)
    error_message: str = Field(min_length=1)
    fix: str = Field(min_length=1)
    cause: str = ""
    commands: str | None = None
    tags: list[str] | str | None = None
    category: str | None = None
    tool_context: str | None = None
    seen_at: str | None = Field(None, description="ISO timestamp; defaults to now (used by import).")


class ResultIn(BaseModel):
    worked: bool


def _transport_security() -> TransportSecuritySettings | None:
    """MCP's DNS-rebinding protection: localhost only, unless public hosts are configured."""
    hosts = config.allowed_hosts()
    if not hosts:
        return None  # SDK default for 127.0.0.1: localhost-only protection
    if hosts == ["*"]:
        return TransportSecuritySettings(enable_dns_rebinding_protection=False)
    local = ["127.0.0.1:*", "localhost:*", "[::1]:*"]
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=local + hosts + [f"{h}:*" for h in hosts],
        allowed_origins=[f"https://{h}" for h in hosts] + ["http://127.0.0.1:*", "http://localhost:*"],
    )


def create_app(store: Store | None = None) -> FastAPI:
    store = store or Store()
    mcp = build_server(store)
    mcp_http = mcp.streamable_http_app(transport_security=_transport_security())

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if config.seed_on_start() and store.count() == 0:
            from .demo import seed
            n = seed(store)
            log.info("seeded demo database with %d entries", n)
        # A mounted MCP app's own lifespan never runs, so we start its session manager here.
        async with mcp.session_manager.run():
            yield

    app = FastAPI(title="DejaFix API", version=__version__, lifespan=lifespan,
                  description="Fix history for the DejaFix dashboard. MCP endpoint: /mcp")
    app.state.store = store
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Mcp-Session-Id"],
    )

    # ------------------------------------------------------------------ routes

    @app.get("/health")
    def health() -> dict[str, object]:
        return {"status": "ok", "version": __version__, "fixes": store.count()}

    @app.get("/api/fixes", response_model=list[Fix])
    def list_fixes(
        project: str | None = None,
        q: str | None = None,
        category: str | None = None,
        date_from: str | None = Query(None, description="ISO date, inclusive"),
        date_to: str | None = Query(None, description="ISO date, inclusive"),
        limit: int = Query(50, ge=1, le=500),
        offset: int = Query(0, ge=0),
    ) -> list[Fix]:
        if date_to and len(date_to) == 10:
            date_to += "T23:59:59Z"
        return store.list_fixes(project=project, q=q, category=category, date_from=date_from,
                                date_to=date_to, limit=limit, offset=offset)

    @app.get("/api/search", response_model=list[SearchHit])
    def search(q: str, project: str | None = None, category: str | None = None,
               limit: int = Query(10, ge=1, le=50)) -> list[SearchHit]:
        return store.search(q, project=project, category=category, limit=limit)

    @app.get("/api/fixes/{fix_id}", response_model=FixDetail)
    def get_fix(fix_id: int) -> FixDetail:
        try:
            return store.get_fix(fix_id)
        except NotFoundError as e:
            raise HTTPException(404, str(e)) from e

    @app.post("/api/fixes", response_model=SaveResult, status_code=201)
    def create_fix(body: FixIn) -> SaveResult:
        try:
            return store.save_fix(project=body.project, error_message=body.error_message, fix=body.fix,
                                  cause=body.cause, commands=body.commands, tags=body.tags,
                                  category=body.category, tool_context=body.tool_context or "api",
                                  seen_at=body.seen_at)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e

    @app.post("/api/fixes/{fix_id}/result", response_model=Fix)
    def mark_result(fix_id: int, body: ResultIn) -> Fix:
        try:
            return store.mark_fix_result(fix_id, body.worked)
        except NotFoundError as e:
            raise HTTPException(404, str(e)) from e

    @app.get("/api/projects", response_model=list[ProjectSummary])
    def projects() -> list[ProjectSummary]:
        return store.list_projects()

    @app.get("/api/timeline", response_model=list[TimelineEvent])
    def timeline(project: str | None = None, limit: int = Query(300, ge=1, le=2000)) -> list[TimelineEvent]:
        return store.timeline(project, limit=limit)

    @app.get("/api/repeat-offenders", response_model=list[RepeatOffender])
    def repeat_offenders(limit: int = Query(10, ge=1, le=100)) -> list[RepeatOffender]:
        return store.repeat_offenders(limit)

    @app.get("/api/stats", response_model=Stats)
    def stats() -> Stats:
        return store.stats()

    @app.get("/api/events", response_model=list[TimelineEvent])
    def events(after: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)) -> list[TimelineEvent]:
        """Polling fallback for the live feed: occurrences with id > after."""
        return store.events_after(after, limit)

    @app.get("/api/stream")
    async def stream(request: Request, after: int | None = Query(None, ge=0),
                     max_seconds: float | None = Query(None, include_in_schema=False)) -> StreamingResponse:
        """Server-Sent Events: one `occurrence` event per new or repeated fix."""
        last = after if after is not None else await asyncio.to_thread(store.latest_occurrence_id)

        async def gen() -> AsyncIterator[str]:
            nonlocal last
            loop = asyncio.get_running_loop()
            started, beat = loop.time(), loop.time()
            yield f"event: ready\ndata: {json.dumps({'after': last})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                for ev in await asyncio.to_thread(store.events_after, last):
                    last = ev.occurrence_id
                    yield f"id: {last}\nevent: occurrence\ndata: {ev.model_dump_json()}\n\n"
                now = loop.time()
                if now - beat > 15:
                    beat = now
                    yield ": keep-alive\n\n"
                if max_seconds is not None and now - started > max_seconds:
                    break
                await asyncio.sleep(1.0)

        return StreamingResponse(gen(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    # MCP over streamable HTTP at exactly /mcp (no /mcp/ redirect).
    app.router.routes.extend(mcp_http.routes)

    # ----------------------------------------------------------- dashboard SPA
    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path.startswith(("api/", "mcp")):
            raise HTTPException(404)
        candidate = (STATIC_DIR / path).resolve()
        if path and candidate.is_file() and STATIC_DIR.resolve() in candidate.parents:
            return FileResponse(candidate)
        index = STATIC_DIR / "index.html"
        if index.is_file():
            return FileResponse(index)
        raise HTTPException(404, "Dashboard not built. Run: cd dashboard && npm run build")

    return app


def _make_default_app() -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    return create_app()


def __getattr__(name: str) -> object:
    # Lazy `app` so importing this module (e.g. in tests) doesn't touch the default DB.
    if name == "app":
        global app
        app = _make_default_app()
        return app
    raise AttributeError(name)
