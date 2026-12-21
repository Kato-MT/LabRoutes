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
