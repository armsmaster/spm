"""Canonical storage, nested patching and revision diffs for both catalogs."""
from typing import Any

from pydantic import BaseModel


def card_json(f: BaseModel) -> dict[str, Any]:
    """Canonical JSON of a card: dates as ISO strings, no ``None``/empty values (compact, diff-friendly)."""
    return _compact(f.model_dump(mode="json"))


def _compact(v: Any) -> Any:
    if isinstance(v, dict):
        out = {k: _compact(x) for k, x in v.items()}
        return {k: x for k, x in out.items() if x not in (None, "", [], {})}
    if isinstance(v, list):
        return [_compact(x) for x in v]
    return v


def flatten(d: dict[str, Any] | None, prefix: str = "") -> dict[str, Any]:
    """{"fees": {"ter_pct": 2.1}} → {"fees.ter_pct": 2.1}; lists stay whole."""
    out: dict[str, Any] = {}
    for k, v in (d or {}).items():
        path = f"{prefix}{k}"
        if isinstance(v, dict) and v:
            out.update(flatten(v, path + "."))
        else:
            out[path] = v
    return out


def card_diff(old: dict[str, Any] | None, new: dict[str, Any]) -> dict[str, dict[str, Any]]:
    fo, fn = flatten(old), flatten(new)
    return {k: {"old": fo.get(k), "new": fn.get(k)} for k in sorted(set(fo) | set(fn)) if fo.get(k) != fn.get(k)}


def deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    """``merge`` uploads: nested objects are merged (periods and payouts are added or updated one by one),
    everything else (lists included) is replaced."""
    out = dict(base)
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out
