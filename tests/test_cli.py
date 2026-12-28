"""The CLI tests run with no network or API key."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from labroutes import __main__ as cli

URL = "https://lab.example.edu/join/"
META = ("--lab", "Sample", "--institution", "Georgia Tech")
PAGE = """# Opportunities
**Undergraduates (Georgia Tech students)**
Minimum GPA of 3.5. Send a CV.
**Undergraduates (not at Georgia Tech)**
Apply through SURE.
**Graduate students**
This text should never appear in the output.
"""


class CommandTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.md = Path(directory.name) / "lab page.md"
        self.md.write_text(PAGE, encoding="utf-8")
        self.out = self.md.with_suffix(".json")
        self.parse = ("parse", str(self.md), "--url", URL, *META)

    def invoke(self, *args, success=True):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = cli.main(list(args))
        self.assertEqual(result, 0 if success else 1, stderr.getvalue())
        self.assertEqual((stderr if success else stdout).getvalue(), "")
        return (stdout if success else stderr).getvalue()

    def test_filtered_display_full_snapshot_offline(self):
        output = self.invoke(*self.parse, "--audience", "external", "--out", str(self.out))
        self.assertIn("SURE", output)
        self.assertNotIn("3.5", output)
        data = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertEqual(set(data), {"schema", "routes", "captured_at", "change_status"})
        self.assertIsNone(data["change_status"])
        self.assertEqual(len(data["routes"]), 2)
        self.assertEqual(data["routes"][0]["institution"], "Georgia Tech")
        self.assertNotIn("never appear", str(data))
        with patch.object(cli, "CATALOG", self.out):
            view = json.loads(self.invoke("demo", "--json", "--audience", "local"))
        self.assertEqual([r["audience"] for r in view["routes"]], ["local"])

    def test_scan_tag_and_status(self):
        page = {"markdown": PAGE, "url": URL, "change_status": "same"}
        with patch.object(cli.firecrawl, "scrape", return_value=page) as get:
            data = json.loads(self.invoke("scan", URL, *META, "--tag", "demo", "--json"))
        get.assert_called_once_with(URL, tag="demo")
        self.assertEqual(data["change_status"], "same")
        self.assertEqual(len(data["routes"]), 2)

    def test_no_overwrite_or_unnecessary_live_call(self):
        self.out.write_text("keep me", encoding="utf-8")
        with patch.object(cli.firecrawl, "scrape") as get:
            error = self.invoke("scan", URL, *META, "--out", str(self.out), success=False)
        self.assertIn("exists", error)
        self.assertEqual(self.out.read_text(encoding="utf-8"), "keep me")
        get.assert_not_called()

    def test_search_and_control_characters(self):
        results = [{"title": "Lab\x1b[31m", "url": URL, "description": "Apply now"}]
        with patch.object(cli.firecrawl, "search", return_value=results) as search:
            self.assertEqual(json.loads(self.invoke("search", "labs", "--json")), results)
            search.assert_called_once_with("labs", limit=5)
            plain = self.invoke("search", "labs", "--limit", "2")
            search.assert_called_with("labs", limit=2)
            self.assertIn(URL, plain)
            self.assertNotIn("\x1b", plain)

    def test_diff_saved_snapshots(self):
        revised = self.out.with_name("new.json")
        self.invoke(*self.parse, "--out", str(self.out))
        self.md.write_text(PAGE.replace("3.5", "3.2"), encoding="utf-8")
        self.invoke(*self.parse, "--out", str(revised))
        args = ("diff", str(self.out), str(revised))
        self.assertIn("3.5 -> 3.2", self.invoke(*args))
        self.assertEqual([c["fields"] for c in json.loads(self.invoke(*args, "--json"))],
                         [["gpa"]])

    def test_diff_explains_a_qualifier_change(self):
        revised = self.out.with_name("new.json")
        sample = "## Visiting undergraduates\nPreferred GPA: 3.5. Apply online."
        self.md.write_text(sample, encoding="utf-8")
        self.assertIn("Preferred GPA: 3.5.", self.invoke(*self.parse, "--out", str(self.out)))
        self.md.write_text(sample.replace("Preferred", "Minimum"), encoding="utf-8")
        self.invoke(*self.parse, "--out", str(revised))
        self.assertIn("3.5 (preferred) -> 3.5 (required)",
                      self.invoke("diff", str(self.out), str(revised)))

    def test_bad_snapshots_exit_cleanly(self):
        for data in ([], {}, {"schema": 1, "routes": [{}], "captured_at": "2026-01-01"}):
            self.out.write_text(json.dumps(data), encoding="utf-8")
            error = self.invoke("diff", str(self.out), str(self.out), success=False)
            self.assertIn("snapshot", error)
            self.assertNotIn("Traceback", error)

    def test_no_sections_does_not_imply_rejection(self):
        self.md.write_text("# About\nOnly a mission statement.", encoding="utf-8")
        self.assertIn("Check the original page", self.invoke(*self.parse))
        self.assertEqual(json.loads(self.invoke(*self.parse, "--json"))["routes"], [])

    def test_live_failure_has_no_snapshot(self):
        with patch.object(cli.firecrawl, "scrape", side_effect=cli.firecrawl.FirecrawlError("Offline")):
            message = self.invoke("scan", URL, *META, "--out", str(self.out), success=False)
        self.assertIn("Offline", message)
        self.assertFalse(self.out.exists())
