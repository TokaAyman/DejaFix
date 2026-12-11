"""Pydantic models shared by the MCP tools (structured output) and the REST API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Fix(BaseModel):
    id: int
    project: str = Field(description="Project where this error was first fixed.")
    error_message: str
    error_fingerprint: str
    category: str
    cause: str
    fix: str
    commands: str | None = None
    tags: list[str] = []
    tool_context: str | None = Field(None, description="Which AI client saved it.")
    created_at: str
    last_seen_at: str
    times_seen: int
    worked: bool | None = Field(None, description="Latest feedback: did the fix work?")
    worked_count: int = 0
    failed_count: int = 0
    original_minutes: float | None = Field(None, description="Measured time to fix it the first time.")


class Occurrence(BaseModel):
    id: int
    fix_id: int
    project: str
    seen_at: str
    tool_context: str | None = None
    minutes_to_fix: float | None = Field(None, description="Measured time to fix this occurrence.")
    saved_by: str | None = Field(None, description="Team mode: who saved it.")


class FixDetail(Fix):
    occurrences: list[Occurrence] = []
    projects: list[str] = Field([], description="Every project where this error appeared.")


class SaveResult(BaseModel):
    id: int
    is_new: bool = Field(description="False means this error was seen before (a repeat).")
    times_seen: int
    fingerprint: str
    category: str
    redacted_secrets: int = Field(description="How many secrets were stripped before saving.")
    message: str
    minutes_to_fix: float | None = Field(None, description="Measured or reported minutes to fix, if known.")


class SearchHit(BaseModel):
    fix: Fix
    score: float
    match: Literal["exact", "near", "text", "semantic"] = Field(
        description="exact = same fingerprint, near = same error with small differences, "
                    "text = keyword relevance, semantic = embedding similarity.")
    projects: list[str] = []


class SearchResult(BaseModel):
    summary: str
    hits: list[SearchHit]


class ProjectSummary(BaseModel):
    project: str
    fix_count: int = Field(description="Distinct errors seen in this project.")
    occurrence_count: int
    repeats_from_elsewhere: int = Field(description="Errors first fixed in another project.")
    last_activity: str


class TimelineEvent(BaseModel):
    occurrence_id: int
    seen_at: str
    project: str
    kind: Literal["new", "repeat"]
    fix_id: int
    origin_project: str
    error_message: str
    category: str
    cause: str
    fix: str
    times_seen: int
    saved_by: str | None = None


class RepeatOffender(BaseModel):
    fix_id: int
    error_message: str
    category: str
    fix: str
    times_seen: int
    projects: list[str]
    first_seen: str
    last_seen: str


class DigestItem(BaseModel):
    fix_id: int
    error_headline: str
    category: str
    fix: str
    times_in_period: int
    times_total: int
    projects: list[str]


class Digest(BaseModel):
    days: int
    period_start: str
    period_end: str
    errors_logged: int
    new_fixes: int
    repeats_caught: int
    time_saved_minutes: int
    minutes_per_repeat: int
    active_projects: list[str]
    top_repeats: list[DigestItem]
    new_this_period: list[DigestItem]
    suggestions: list[str]
    markdown: str = Field(description="The digest rendered as Markdown (for chat, standups, READMEs).")


class CategoryCount(BaseModel):
    category: str
    count: int


class WeekBucket(BaseModel):
    week_start: str
    new: int
    repeats: int


class Stats(BaseModel):
    total_fixes: int
    total_projects: int
    total_occurrences: int
    repeats_caught: int
    fixes_this_week: int
    repeats_this_week: int
    minutes_per_repeat: int
    time_saved_minutes: int = Field(description="Measured savings plus minutes_per_repeat for unmeasured repeats.")
    measured_repeats: int = 0
    measured_saved_minutes: float = 0
    top_categories: list[CategoryCount]
    weekly: list[WeekBucket]
