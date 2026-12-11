"""Optional semantic search with a small local embedding model.

Enabled with DEJAFIX_EMBEDDINGS=local. Uses `sentence-transformers` (all-MiniLM-L6-v2) if installed,
else `fastembed` (BAAI/bge-small-en-v1.5, ONNX, no torch). If neither is installed, or the model
cannot load, DejaFix logs one warning and keeps using FTS5 search only: never a hard dependency.
"""

from __future__ import annotations

import array
import logging
import math
from typing import Callable, Sequence

from . import config
from .fingerprint import normalize_error

log = logging.getLogger("dejafix.semantic")

Embedder = Callable[[Sequence[str]], list[list[float]]]

_cached: tuple[str, Embedder] | None | bool = False  # False = not tried yet


def _load() -> tuple[str, Embedder] | None:
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore[import-not-found]
        model = SentenceTransformer("all-MiniLM-L6-v2")
        return "all-MiniLM-L6-v2", lambda texts: [list(map(float, v)) for v in model.encode(list(texts))]
    except Exception as e:  # noqa: BLE001 - optional dependency
        log.debug("sentence-transformers unavailable: %s", e)
    try:
        from fastembed import TextEmbedding  # type: ignore[import-not-found]
        fe = TextEmbedding("BAAI/bge-small-en-v1.5")
        return "bge-small-en-v1.5", lambda texts: [list(map(float, v)) for v in fe.embed(list(texts))]
    except Exception as e:  # noqa: BLE001 - optional dependency
        log.debug("fastembed unavailable: %s", e)
    log.warning("DEJAFIX_EMBEDDINGS=local but no embedding library could be loaded; "
                "install one with `pip install sentence-transformers` or `pip install fastembed`. "
                "Falling back to full-text search.")
    return None


def get_embedder() -> tuple[str, Embedder] | None:
    """(model name, embed function) when semantic search is enabled and available, else None."""
    global _cached
    if config.embeddings_mode() != "local":
        return None
    if _cached is False:
        _cached = _load()
    return _cached or None


def fix_text(error_message: str, cause: str, tags: str = "") -> str:
    """What we embed for a fix: the normalised error (paths/ids removed) plus cause and tags."""
    return f"{normalize_error(error_message)[:1500]} | {cause[:500]} | {tags}"


def pack(vec: Sequence[float]) -> bytes:
    return array.array("f", vec).tobytes()


def unpack(blob: bytes) -> list[float]:
    a = array.array("f")
    a.frombytes(blob)
    return list(a)


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0
