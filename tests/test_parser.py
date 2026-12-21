"""Offline examples focused on mistakes a single page-wide extraction can make."""

import unittest

from labroutes.parser import parse_routes


def parse(markdown, institution="Georgia Tech"):
    return parse_routes(
        markdown, lab="Robotics", url="https://example.edu/join", institution=institution
    )


class AudienceTests(unittest.TestCase):
    def test_local_requirements_do_not_reject_visitors(self):
        local, outside = parse(
            "# Join us\n\n"
            "**Undergraduate research (Georgia Tech students)**\n"
            "- Hold a 3.5 GPA or better\n- Send your CV.\n"
            "**Undergraduate researcher (student at another university)**\n"
            "Apply to the [SURE program](https://example.edu/v1).\n"
            "**Master’s students:** Application deadline is Feb 2, 2024."
        )
        self.assertEqual((local["audience"], local["gpa"], local["action"]),
                         ("local", "3.5", "Send CV"))
        self.assertEqual(local["gpa_evidence"], "Hold a 3.5 GPA or better")
        self.assertEqual(outside, {
            "lab": "Robotics", "url": "https://example.edu/join",
            "audience": "external", "line": 6,
            "heading": "Undergraduate researcher (student at another university)",
            "action": "SURE", "evidence": "Apply to the SURE program.",
            "gpa": None, "deadline": None,
            "gpa_evidence": None, "deadline_evidence": None,
        })

    def test_negative_affiliation_takes_precedence(self):
        visitor, local = parse(
            "**Undergraduate Students (not at Georgia Tech)**: Apply through SURE.\n"
            "**Undergraduate Students (at Georgia Tech):** Join VIP. Attach your CV."
        )
        self.assertEqual((visitor["audience"], visitor["action"]), ("external", "SURE"))
        self.assertEqual((local["audience"], local["action"]), ("local", "VIP"))

    def test_no_assumptions_about_host_from_institution_mention_in_body(self):
        negative, = parse("## Undergraduates not currently enrolled at Georgia Tech\nApply here.")
        self.assertEqual(negative["audience"], "external")
        row, = parse("### Undergraduates\nOur school is Georgia Tech. Email the lab.")
        self.assertEqual(row["audience"], "unspecified")
        self.assertEqual(row["evidence"], "Email the lab.")

    def test_headings_for_visitor_and_campus_forms(self):
        rows = parse("## Berkeley Undergraduate Students\nPlease fill out this application.\n"
                     "## Visiting Undergraduate Students\nApply online.", "Berkeley")
        self.assertEqual([r["audience"] for r in rows], ["local", "external"])
        self.assertTrue(all(r["action"] == "Apply online" for r in rows))

    def test_unrelated_headings_and_quoted_instructions(self):
        self.assertFalse(parse(
            "# Graduate Students\nUndergraduates may contact a PhD student.\n"
            "**High School Students:** Apply online.\n"
            "~~~markdown\n## Undergraduates\nApply now!\n~~~\n"
            "> ## Visiting Undergraduates\n> Email us.\n"
            "## How to apply\nApplication form"
        ))

    def test_child_groups_get_independent_requirements(self):
        visitor, local = parse(
            "## Undergraduates\nRead the section for your school.\n"
            "### Other institutions\n#### Eligibility\nGPA: 3.15\n"
            "#### How to apply\nApply by March 15.\n"
            "### Georgia Tech students\nApply by April 3.\n"
            "## Graduate students\nGPA: 3.9\n"
        )
        self.assertEqual((visitor["audience"], visitor["gpa"], visitor["deadline"]),
                         ("external", "3.15", "March 15"))
        self.assertEqual((local["audience"], local["gpa"], local["deadline"]),
                         ("local", None, "April 3"))

    def test_campus_and_visitors_together_require_review(self):
        row, = parse("## Georgia Tech and visiting undergraduates\nSee the FAQ.")
        self.assertEqual(row["audience"], "unspecified")
        self.assertEqual(row["action"], "Review source")


class FactTests(unittest.TestCase):
    def test_term_start_is_not_a_deadline(self):
        row, = parse("Undergraduates\n---\nProgram begins July 7, 2027. No GPA listed.")
        self.assertIsNone(row["deadline"])
        self.assertIsNone(row["gpa"])
        self.assertIsNone(row["deadline_evidence"])
        self.assertIsNone(row["gpa_evidence"])

    def test_date_excerpt_preserves_time_zone_and_full_month(self):
        phrase = "Application deadline is 11:59 p.m. (EST) February 15, 2027."
        row, = parse(f"## Undergraduates\n{phrase}\nApply now!")
        self.assertEqual(row["deadline_evidence"], phrase)
        self.assertEqual(row["evidence"], "Apply now!")

    def test_independent_gpa_and_deadline_evidence(self):
        row, = parse("## Undergraduates\nMinimum GPA: 3.0. Apply by May 5.\nSend your CV.")
        self.assertEqual(row["gpa_evidence"], "Minimum GPA: 3.0.")
        self.assertEqual(row["deadline_evidence"], "Apply by May 5.")
        row, = parse("## Undergraduates\n**Minimum GPA:** 3.0.\n**Deadline:** May 5.")
        self.assertEqual((row["gpa"], row["deadline"]), ("3.0", "May 5"))

    def test_multiple_dates_and_gpas_require_review(self):
        row, = parse("## Undergraduates\nFall deadline: 2027-08-01. 3.2 GPA.\n"
                     "Spring deadline: 2027-01-01. 3.6 GPA.")
        self.assertIsNone(row["deadline"])
        self.assertIsNone(row["gpa"])

    def test_explicit_deadline_formats(self):
        for label, date in [
            ("Application deadline is 11:59 p.m. (EST) ", "February 15, 2027"),
            ("Apply by ", "2027-01-30"),
            ("**Deadline:** ", "5/15/2027"),
            ("Applications close on ", "Sept. 7th, 2027"),
        ]:
            with self.subTest(date=date):
                row, = parse(f"## Undergrads\n{label}{date}.\nApply on NSF ETAP.")
                self.assertEqual(row["deadline"], date)
                self.assertEqual(row["action"], "NSF ETAP")

    def test_url_text_does_not_select_a_program(self):
        row, = parse("## Undergraduates\n[Read more](https://example.edu/VIP/2027)")
        self.assertEqual((row["action"], row["evidence"]), ("Review source", "Read more"))

    def test_closed_application_overrides_old_instructions(self):
        row, = parse("## Undergraduate students\nApply through SURE.\nApplications are closed.")
        self.assertEqual(row["action"], "Review source")
        self.assertEqual(row["evidence"], "Applications are closed.")

    def test_several_named_programs_never_arbitrarily_choose_one(self):
        row, = parse("## Undergraduates\nEither VIP or SURE may be appropriate.")
        self.assertEqual(row["action"], "Review source")

    def test_overlong_lines_keep_the_relevant_excerpt(self):
        row, = parse("## Undergraduates\n" + "text " * 60 + "send your CV.")
        self.assertLessEqual(len(row["evidence"].split()), 24)
        self.assertIn("send your CV.", row["evidence"])


if __name__ == "__main__":
    unittest.main()
