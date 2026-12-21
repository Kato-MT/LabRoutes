"""Regression checks for the public walkthrough and annotated examples."""

import json
from pathlib import Path
import unittest

from labroutes.changes import diff_routes
from labroutes.parser import parse_routes
from tools.build_catalog import build

ROOT = Path(__file__).resolve().parents[1]


class CatalogTests(unittest.TestCase):
    def test_reproducible_examples(self):
        self.assertEqual(build(), json.loads((ROOT / "docs/catalog.json").read_text(encoding="utf-8")))

    def test_reviewed_routes(self):
        expected = {
            ("ARM Lab", "local"): ("Send CV", "3.5", None),
            ("ARM Lab", "external"): ("SURE", None, None),
            ("EPIC Lab", "local"): ("VIP", None, None),
            ("EPIC Lab", "external"): ("SURE", None, None),
            ("Hybrid Robotics", "local"): ("Apply online", None, None),
            ("Hybrid Robotics", "external"): ("Apply online", None, None),
            ("Nagpal Lab", "local"): ("Apply online", None, None),
            ("SDIP REU", "unspecified"): ("NSF ETAP", None, "February 15, 2027"),
        }
        rows = build()["routes"]
        self.assertEqual(len(rows), len(expected))
        for r in rows:
            key = (r["lab"], r["audience"])
            with self.subTest(key=key):
                self.assertEqual((r["action"], r["gpa"], r["deadline"]), expected[key])
                for k in ("gpa", "deadline"):
                    if r[k]:
                        self.assertIn(r[k], r[k + "_evidence"])

    def test_workshop_reorder_changes_only_one_deadline(self):
        def read(name):
            text = (ROOT / "examples" / name).read_text(encoding="utf-8")
            return parse_routes(text, lab="Sample", institution="State University",
                                url="https://example.org/robotics")
        changes = diff_routes(read("before.md"), read("after.md"))
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["fields"], ["deadline"])
        self.assertEqual(changes[0]["after"]["audience"], "external")
        self.assertEqual(changes[0]["after"]["deadline"], "February 1, 2027")

    def test_nested_program_information_and_audience_change(self):
        text = (
            "# Research for Undergraduates\n## Program Information\n"
            "**Dates**\nJune to August\n**Location**\nCampus\n**Financial Package**\n"
            "Application deadline is 11:59 p.m. (EST) March 21, 2027.\n"
            "**How to Apply**\nApply via ETAP.\n**Dates for graduate students**\nApply by May 1."
        )
        row, = parse_routes(text, lab="Summer", url="https://example.org/undergrads")
        self.assertEqual(row["deadline"], "March 21, 2027")
        self.assertEqual(row["action"], "NSF ETAP")
        self.assertEqual(row["audience"], "unspecified")

    def test_full_page_check_counts_each_route_once(self):
        from tools.check_sources import compare

        row = build()["routes"][0]
        found, missing, extra = compare([row], [row, row])
        self.assertEqual((found, sum(missing.values()), sum(extra.values())), (1, 0, 1))
        found, missing, extra = compare([row], [dict(row, audience="external")])
        self.assertEqual((found, sum(missing.values()), sum(extra.values())), (0, 1, 1))
