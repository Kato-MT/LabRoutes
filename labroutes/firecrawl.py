"""Small Firecrawl v2 client. Only live operations require an API key.

See https://docs.firecrawl.dev/features/change-tracking for snapshot semantics.
"""

import ipaddress
import json
import os
import re
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlsplit

_MAX_BODY = 8 * 1024 * 1024
_URL_ERROR = "Use a public HTTP(S) URL without embedded credentials."
_HTTP_HINTS = {
    401: "Check FIRECRAWL_API_KEY.",
    402: "Check your Firecrawl credit balance.",
    403: "Check access to this operation.",
    429: "Rate limit reached. Try again later.",
}


class FirecrawlError(RuntimeError):
    """A live request failed or returned unusable data."""


def validate_url(url: str) -> str:
    """Screen literal hosts and URL syntax without resolving DNS locally."""
    if not isinstance(url, str):
        raise ValueError(_URL_ERROR)
    url = url.strip()
    if re.search(r"[\s\\\x00-\x1f\x7f]", url):
        raise ValueError(_URL_ERROR)
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").encode("idna").decode().lower().rstrip(".")
        port = parts.port
    except ValueError:
        raise ValueError(_URL_ERROR) from None
    if parts.scheme not in ("http", "https") or parts.username is not None or port == 0:
        raise ValueError(_URL_ERROR)
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        labels = host.split(".")
        # A letter-only suffix also excludes alternate numeric IPv4 spellings.
        if (len(labels) < 2 or len(host) > 253 or not labels[-1].isalpha()
                or labels[-1] in {"local", "localhost", "internal", "lan", "home", "invalid"}
                or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", v)
                           for v in labels)):
            raise ValueError(_URL_ERROR)
    else:
        if not address.is_global or address.is_multicast or "%" in host:
            raise ValueError(_URL_ERROR)
    return url.split("#", 1)[0]


def _post(operation: str, payload: dict) -> dict:
    key = os.environ.get("FIRECRAWL_API_KEY", "").strip()
    if not key or not key.isascii() or re.search(r"[^!-~]", key):
        raise FirecrawlError("Set FIRECRAWL_API_KEY in your environment for live requests.")
    # One request to a fixed host. Never follow redirects or replay billable calls.
    conn = HTTPSConnection("api.firecrawl.dev", timeout=75)
    try:
        conn.request("POST", "/v2/" + operation, json.dumps(payload).encode(), {
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
        })
        response = conn.getresponse()
        if response.status != 200:
            hint = _HTTP_HINTS.get(response.status, "Check your request and try again.")
            raise FirecrawlError(f"Firecrawl {operation} returned HTTP {response.status}. {hint}")
        raw = response.read(_MAX_BODY + 1)
        if len(raw) > _MAX_BODY:
            raise FirecrawlError("Firecrawl response too large. Try a narrower request.")
        result = json.loads(raw)
    except (HTTPException, OSError):
        raise FirecrawlError("Could not reach Firecrawl. Check your connection.") from None
    except (ValueError, RecursionError):
        raise FirecrawlError("Firecrawl returned invalid JSON.") from None
    finally:
        conn.close()
    # Do not forward raw error bodies, which can contain request data.
    if (not isinstance(result, dict) or result.get("success") is not True
            or not isinstance(result.get("data"), dict)):
        raise FirecrawlError(f"Firecrawl {operation} did not return usable data.")
    if key in json.dumps(result["data"]):
        raise FirecrawlError("Firecrawl response contained credentials. Output suppressed.")
    return result["data"]


def scrape(url: str, *, tag: str | None = None) -> dict:
    """Fetch Markdown. A tag opts into persistent team-scoped page comparisons."""
    url = validate_url(url)
    payload = {"url": url, "formats": ["markdown"], "onlyMainContent": True}
    if tag is not None:
        if not tag.strip():
            raise ValueError("Supply a nonempty tracking tag.")
        payload["formats"].append({"type": "changeTracking", "tag": tag.strip()})
        payload["maxAge"] = 0
    data = _post("scrape", payload)
    tracking = data.get("changeTracking")
    status = tracking.get("changeStatus") if isinstance(tracking, dict) else None
    if status == "removed":
        raise FirecrawlError("Firecrawl reports that this page was removed. Verify the source.")
    if status not in ("new", "same", "changed"):
        status = None
    metadata = data.get("metadata")
    code = metadata.get("statusCode") if isinstance(metadata, dict) else None
    if isinstance(code, int) and code >= 400:
        raise FirecrawlError(f"Source page returned HTTP {code}. Verify the source.")
    markdown = data.get("markdown")
    if not isinstance(markdown, str) or not markdown.strip():
        raise FirecrawlError("No readable Markdown. Check the page or try another URL.")
    return {"markdown": markdown, "url": url, "change_status": status}


def search(query: str, *, limit: int = 5) -> list[dict]:
    """Return candidate links in provider order without automatically scraping."""
    if not 1 <= len(query.strip()) <= 500:
        raise ValueError("Search queries must contain 1 to 500 characters.")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Search limit must be an integer from 1 to 100.")
    data = _post("search", {
        "query": query.strip(), "limit": limit, "sources": [{"type": "web"}],
    })
    if not isinstance(data.get("web"), list):
        raise FirecrawlError("Expected web results from Firecrawl Search.")
    results = []
    seen = set()
    for item in data["web"]:
        if not isinstance(item, dict):
            continue
        try:
            url = validate_url(item.get("url"))
        except ValueError:
            continue
        if url in seen:
            continue
        seen.add(url)
        title, desc = item.get("title"), item.get("description")
        results.append({
            "url": url,
            "title": title.strip() if isinstance(title, str) and title.strip() else url,
            "description": desc.strip() if isinstance(desc, str) else "",
        })
        if len(results) == limit:
            break
    return results
