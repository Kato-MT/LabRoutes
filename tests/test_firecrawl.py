"""Offline contract tests for the v2 HTTP boundary."""

import json
import os
import unittest
from unittest.mock import patch

from labroutes.firecrawl import FirecrawlError, scrape, search, validate_url

PAGE = "https://lab.example.edu/apply"
FAKE_KEY = "offline-fixture-key"


class URLTests(unittest.TestCase):
    def test_preserve_query_remove_anchor(self):
        self.assertEqual(validate_url(" " + PAGE + "?year=2027#top "), PAGE + "?year=2027")

    def test_invalid_targets(self):
        for url in (
            "file:///tmp/data", "ftp://lab.example.edu", "http://localhost",
            "http://printer.local", "https://name:pass@lab.example.edu", "http://[::1]",
            "https://127.0.0.1", "https://127.1", "https://10.0.2.1", "https://lab",
            "http://192.168.1.4", "http://lab.example.edu:99999", PAGE + "\nother",
            "https://", "http://[", "http://lab.example.edu\\foo", None,
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_url(url)


class ClientTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"FIRECRAWL_API_KEY": FAKE_KEY})
        env.start()
        self.addCleanup(env.stop)
        network = patch("labroutes.firecrawl.HTTPSConnection")
        self.connect = network.start()
        self.addCleanup(network.stop)
        self.conn = self.connect.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200

    def success(self, data):
        self.response.read.return_value = json.dumps({"success": True, "data": data}).encode()

    def payload(self, endpoint):
        self.connect.assert_called_once_with("api.firecrawl.dev", timeout=75)
        method, path, body, headers = self.conn.request.call_args.args
        self.assertEqual((method, path), ("POST", "/v2/" + endpoint))
        self.assertEqual(headers["Authorization"], "Bearer " + FAKE_KEY)
        self.assertNotIn(FAKE_KEY.encode(), body)
        self.conn.close.assert_called_once()
        return json.loads(body)

    def test_plain_scrape_does_not_track(self):
        self.success({"markdown": "# Lab"})
        self.assertEqual(scrape(PAGE), {"markdown": "# Lab", "url": PAGE, "change_status": None})
        self.assertEqual(self.payload("scrape")["formats"], ["markdown"])

    def test_tracking_requires_markdown_and_persistent_tag(self):
        self.success({"markdown": "Page", "changeTracking": {"changeStatus": "changed"}})
        self.assertEqual(scrape(PAGE, tag="weekly")["change_status"], "changed")
        body = self.payload("scrape")
        self.assertEqual(body["formats"], ["markdown", {"type": "changeTracking", "tag": "weekly"}])
        self.assertEqual(body["maxAge"], 0)

    def test_reject_unusable_pages(self):
        for data in (
            {}, {"markdown": " "}, {"markdown": FAKE_KEY},
            {"markdown": "Gone", "metadata": {"statusCode": 404}},
            {"markdown": "Gone", "changeTracking": {"changeStatus": "removed"}},
        ):
            self.success(data)
            with self.subTest(data=data), self.assertRaises(FirecrawlError) as caught:
                scrape(PAGE, tag="check")
            self.assertNotIn(FAKE_KEY, str(caught.exception))

    def test_search_limits_and_deduplicates_web_results(self):
        self.success({"web": [
            None, {"url": "ftp://localhost"}, {"url": PAGE, "title": "Lab"},
            {"url": PAGE + "#about"}, {"url": PAGE + "/next"}, {"url": PAGE + "/last"},
        ]})
        self.assertEqual(search("robotics", limit=2), [
            {"url": PAGE, "title": "Lab", "description": ""},
            {"url": PAGE + "/next", "title": PAGE + "/next", "description": ""},
        ])
        self.assertEqual(self.payload("search"), {
            "query": "robotics", "limit": 2, "sources": [{"type": "web"}],
        })

    def test_empty_results_differ_from_bad_response(self):
        self.success({"web": []})
        self.assertEqual(search("lab"), [])
        self.success({"news": []})
        with self.assertRaises(FirecrawlError):
            search("lab")

    def test_validation_precedes_api_use(self):
        for query, limit in [(" ", 1), ("lab", 0), ("lab", 101), ("x" * 501, 1)]:
            with self.assertRaises(ValueError):
                search(query, limit=limit)
        with self.assertRaises(ValueError):
            scrape(PAGE, tag=" ")
        del os.environ["FIRECRAWL_API_KEY"]
        with self.assertRaisesRegex(FirecrawlError, "FIRECRAWL_API_KEY"):
            scrape(PAGE)
        self.connect.assert_not_called()

    def test_do_not_retry_or_forward_errors(self):
        for status in (302, 401, 402, 429, 503):
            self.response.status = status
            with self.subTest(status=status), self.assertRaisesRegex(FirecrawlError, str(status)):
                scrape(PAGE)
        self.assertEqual(self.conn.request.call_count, 5)
        self.response.read.assert_not_called()

    def test_malformed_json_and_service_errors(self):
        for response in (b"invalid", b"null", b'{"success":false,"error":"private"}'):
            self.response.read.return_value = response
            with self.assertRaises(FirecrawlError) as caught:
                scrape(PAGE)
            self.assertNotIn("private", str(caught.exception))

    def test_no_network_error_body_leak(self):
        self.conn.request.side_effect = TimeoutError(FAKE_KEY)
        with self.assertRaises(FirecrawlError) as caught:
            scrape(PAGE)
        self.assertNotIn(FAKE_KEY, str(caught.exception))
        self.conn.close.assert_called_once()
