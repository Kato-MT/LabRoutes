"""Generate the explorer's reviewed examples from short, attributed excerpts."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from labroutes.parser import parse_routes  # noqa: E402


def build():
    sources = json.loads((ROOT / "examples/sources.json").read_text(encoding="utf-8"))
    rows = []
    for item in sources:
        kwargs = {k: item[k] for k in ("lab", "url", "institution")}
        parsed = parse_routes(item["markdown"], **kwargs)
        if sorted(r["audience"] for r in parsed) != sorted(item["notes"]):
            raise ValueError(f"Check audiences for {item['lab']}: {parsed}")
        for r in parsed:
            r.update(institution=item["institution"], topic=item["topic"],
                     note=item["notes"][r["audience"]])
            rows.append(r)
    return dict(schema=1, captured_at="2026-12-21", change_status=None, routes=rows)


if __name__ == "__main__":
    target = ROOT / "docs/catalog.json"
    target.write_text(json.dumps(build(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
