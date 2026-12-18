from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path
from typing import Literal

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _resolve_faq_path() -> Path:
    candidates = [
        _REPO_ROOT / "content" / "first_aid" / "guidance_assistant_faq.v1.json",
        Path("/app/content/first_aid/guidance_assistant_faq.v1.json"),
    ]
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]


@lru_cache(maxsize=1)
def _get_retriever():
    from ml.guidance_rag.retriever import ApprovedGuidanceRetriever

    return ApprovedGuidanceRetriever(_resolve_faq_path())


def query_approved_guidance(query: str, lang: Literal["en", "kn", "hi", "ta"] = "en") -> dict:
    return _get_retriever().retrieve(query=query, lang=lang)
