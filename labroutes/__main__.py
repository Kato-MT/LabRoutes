"""Command-line interface for LabRoutes. Run from the repository root."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import firecrawl
from .changes import diff_routes, gpa_qualifier
from .parser import parse_routes

CATALOG = Path(__file__).resolve().parents[1] / "docs" / "catalog.json"
AUDIENCES = ("external", "local", "unspecified")


def arguments():
    cli = argparse.ArgumentParser(
        prog="python -m labroutes",
        description="Find undergraduate research routes and check the evidence.",
    )
    commands = cli.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="explore the bundled examples offline")
    search = commands.add_parser("search", help="find candidate pages via Firecrawl Search")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=5, help="1 to 100 (default 5)")
    scan = commands.add_parser("scan", help="get a public page via Firecrawl Scrape")
    scan.add_argument("url")
    scan.add_argument("--tag", help="opt in to Firecrawl Change Tracking with a stable tag")
    parse = commands.add_parser("parse", help="read a saved Markdown page offline")
    parse.add_argument("file", type=Path)
    parse.add_argument("--url", required=True, help="public source URL for citations")
    diff = commands.add_parser("diff", help="compare two saved snapshots offline")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    for cmd in (parse, scan):
        cmd.add_argument("--lab", required=True)
        cmd.add_argument("--institution", required=True, help="host university")
        cmd.add_argument("--out", type=Path, help="save all routes to a new JSON file")
    for cmd in (demo, parse, scan):
        cmd.add_argument("--audience", choices=AUDIENCES, help="filter displayed routes only")
    for cmd in (demo, parse, scan, search, diff):
        cmd.add_argument("--json", action="store_true", help="print machine-readable JSON")
    return cli


def read_snapshot(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if (not isinstance(data, dict) or data.get("schema") != 1
            or not isinstance(data.get("captured_at"), str)
            or not isinstance(data.get("routes"), list)):
        raise ValueError("Expected a LabRoutes schema 1 snapshot.")
    for route in data["routes"]:
        required = ("lab", "url", "heading", "action", "evidence")
        if (not isinstance(route, dict)
                or not all(isinstance(route.get(k), str) for k in required)
                or route.get("audience") not in AUDIENCES
                or not isinstance(route.get("line"), int)
                or not all(k in route and isinstance(route[k], (str, type(None)))
                           for k in ("gpa", "deadline"))):
            raise ValueError("Invalid route in snapshot. Check the schema and fields.")
    return data


def capture(args):
    lab, institution = args.lab.strip(), args.institution.strip()
    if not lab or not institution:
        raise ValueError("Supply a lab name and host institution.")
    if args.out:
        if args.out.exists() or args.out.is_symlink():
            raise ValueError("Output already exists. Choose a new snapshot filename.")
        if not args.out.parent.is_dir():
            raise ValueError("The output folder does not exist.")
    url = firecrawl.validate_url(args.url)
    status = None
    if args.command == "parse":
        markdown = args.file.read_text(encoding="utf-8-sig")
        if not markdown.strip():
            raise ValueError("The input Markdown is empty.")
    else:
        page = firecrawl.scrape(url, tag=args.tag)
        markdown, status = page["markdown"], page["change_status"]
    routes = parse_routes(markdown, lab=lab, url=url, institution=institution)
    snapshot = {
        "schema": 1,
        "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "change_status": status,
        "routes": [dict(r, institution=institution) for r in routes],
    }
    if args.out:
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(snapshot, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
    return snapshot


def show(text):
    # Treat page text as untrusted. Avoid terminal escape sequences.
    print("".join(c if c.isprintable() else " " for c in text))


def show_routes(data):
    count = len(data["routes"])
    show(f"Captured {data['captured_at']} | {count} {'route' if count == 1 else 'routes'}")
    if data.get("change_status"):
        show(f"Firecrawl page status: {data['change_status']}")
    if not data["routes"]:
        print("No matching undergraduate section detected. Check the original page.")
        return
    for r in data["routes"]:
        print()
        host = f" at {r['institution']}" if r.get("institution") else ""
        show(f"{r['lab']}{host} [{r['audience']}]  {r['action']}")
        show(f"  GPA: {r['gpa'] or 'unknown'}  |  Deadline: {r['deadline'] or 'unknown'}")
        show(f"  {r['heading']} (line {r['line']})")
        show(f"  Evidence: {r['evidence']}")
        for field in ("gpa_evidence", "deadline_evidence"):
            if r.get(field) and r[field] != r["evidence"]:
                show(f"  Source wording: {r[field]}")
        if r.get("note"):
            show(f"  Note: {r['note']}")
        show(f"  {r['url']}")
    print("\nVerify eligibility and current openings with the source.")


def show_diff(changes):
    if not changes:
        print("No changes to the extracted application routes.")
        return
    for change in changes:
        a, b = change["before"], change["after"]
        r = b or a
        show(f"{change['kind'].upper()}  {r['lab']} [{r['audience']}]  {r['heading']}")
        for field in change["fields"]:
            if field == "gpa":
                old, new = gpa_qualifier(a), gpa_qualifier(b)
                if old and new and old != new:
                    show(f"  gpa: {a[field]} ({old}) -> {b[field]} ({new})")
                    continue
            show(f"  {field}: {a[field] or 'unknown'} -> {b[field] or 'unknown'}")
        if not change["fields"]:
            show(f"  {r['action']}")
        show(f"  {r['url']}")
    print("A missing section may reflect a layout change. Verify it before assuming closure.")


def show_results(results):
    if not results:
        print("No candidate pages found. Try a broader query.")
    for i, item in enumerate(results, start=1):
        show(f"{i}. {item['title']}")
        show(f"   {item['url']}")
        if item["description"]:
            show(f"   {item['description']}")


def main(argv=None):
    args = arguments().parse_args(argv)
    try:
        if args.command == "diff":
            before = read_snapshot(args.before)["routes"]
            after = read_snapshot(args.after)["routes"]
            data = diff_routes(before, after)
            render = show_diff
        elif args.command == "search":
            data = firecrawl.search(args.query, limit=args.limit)
            render = show_results
        else:
            data = read_snapshot(CATALOG) if args.command == "demo" else capture(args)
            if args.audience:
                data["routes"] = [r for r in data["routes"] if r["audience"] == args.audience]
            render = show_routes
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            render(data)
    except (OSError, ValueError, firecrawl.FirecrawlError) as exc:
        print(f"LabRoutes: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
