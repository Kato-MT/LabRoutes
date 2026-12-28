import unittest

from labroutes.changes import diff_routes
from labroutes.parser import parse_routes


def route(**overrides):
    return {
        "lab": "Example Lab", "url": "https://example.edu/join",
        "audience": "external", "heading": "Visiting undergraduates",
        "line": 7, "action": "Summer program", "evidence": "Apply in spring.",
        "gpa": None, "deadline": "March 1", **overrides,
    }


class RouteDiffTests(unittest.TestCase):
    def test_same_numeric_gpa_becomes_a_minimum(self):
        def snapshot(label):
            return parse_routes(
                f"## Visiting undergraduates\n{label} GPA: 3.5. Apply online.",
                lab="Example Lab", url="https://example.edu/join")

        old, new = snapshot("Preferred"), snapshot("Minimum")
        for a, b in ((old, new), (new, old)):
            self.assertEqual(diff_routes(a, b), [{
                "kind": "changed", "fields": ["gpa"], "before": a[0], "after": b[0],
            }])

    def test_equivalent_gpa_wording_and_reordered_duplicates(self):
        a = route(gpa="3.5", gpa_evidence="Preferred GPA: 3.5.")
        b = route(gpa="3.5", gpa_evidence="Minimum GPA: 3.5.")
        a2 = dict(a, gpa="3.50", gpa_evidence="A 3.50 GPA is RECOMMENDED.")
        b2 = dict(b, gpa_evidence="A 3.5 GPA is required.")
        self.assertEqual(diff_routes([a, b], [b2, a2]), [])
        self.assertEqual(diff_routes([a, b], [b2, b2])[0]["before"], a)
        self.assertEqual(diff_routes([a2], [b2])[0]["fields"], ["gpa"])

    def test_ambiguous_or_missing_qualifier_is_not_a_rule_change(self):
        required = route(gpa="3.5", gpa_evidence="Minimum GPA: 3.5.")
        self.assertEqual(diff_routes([route(gpa="3.5")], [required]), [])
        for evidence in (None, [], "GPA: 3.5.", "A 3.5 GPA is not preferred.",
                         "A minimum GPA of 3.5 is preferred.",
                         "A 3.5 GPA and prior experience preferred."):
            with self.subTest(evidence=evidence):
                self.assertEqual(diff_routes([dict(required, gpa_evidence=evidence)], [required]), [])

    def test_layout_and_formatting_are_not_changes(self):
        local = route(audience="local", gpa="3.50")
        moved = route(line=77, heading="Visiting undergrads", evidence="Edited copy.",
                      action=" summer   Program ", deadline="March\n1")
        self.assertEqual(diff_routes([local, route()], [moved, dict(local, gpa="3.5")]), [])

    def test_each_material_field_is_listed_with_original_evidence(self):
        old = route()
        new = route(deadline=None, gpa="3.25", action="Email CV", line=14)
        self.assertEqual(diff_routes([old], [new]), [{
            "kind": "changed", "fields": ["deadline", "gpa", "action"],
            "before": old, "after": new,
        }])

    def test_source_and_audience_boundaries(self):
        for other in (route(lab="Another Lab"), route(audience="local"),
                      route(url="https://example.edu/JOIN")):
            with self.subTest(other=other):
                self.assertEqual(diff_routes([route()], [other]), [
                    {"kind": "added", "fields": [], "before": None, "after": other},
                    {"kind": "removed", "fields": [], "before": route(), "after": None},
                ])

    def test_same_heading_different_methods_reordered(self):
        a, b = route(), route(action="Email CV")
        revised = dict(b, deadline="March 3")
        self.assertEqual(diff_routes([a, b], [revised, a]), [{
            "kind": "changed", "fields": ["deadline"], "before": b, "after": revised,
        }])

    def test_duplicate_count_is_preserved(self):
        a, b = route(), route(line=70)
        self.assertEqual([x["kind"] for x in diff_routes([a, b], [a])], ["removed"])
        self.assertEqual([x["kind"] for x in diff_routes([a], [a, b])], ["added"])

    def test_detect_swapped_conditions_across_headings(self):
        a, b = route(heading="Fall", gpa="3.2"), route(heading="Spring", gpa="3.7")
        changes = diff_routes([a, b], [dict(a, gpa="3.7"), dict(b, gpa="3.2")])
        self.assertEqual([c["fields"] for c in changes], [["gpa"], ["gpa"]])

    def test_ambiguous_pairings_do_not_produce_invented_edits(self):
        before = [route(gpa="3.3"), route(gpa="3.1")]
        after = [route(gpa="3.0"), route(gpa="3.4")]
        self.assertEqual([c["kind"] for c in diff_routes(before, after)],
                         ["added", "added", "removed", "removed"])

    def test_newly_reported_threshold_on_renamed_section(self):
        changes = diff_routes([route()], [route(heading="Visiting students", gpa="3.0")])
        self.assertEqual(changes[0]["fields"], ["gpa"])
