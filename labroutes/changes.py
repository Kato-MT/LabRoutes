"""Compare extracted application routes, independently of page layout."""

import re
from collections import defaultdict
from decimal import Decimal


FIELDS = ("deadline", "gpa", "action")


def _text(value: str) -> str:
    return " ".join(value.casefold().split())


def gpa_qualifier(route: dict) -> str | None:
    """Use only explicit, unambiguous wording next to the GPA."""
    excerpt = route.get("gpa_evidence")
    if not route.get("gpa") or not isinstance(excerpt, str):
        return None
    text = _text(excerpt)
    if re.search(r"\b(no|not|never|without)\b", text):
        return None
    # Reduce both "3.5 GPA" and "GPA of 3.5" to a common anchor.
    text = re.sub(r"\b(?:\d(?:\.\d+)?\+? )?(?:cumulative )?gpa"
                  r"(?: *(?:of |is |: *)?\d(?:\.\d+)?)?\b", "gpa", text)

    def near(words):
        return re.search(rf"\b(?:{words}) gpa\b|\bgpa (?:is )?(?:{words})\b", text)

    preferred = near("preferred|recommended|desired")
    required = near("minimum|required|mandatory|at least")
    if bool(preferred) != bool(required):
        return "preferred" if preferred else "required"
    return None


def _value(route: dict, field: str) -> str | Decimal | None:
    if field == "qualifier":
        return gpa_qualifier(route)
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
    """Compare within each source and audience, leaving ambiguous edits unpaired."""
    # A disappearing route warrants review, not a conclusion that it closed.
    old, new = dict(enumerate(before)), dict(enumerate(after))
    changes = []

    # Prefer a stable heading. If it changed, try stable content, then
    # an unchanged action, then a single remaining route for this audience.
    # Match explicit rules first, then allow older snapshots without evidence.
    exact = (*FIELDS, "qualifier")
    for keys in (("heading", *exact), ("heading", *FIELDS), ("heading",),
                 exact, FIELDS, ("action",), ()):
        identical = all(field in keys for field in FIELDS)
        right = _group(new, keys)
        for key, left_ids in _group(old, keys).items():
            right_ids = right.get(key, [])
            unique = len(left_ids) == len(right_ids) == 1
            if not identical and not unique:
                continue
            for i, j in zip(left_ids, right_ids):
                a, b = old.pop(i), new.pop(j)
                rule_changed = {gpa_qualifier(a), gpa_qualifier(b)} == {"preferred", "required"}
                fields = [f for f in FIELDS if _value(a, f) != _value(b, f)
                          or (f == "gpa" and rule_changed)]
                if fields:
                    changes.append({
                        "kind": "changed", "fields": fields, "before": a, "after": b
                    })

    for row in new.values():
        changes.append({"kind": "added", "fields": [], "before": None, "after": row})
    for row in old.values():
        changes.append({"kind": "removed", "fields": [], "before": row, "after": None})
    return changes
