"""Frozen food database. Loaded once from the JSON snapshot shipped with the package."""
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "foods.json"
MEALS = ("breakfast", "lunch", "dinner", "snack")


@lru_cache(maxsize=1)
def load():
    raw = json.loads(DB_PATH.read_text(encoding="utf-8"))
    raw["by_id"] = {f["id"]: f for f in raw["foods"]}
    return raw


def foods():
    return load()["foods"]


def by_id():
    return load()["by_id"]


_PREFIX = re.compile(r"^(dị ứng( với)?|không ăn( được)?|không thích|kiêng|tránh|bỏ|no|allergic to)\s+")


def normalize(term):
    t = unicodedata.normalize("NFC", str(term)).lower().strip(" .,;!")
    t = re.sub(r"\s+", " ", t)
    return _PREFIX.sub("", t).strip()


def resolve_exclusions(terms):
    """Map free-text exclusion terms to the set of banned food ids.

    Order: alias table -> exact tag / food id -> substring of the Vietnamese name.
    Returns (banned_ids, unresolved_terms). Deterministic, no I/O beyond the snapshot.
    """
    db = load()
    banned, unresolved = set(), []
    for term in terms or []:
        t = normalize(term)
        if not t:
            continue
        keys = db["exclusion_aliases"].get(t) or [t.replace(" ", "_")]
        hit = {f["id"] for f in db["foods"] if f["id"] in keys or set(keys) & set(f["tags"])}
        if not hit:
            hit = {f["id"] for f in db["foods"] if t in normalize(f["name_vi"])}
        if hit:
            banned |= hit
        else:
            unresolved.append(term)
    return banned, unresolved
