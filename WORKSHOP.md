# Would a GPA filter hide your research opportunity?

**23 minutes · Python 3.10+ · No extra packages, account, or API key needed offline**

Imagine you attend a different university and have a 3.2 GPA. A robotics lab lists a 3.5 minimum. Should your search tool hide the lab?

Start in the repository root with a text editor and a terminal. Use `python3` in place of `python` if needed. Work in pairs if possible. One person reads the source, the other checks the extraction.

## 0–4 min · Find the rule’s audience

Run both views and find ARM Lab in each.

```sh
python -m labroutes demo --audience local
python -m labroutes demo --audience external
```

In the [ARM Lab instructions](https://armlab.gatech.edu/opportunities/), the 3.5 minimum appears under Georgia Tech students. The separate section for students at other universities points to summer programs including SURE. See the short teaching excerpts in [sources.json](examples/sources.json).

**Keep the lead.** An unknown visitor GPA means you need to check the summer program’s requirements. A student with a 3.2 has neither been ruled out nor confirmed eligible by this page.

## 4–9 min · Catch a change hidden by a reorder

Open [before.md](examples/before.md) and [after.md](examples/after.md). These pages are fictional. Predict whose deadline moved, then run the following commands once.

```sh
python -m labroutes parse examples/before.md --url https://example.org/robotics --lab "Sample Robotics Lab" --institution "State University" --out before.json
python -m labroutes parse examples/after.md --url https://example.org/robotics --lab "Sample Robotics Lab" --institution "State University" --out after.json
python -m labroutes diff before.json after.json
```

Expect one changed route. The visitor deadline moved from January 15 to February 1, 2027. The local GPA stayed at 3.5. A comparison by line number could confuse the two audiences. Each saved snapshot includes both groups. Choose fresh output filenames if you repeat the exercise.

## 9–15 min · Add a lab from saved Markdown

Create a folder named `snapshots` in the repository root. Save a public lab’s undergraduate instructions as `snapshots/lab.md`. Keep headings, their order, and the wording intact. For an offline trial, use this fictional page.

```markdown
## Oak University undergraduates
Email your CV. Minimum GPA: 3.8.

## Visiting undergraduates
Apply online. Deadline: March 2, 2027.
```

Replace the example URL, lab, and institution with your own when using a real page. The institution is the university **hosting the lab**. The URL identifies the source in your results. The `parse` command reads only the local file.

```sh
python -m labroutes parse snapshots/lab.md --url https://example.org/oak --lab "Oak Lab" --institution "Oak University"
```

Check the heading and line number against your file. Which sentence supports the action? If the audience is unspecified or the parser finds no sections, inspect the original page. An unfamiliar layout can hide a valid route.

## 15–21 min · Write a test that catches a false exclusion

Save the following as `test_visitor.py` in the repository root. The test changes just one fact. Before running it, decide which output should change.

```python
import unittest

from labroutes.parser import parse_routes


class VisitorTest(unittest.TestCase):
    def test_campus_gpa_stays_on_campus(self):
        for minimum in ("3.1", "3.8"):
            with self.subTest(minimum=minimum):
                page = (
                    "## Oak University undergraduates\n"
                    f"Minimum GPA: {minimum}.\n"
                    "## Visiting undergraduates\n"
                    "Apply online. Deadline: March 2, 2027.\n"
                )
                rows = parse_routes(page, lab="Oak Lab", institution="Oak University",
                                    url="https://example.org/oak")
                self.assertCountEqual([r["audience"] for r in rows], ["local", "external"])
                by_group = {r["audience"]: r for r in rows}
                self.assertEqual(by_group["local"]["gpa"], minimum)
                self.assertIsNone(by_group["external"]["gpa"])
                self.assertEqual(by_group["external"]["deadline"], "March 2, 2027")
```

```sh
python -m unittest -v test_visitor
```

Try breaking the assumption. In the test page, replace `Apply online.` with `Apply online. Minimum GPA: 3.0.`. The previous assertion should now fail. Replace the visitor GPA assertion with `self.assertEqual(by_group["external"]["gpa"], "3.0")` and rerun. It should pass again.

## 21–23 min · Explain the result

Show a partner one route, the supporting passage, and one question the source leaves unanswered. Explain what a student might lose if a search engine assigned one GPA to an entire page.

## Optional live extension

Firecrawl Search and Scrape use credits. Check your plan before running them. Set `FIRECRAWL_API_KEY` privately in your environment. Keep keys, personal details, and private URLs out of your queries, commands, and Git commits. Only scan public pages you have permission to access.

```sh
python -m labroutes search "site:edu robotics visiting undergraduate students" --limit 3
python -m labroutes scan https://armlab.gatech.edu/opportunities/ --lab "ARM Lab" --institution "Georgia Tech" --tag workshop-arm --out arm-first.snapshot.json
```

The tag opts into [Firecrawl Change Tracking](https://docs.firecrawl.dev/features/change-tracking). Run the scan again later with the same tag and URL, saving to `arm-next.snapshot.json`. Compare the snapshots with `python -m labroutes diff arm-first.snapshot.json arm-next.snapshot.json`. A page can change while the extracted routes stay the same. Confirm the latest details with the lab before applying.
