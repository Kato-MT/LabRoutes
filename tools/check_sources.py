"""Compare Firecrawl Markdown against the eight reviewed routes.

Pass --directory DIR to read numbered Markdown files (1.md, 2.md, ... in
examples/sources.json order). --live makes one billable request per page.
Only named fields are compared. Raw source content is never saved or printed.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from labroutes.firecrawl import FirecrawlError, scrape  # noqa: E402
from labroutes.parser import parse_routes  # noqa: E402


def key(row):
    return tuple(row[f] for f in ("audience", "action", "gpa", "deadline"))


def compare(expected, observed):
    """Match each reference once. Keep unexpected sections visible for review."""
    ref = Counter(map(key, expected))
    got = Counter(map(key, observed))
    return sum((ref & got).values()), ref - got, got - ref


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--directory", type=Path, help="folder of saved Firecrawl Markdown files")
    mode.add_argument("--live", action="store_true", help="use Firecrawl credits for all pages")
    args = cli.parse_args()
    examples = json.loads((ROOT / "examples/sources.json").read_text(encoding="utf-8"))
    catalog = json.loads((ROOT / "docs/catalog.json").read_text(encoding="utf-8"))
    found = extras = missing = 0
    for index, example in enumerate(examples, 1):
        url = example["url"]
        expected = [r for r in catalog["routes"] if r["url"] == url]
        try:
            if args.live:
                text = scrape(url)["markdown"]
            else:
                text = (args.directory / f"{index}.md").read_text(encoding="utf-8-sig")
        except (OSError, FirecrawlError, ValueError) as exc:
            cli.exit(2, f"Stopped at {example['lab']}. {exc}\n")
        rows = parse_routes(text, lab=example["lab"], url=url, institution=example["institution"])
        count, lost, added = compare(expected, rows)
        print(f"{example['lab']:<18} {count}/{len(expected)} matched, "
              f"{sum(added.values())} additional sections")
        for group in lost.elements():
            print("  Check missing or changed reference", group)
        found += count
        missing += sum(lost.values())
        extras += sum(added.values())
    print(f"Matched {found} of {found+missing} expected routes. Review {extras} additional sections.")
    return int(bool(missing))


if __name__ == "__main__":
    raise SystemExit(main())
