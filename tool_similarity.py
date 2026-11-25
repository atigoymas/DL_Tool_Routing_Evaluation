"""
How similar two banking tools are, used to build "similar distractor" candidate
sets (prepare_dataset.py) and to label errors as similar-intent confusions
(analyze.py).

similarity(a, b) = Jaccard overlap of content words in the two tools' names and
descriptions (data/tools.json) + 0.5 x Jaccard overlap of the bank tables the two
tools act on (data/bank.sql, intents.data_tables). Tools that read the same data
(card_arrival vs. card_delivery_estimate) and share wording score highest.
"""

import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STOPWORDS = {
    "a", "an", "and", "the", "or", "of", "to", "for", "with", "when", "has", "have", "been", "that", "is", "are",
    "be", "by", "on", "in", "about", "help", "questions", "user", "user's", "account", "an", "it", "its", "not",
    "can", "what", "how", "which", "whether", "still", "being", "this", "using", "used",
}
SIMILAR_CUTOFF = 0.25  # pairs at or above this count as "similar" when labelling errors


def _words(text):
    return {w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOPWORDS and len(w) > 2}


@lru_cache(maxsize=1)
def _profiles():
    tools = json.loads((ROOT / "data" / "tools.json").read_text(encoding="utf-8"))
    tables = {}
    sql = (ROOT / "data" / "bank.sql").read_text(encoding="utf-8")
    for name, data_tables in re.findall(r"\(\s*\d+,\s*'([^']+)',\s*'\w+',\s*\d,\s*'([^']*)'", sql):
        tables[name] = {t for t in data_tables.split(",") if t}
    return {
        name: (_words(name.replace("_", " ") + " " + info["description"]), tables.get(name, set()))
        for name, info in tools.items()
    }


def _jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def similarity(a, b):
    if a == b:
        return 1.0
    p = _profiles()
    (wa, ta), (wb, tb) = p[a], p[b]
    return round(_jaccard(wa, wb) + 0.5 * _jaccard(ta, tb), 4)


def most_similar(tool, k, pool=None):
    """The k tools most similar to `tool` (ties broken by name for reproducibility)."""
    pool = [t for t in (pool or _profiles()) if t != tool]
    return sorted(pool, key=lambda t: (-similarity(tool, t), t))[:k]
