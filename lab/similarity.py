"""How much two texts share, by runs of three words (specs-002 ADR-014).

A leaf module: the training examples and the test cases use the same measure. It
catches edited copies, not a paraphrase written from memory.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from functools import lru_cache

METHOD = "word-trigram-jaccard"
_APOSTROPHES = re.compile(r"['’‘]")
_WORD = re.compile(r"[^\W_]+")


@lru_cache(maxsize=4096)
def _trigrams(text: str) -> frozenset[tuple[str, ...]]:
    """The distinct word triples; a text of one or two words counts as one short run."""
    plain = _APOSTROPHES.sub("", unicodedata.normalize("NFKC", text).lower())
    words = _WORD.findall(plain)
    if not words:
        return frozenset()
    return frozenset(tuple(words[i : i + 3]) for i in range(max(1, len(words) - 2)))


def trigram_jaccard(a: str, b: str) -> float:
    """Shared word triples over all distinct triples: 0 (nothing shared) to 1 (the same)."""
    x, y = _trigrams(a), _trigrams(b)
    if not x and not y:
        return 1.0
    shared = len(x & y)
    return shared / (len(x) + len(y) - shared)


def closest(text: str, others: Mapping[str, str]) -> tuple[str, float] | None:
    """(id, score) of the most similar text, the first on a tie; None when there are none."""
    best = None
    for ident, other in others.items():
        score = trigram_jaccard(text, other)
        if best is None or score > best[1]:
            best = (ident, score)
    return best
