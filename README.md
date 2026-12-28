# LabRoutes

**Can I apply if I don’t go there?** Find undergraduate research opportunities and see who each instruction is for, with the passage that supports it.

[**Try the explorer ↗**](https://kato-mt.github.io/LabRoutes/) · [One-page field guide](docs/LabRoutes_Field_Guide.pdf) · [23-minute workshop](WORKSHOP.md) · [Live discovery](#live-discovery) · [Run the tests](#verification)

At Georgia Southern I wanted to find research opportunities at other universities. A single GPA filter can quietly hide a real lead. Look at [Georgia Tech’s ARM Lab](https://armlab.gatech.edu/opportunities/). One page gives two groups different instructions.

| Student | What the section says | Next step |
| --- | --- | --- |
| Georgia Tech undergraduate | 3.5 GPA minimum, plus mentoring and time requirements | Check all campus requirements before sending a CV |
| Visiting undergraduate | The section points to summer programs such as SURE | Keep the lead and check the program’s own criteria |

Try switching the two student groups in the explorer. The GPA disappears for a visitor because the visitor section doesn’t state one. **Unknown is a reason to check, never a decision about eligibility.**

## Try it in a minute

- **Browser** · [Open the demo](https://kato-mt.github.io/LabRoutes/), choose a lab, switch student groups, and compare the source passages. Try **Add a lab → Use a sample → Preview routes**, then paste your own public page text or Firecrawl Markdown. Save a shortlist and export it as JSON. No sign-in or key is needed.
- **Terminal** · Python 3.10 or newer, standard library only. Run from the checkout. Use `python3` or `py` if needed.

```sh
git clone https://github.com/Kato-MT/LabRoutes.git
cd LabRoutes
python -m labroutes demo --audience external
```

## Live discovery

Use [Firecrawl](https://docs.firecrawl.dev/) from the CLI. Put a key in the local environment variable `FIRECRAWL_API_KEY` using your usual secret manager. Do not paste it into the website, command arguments or source files. Search and Scrape consume credits. Check [current pricing](https://www.firecrawl.dev/pricing) before running them.

**1. Find candidate pages.** Search returns links for inspection. It does not automatically scan the results.

```sh
python -m labroutes search "site:edu robotics visiting undergraduate students join lab" --limit 5
```

**2. Scan a public page you can access.** Use the host school’s name as it appears in the headings. Firecrawl Scrape returns Markdown. LabRoutes separates undergraduate sections, extracts methods, GPA mentions and deadlines, and saves evidence with the source URL and heading line. With `--out`, all routes are saved even if the terminal is filtered.

```sh
python -m labroutes scan https://armlab.gatech.edu/opportunities/ --lab "ARM Lab" --institution "Georgia Tech" --tag arm --out first.snapshot.json
```

In the explorer, use **Add a lab → Import JSON** to view the snapshot. For a saved Markdown file, replace `scan URL` with `parse page.md --url URL` and omit `--tag` to work entirely offline.

**3. Check again later.** Reuse the URL, lab name and tag with a new output path. The optional tag requests a fresh capture and opts into [Firecrawl Change Tracking](https://docs.firecrawl.dev/features/change-tracking) for your team. Omit it if you do not want tracking. Nothing runs in the background.

```sh
python -m labroutes scan https://armlab.gatech.edu/opportunities/ --lab "ARM Lab" --institution "Georgia Tech" --tag arm --out next.snapshot.json
python -m labroutes diff first.snapshot.json next.snapshot.json
```

Firecrawl reports page changes. The local diff separately checks each student group's application method, GPA and deadline. It also flags a change between clearly preferred and required GPA wording when the number stays the same. It ignores ordering and unrelated text edits. Ambiguous phrasing or missing evidence can hide a rule change, so compare the source passages too. A missing route could mean a layout change. Check the original before assuming a program closed.

### Reproduce a deadline change without a key

The [workshop](WORKSHOP.md) includes two fictional snapshots. The sections switch order and only the visiting deadline moves.

```sh
python -m labroutes parse examples/before.md --url https://example.org/robotics --lab "Sample Robotics Lab" --institution "State University" --out before.json
python -m labroutes parse examples/after.md --url https://example.org/robotics --lab "Sample Robotics Lab" --institution "State University" --out after.json
python -m labroutes diff before.json after.json
```

One visitor deadline should change from January 15 to February 1, 2027. The campus GPA stays at 3.5. Choose unused output filenames on later runs. Use `--json` on any command for structured output.

## Data and limits

The [eight example routes](docs/catalog.json) are a dated teaching set. They are **not a live list of openings**. On December 21, 2026, I used Firecrawl to examine [ARM](https://armlab.gatech.edu/opportunities/) and [EPIC](https://www.epic.gatech.edu/get-involved/). The remaining examples come from [Berkeley](https://hybrid-robotics.berkeley.edu/join-us/), [Princeton](https://ssr.princeton.edu/people/join-us), and [Clarkson](https://www.clarkson.edu/academics/research/research-experience-undergraduate-students/sdip-research-experiences-undergraduates-reu).

- [Source fixtures](examples/sources.json) use brief excerpts, normalized headings and editorial notes. Example line numbers refer to those fixtures. Live line numbers refer to the returned Markdown. Check the linked source for context.
- The [Python parser](labroutes/parser.py) recognizes English Markdown headings, bold labels and short standalone labels. It can withhold a GPA, deadline or instruction when a sentence names the other group. It also checks for common CV waivers. Mixed audiences, aliases and unusual layouts can still cause mistakes. A missing section cannot rule you out. Check the original wording, especially when a GPA might be a preference.
- The [browser preview](docs/preview.js) is a lightweight local implementation. It supports pasted text with recognizable headings. The parsers share regression examples, but may differ on unseen pages. The hosted explorer only fetches the bundled catalog. It never sends your inputs to Firecrawl. The URL option generates a terminal command.
- Saved example IDs use local browser storage. Imported and pasted data stays in the tab until reload unless you export it. Treat exported snapshots as private. Live CLI requests send queries or public URLs to Firecrawl. Never scan private links or upload application records.

## Full-page check

A short excerpt can hide a parsing mistake. In the first full-page pass, a series of headings separated Clarkson’s deadline from the program title. Both parsers now preserve the surrounding undergraduate context across program detail headings and stop at a different student group.

On December 21, 2026, I checked the full Markdown returned by Firecrawl Scrape for the five sources above. The Python parser matched all eight reference routes on audience, method, GPA and deadline. It also returned **one extra section** for manual review. Princeton has separate paragraphs for current positions and how to apply. The explorer shows the application route. These are development examples used to refine the rules. The check measures retention on these pages only.

| Source | Reference routes matched | Other sections to review |
| --- | ---: | ---: |
| ARM Lab | 2 / 2 | 0 |
| EPIC Lab | 2 / 2 | 0 |
| Hybrid Robotics | 2 / 2 | 0 |
| Nagpal Lab | 1 / 1 | 1 |
| SDIP REU | 1 / 1 | 0 |

To repeat the check locally, put your own Firecrawl Markdown files in `snapshots/` as `1.md` through `5.md` in table order. Run `python tools/check_sources.py --directory snapshots`. Alternatively, `python tools/check_sources.py --live` requests all five pages from Firecrawl and uses credits. New results can differ. The [comparison script](tools/check_sources.py) reports extra sections separately and exits with a nonzero status for a missing or changed reference.

## Verification

```sh
python -m unittest discover -s tests -v
node --test tests/preview.test.js
python tools/build_catalog.py
git diff --exit-code -- docs/catalog.json
python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Open [localhost](http://127.0.0.1:8000/) for the local explorer. Use Node 20+ for JavaScript tests. Tests include mocked API responses and hand-checked fixtures. The small example set checks for regressions and cannot measure accuracy across university websites.

The optional [browser check](tools/check_explorer.py) runs against a local server at desktop and mobile widths. With Playwright and Chrome installed, run `python tools/check_explorer.py`. It checks audience switching, search, persistence, exports, input validation, and the JSON round trip.

Contributions are welcome. A useful parser change starts with a small, anonymized example and a failing test showing which instruction crossed an audience boundary.

Built by [Kato Thompkins](https://github.com/Kato-MT) with AI assistance. Independent student project. [MIT license](LICENSE) for original code. Third-party excerpts belong to their respective sources.
