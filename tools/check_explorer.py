"""Exercise only the local explorer in an isolated Chromium browser.

Install Playwright for this optional check. Uses Chrome if available, or the
Chromium installed by 'python -m playwright install chromium'.
"""

import json
import shutil
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"


def exercise(browser, base, width):
    page = browser.new_page(viewport={"width": width, "height": 860})
    errors, outgoing = [], []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("request", lambda req: outgoing.append(req.url))
    page.set_default_timeout(5000)
    page.goto(base)
    get = page.locator
    expect(get("#list .labcard")).to_have_count(5)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    expect(get("#detail .metadata")).not_to_contain_text("3.5")
    get(".route.local").click()
    expect(get("#detail .metadata")).to_contain_text("3.5")
    get('[data-filter="external"]').click()
    expect(get(".labcard")).to_have_count(3)
    expect(get("#detail .metadata")).not_to_contain_text("3.5")
    get("#query").fill("berkeley")
    expect(get(".labcard")).to_have_count(1)
    expect(get("#detail h2")).to_have_text("Hybrid Robotics")
    get("#query").fill("No such lab")
    expect(get("#detail")).to_contain_text("No labs found")
    get("#reset").click()
    get("#saveLab").click()
    page.reload()
    expect(get("#saveCount")).to_have_text("1")
    get("#saved").click()
    expect(get(".labcard")).to_have_count(1)
    with page.expect_download() as download:
        get("#export").click()
    saved = json.loads(download.value.path().read_text(encoding="utf-8"))
    assert len(saved["routes"]) == 2
    get("#saveLab").click()
    get("#add").click()
    get("#example").click()
    get("#parse").click()
    expect(get("#detail")).to_contain_text("February 1, 2027")
    get(".route.local").click()
    expect(get("#detail .metadata")).to_contain_text("3.5")
    get(".textlink").click()
    get("#generate").click()
    expect(get("#command")).to_contain_text("python -m labroutes scan")
    get('[data-mode="file"]').click()
    get("#file").set_input_files({"name": "example.json", "mimeType": "application/json",
                                  "buffer": json.dumps(saved).encode()})
    get("#import").click()
    expect(get("#detail")).to_contain_text("Imported snapshot")
    # A campus exception and a waived CV must not become visitor instructions.
    get("#add").click()
    get("#example").click()
    get("#markdown").fill(
        "Visiting undergraduate students:\n"
        "The 3.5 GPA minimum applies only to State University students. "
        "The campus deadline is January 15, 2027. "
        "You do not need to send a CV. Apply online."
    )
    get("#parse").click()
    expect(get("#detail .route.external")).to_contain_text("Apply online")
    expect(get("#detail dd.unknown")).to_have_text(["Unknown for this group"] * 2)
    expect(get("#detail .sourcebox")).to_contain_text("Apply online.")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert get("#detail dd").evaluate_all(
        "nodes => nodes.every(node => node.scrollWidth <= node.clientWidth + 1)"
    )
    get("#add").click()
    get("#example").click()
    get("#url").fill("data:text/plain,invalid")
    get("#parse").click()
    expect(get("#feedback")).to_contain_text("public HTTP")
    page.keyboard.press("Escape")
    assert not errors, errors
    assert all(url.startswith(base) for url in outgoing), outgoing
    page.close()
    print(f"Explorer checks passed at {width}px")


def main():
    handler = partial(SimpleHTTPRequestHandler, directory=str(DOCS))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as httpd:
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=shutil.which("google-chrome"))
                for width in (1280, 390):
                    exercise(browser, f"http://127.0.0.1:{httpd.server_port}/", width)
                browser.close()
        finally:
            httpd.shutdown()


if __name__ == "__main__":
    main()
