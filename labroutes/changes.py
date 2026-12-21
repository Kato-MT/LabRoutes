"""Compare extracted application routes, independently of page layout."""

import re
from collections import defaultdict
from decimal import Decimal


FIELDS = ("deadline", "gpa", "action")


def _text(value: str) -> str:
    return " ".join(value.casefold().split())


def _value(route: dict, field: str) -> str | Decimal | None:
    raw = route[field]
    if raw is None:
        return None
    text = _text(str(raw))
    if field == "gpa" and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", text):
        return Decimal(text)
    return text


def _group(rows: dict, keys: tuple[str, ...]) -> dict:
    groups = defaultdict(list)
    for index, route in rows.items():
        # Preserve URL path case. One page may describe several labs.
        source = (route["url"], _text(route["lab"]), route["audience"])
        groups[source + tuple(_value(route, k) for k in keys)].append(index)
    return groups


def diff_routes(before: list[dict], after: list[dict]) -> list[dict]:
    """Return changes to extracted fields, additions, then disappearances.

    Matching never crosses a source or audience boundary. Cancel identical
    rows one at a time, then pair unambiguous matches. If the remaining rows
    cannot be paired reliably, show both sides instead of inventing an edit.
    A disappearing route warrants review, not a conclusion that it closed.
    """
    old, new = dict(enumerate(before)), dict(enumerate(after))
    changes = []

    # Prefer a stable heading. If it changed, try stable content, then
    # an unchanged action, then a single remaining route for this audience.
    for keys in (("heading", *FIELDS), ("heading",), FIELDS, ("action",), ()):
        identical = all(field in keys for field in FIELDS)
        right = _group(new, keys)
        for key, left_ids in _group(old, keys).items():
            right_ids = right.get(key, [])
            unique = len(left_ids) == len(right_ids) == 1
            if not identical and not unique:
                continue
            for i, j in zip(left_ids, right_ids):
                a, b = old.pop(i), new.pop(j)
                fields = [f for f in FIELDS if _value(a, f) != _value(b, f)]
                if fields:
                    changes.append({
                        "kind": "changed", "fields": fields, "before": a, "after": b
                    })

    for row in new.values():
        changes.append({"kind": "added", "fields": [], "before": None, "after": row})
    for row in old.values():
        changes.append({"kind": "removed", "fields": [], "before": row, "after": None})
    return changes
