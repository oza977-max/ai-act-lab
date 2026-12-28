"""Made-up training examples for the P6 tests: random words, valid records, no real cases."""

import json
import random
import shutil

from conftest import ROOT

WORDS = [a + b for a in ["ba", "ce", "di", "fo", "gu", "ha", "je", "ki", "lo", "mu"] for b in ["ran", "tel", "vis", "mon", "dur"]]  # fmt: skip


def text(seed, words=100):
    rng = random.Random(seed)
    return " ".join(rng.choice(WORDS) for _ in range(words - 1)) + " end."


def record(**changes):
    return {
        "tier": "minimal", "route": None, "annex_iii_area": None, "annex_iii_point": None,
        "annex_i_legislation": None, "art50_flag": False, "articles": ["Art. 6"],
        "review_reason": None, "reason": "The tool affects nobody's rights.", **changes,
    }  # fmt: skip


def review(**changes):
    return record(**{
        "tier": "needs-human-review", "review_reason": "missing-fact",
        "articles": ["Art. 6(3)", "Annex III 4(a)"],
        "reason": "The description does not say who decides.", **changes,
    })  # fmt: skip


def example(n, batch=1, **changes):
    row = {
        "id": f"TD-{n:04d}", "description": text(n), "group": "minimal", "record": record(),
        "tags": [], "sector": "other", "batch": batch, "written_by": "claude", "never_train": False,
    }  # fmt: skip
    row.update(changes)
    return row


def edited(source, words):
    """The same text with `words` words changed, spread through it."""
    parts = source.split()
    for k in range(words):
        parts[(k + 1) * len(parts) // (words + 1)] = f"changed{k}"
    return " ".join(parts)


def make_root(tmp_path, gold=()):
    """A scratch repository: the real settings and a made-up exam."""
    (tmp_path / "data" / "train" / "batches").mkdir(parents=True)
    (tmp_path / "data" / "gold").mkdir()
    for name in ("near-copy.toml", "sectors.toml"):
        shutil.copy(ROOT / "data" / "train" / name, tmp_path / "data" / "train" / name)
    rows = [{"id": i, "description": d} for i, d in gold] or [
        {"id": "GC-001", "description": text("gold")}
    ]
    write(tmp_path / "data" / "gold" / "gold-v2.jsonl", rows)
    return tmp_path


def dumps(row):
    """Raw Unicode as Claude writes it; escaped only where UTF-8 cannot hold it."""
    line = json.dumps(row, ensure_ascii=False)
    return json.dumps(row) if "\ud800" in line else line


def write(path, rows):
    path.write_text(
        "".join((r if isinstance(r, str) else dumps(r)) + "\n" for r in rows),
        encoding="utf-8",
    )


def write_batch(root, rows, batch=1):
    write(root / "data" / "train" / "batches" / f"batch-{batch:02d}.jsonl", rows)


def fake_lengths(rows):
    """(whole line, learning part) without a tokenizer: one token a word."""
    out = []
    for r in rows:
        n = len(r["description"].split())
        out.append((4542 + n, n))
    return out
