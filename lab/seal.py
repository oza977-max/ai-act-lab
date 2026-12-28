"""Recognising the sealed test set (specs-002 training-and-measurement, "recognising the seal").

A leaf module. A case file is sealed, whatever its name or meta says, if it holds any
`T-` id, or if any description's normalised sha256 is listed in a committed
`data/test/*.hashes.txt`. The case loaders of `lab.bakeoff` and `lab.evaluate`
refuse a sealed file.

P5-C01 builds this minimal version, so the loaders are wired from the start. P8-C01
adds `--final`, the use record (`use_entries`, `append_use`) and writes the hashes
file; it owns the normalisation below and must change writer and reader together.
"""

from __future__ import annotations

import hashlib
import unicodedata
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_ID_PREFIX = "T-"


def description_sha256(description: str) -> str:
    """sha256 of a description after Unicode NFC and collapsing all whitespace."""
    normal = " ".join(unicodedata.normalize("NFC", description).split())
    return hashlib.sha256(normal.encode("utf-8")).hexdigest()


def sealed_hashes(root: Path = ROOT) -> set[str]:
    hashes: set[str] = set()
    for path in sorted((Path(root) / "data" / "test").glob("*.hashes.txt")):
        hashes.update(
            line.strip()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    return hashes


def is_sealed(cases: Iterable[tuple[str, str]], root: Path = ROOT) -> bool:
    """True if any (id, description) belongs to the sealed test set."""
    cases = list(cases)
    if any(isinstance(i, str) and i.startswith(TEST_ID_PREFIX) for i, _ in cases):
        return True
    hashes = sealed_hashes(root)
    return bool(hashes) and any(
        isinstance(d, str) and description_sha256(d) in hashes for _, d in cases
    )
