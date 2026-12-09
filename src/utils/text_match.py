"""Whole-word keyword matching shared by mood detection and lorebook matching.

Plain substring search produces false positives in French ("garde" inside
"regarde", "las" inside "classique"). Keywords are matched as whole words
instead, tolerating a feminine/plural ending ("curieux" -> "curieuse" is still
listed explicitly, but "larme" also matches "larmes").

A keyword ending with ``*`` is a stem and matches any word starting with it
("innov*" -> "innove", "innovation").
"""

import re
from functools import lru_cache

# Optional French/English inflection tolerated after a full keyword
_INFLECTION = r"(?:e|s|es)?"


@lru_cache(maxsize=4096)
def keyword_pattern(keyword: str) -> re.Pattern:
    """Compile a case-insensitive whole-word pattern for ``keyword``."""
    kw = keyword.strip().lower()
    if kw.endswith("*"):
        body = re.escape(kw[:-1]) + r"\w*"
    else:
        body = re.escape(kw) + _INFLECTION
    # Collapse escaped spaces so multi-word keywords survive extra whitespace
    body = body.replace(r"\ ", r"\s+")
    return re.compile(rf"(?<!\w){body}(?!\w)", re.IGNORECASE)


def count_keyword(keyword: str, text: str) -> int:
    """Number of whole-word occurrences of ``keyword`` in ``text``."""
    if not keyword or not keyword.strip("* ") or not text:
        return 0
    return len(keyword_pattern(keyword).findall(text))


def contains_keyword(keyword: str, text: str) -> bool:
    """True if ``keyword`` appears as a whole word in ``text``."""
    if not keyword or not keyword.strip("* ") or not text:
        return False
    return keyword_pattern(keyword).search(text) is not None
