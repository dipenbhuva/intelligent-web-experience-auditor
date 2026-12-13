"""Polite, bounded fetching of public pages.

Rules this module enforces:
- only http(s), and by default only hosts that resolve to public addresses (no SSRF into localhost
  or a private network) — checked on every request, so a redirect cannot sneak past it;
- robots.txt is read first and obeyed for our user agent;
- a hard cap on bytes read per page and on the number of pages.
"""

import asyncio
import ipaddress
import logging
import re
import time
from dataclasses import dataclass
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from web_auditor.config import Settings
from web_auditor.models import Link, PageSnapshot

logger = logging.getLogger(__name__)
_HAS_SCHEME = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*:")

KEPT_HEADERS = (
    "content-type",
    "content-encoding",
    "content-length",
    "cache-control",
    "etag",
    "last-modified",
    "strict-transport-security",
    "x-robots-tag",
    "server",
)
NON_PAGE_SUFFIXES = (
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".zip", ".xml", ".json", ".css", ".js", ".mp4", ".ico",
)  # fmt: skip


class AuditError(Exception):
    """An expected failure with a message that is safe and useful to show the user."""


def normalize_url(raw: str) -> str:
    """Accept 'example.com' as well as full URLs; reject anything that is not http(s)."""
    candidate = raw.strip()
    if not _HAS_SCHEME.match(candidate):  # a "://" later on, inside a query string, is not a scheme
        candidate = f"https://{candidate}"
    parts = urlsplit(candidate)
    if parts.scheme not in ("http", "https") or not parts.hostname or "." not in parts.hostname:
        raise AuditError(f"'{raw}' is not a valid public http(s) address.")
    if parts.username or parts.password:
        raise AuditError("URLs with embedded credentials are not accepted.")
    return urldefrag(candidate).url


async def assert_public_host(host: str) -> None:
    """Raise unless every address `host` resolves to is globally routable."""
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(host, None)
    except OSError as exc:
        raise AuditError(f"Could not resolve host '{host}'.") from exc
    for info in infos:
        address = ipaddress.ip_address(info[4][0])
        if not address.is_global:
            raise AuditError(f"'{host}' resolves to a non-public address; refusing to fetch it.")


@dataclass
class RobotsPolicy:
    parser: RobotFileParser | None  # None = no usable robots.txt, everything allowed
    user_agent: str
    note: str | None = None

    def allows(self, url: str) -> bool:
        return self.parser is None or self.parser.can_fetch(self.user_agent, url)


class SiteFetcher:
    """Owns one HTTP client for the duration of an audit. Use as an async context manager."""

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._settings = settings
        self._client = httpx.AsyncClient(
            transport=transport,
            follow_redirects=True,
            max_redirects=5,
            timeout=settings.fetch_timeout_s,
            headers={"User-Agent": settings.user_agent, "Accept": "text/html,application/xhtml+xml"},
            event_hooks={"request": [self._guard_request]},
        )

    async def __aenter__(self) -> "SiteFetcher":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self._client.aclose()

    async def _guard_request(self, request: httpx.Request) -> None:
        if not self._settings.allow_private_hosts:
            await assert_public_host(request.url.host)

    async def robots(self, url: str) -> RobotsPolicy:
        robots_url = urljoin(url, "/robots.txt")
        agent = self._settings.user_agent
        try:
            response = await self._client.get(robots_url)
        except httpx.HTTPError as exc:
            logger.warning("robots.txt unreachable", extra={"robots_url": robots_url, "error": repr(exc)})
            return RobotsPolicy(None, agent, "robots.txt could not be fetched; proceeded as if no rules exist.")

        parser = RobotFileParser()
        if response.status_code in (401, 403):
            parser.parse(["User-agent: *", "Disallow: /"])  # access-controlled robots.txt means "keep out"
        elif response.status_code == 200:
            parser.parse(response.text.splitlines())
        else:
            return RobotsPolicy(None, agent)
        return RobotsPolicy(parser, agent)

    async def page(self, url: str) -> PageSnapshot:
        """Fetch one HTML page, reading at most `max_html_bytes`."""
        limit = self._settings.max_html_bytes
        started = time.perf_counter()
        try:
            async with self._client.stream("GET", url) as response:
                content_type = response.headers.get("content-type", "")
                if response.status_code >= 400:
                    raise AuditError(f"{url} answered with HTTP {response.status_code}.")
                if "html" not in content_type:
                    media_type = content_type.split(";")[0].strip() or "none"  # drop parameters such as qs=0.001
                    raise AuditError(f"{url} is not an HTML page (content-type: {media_type}).")
                chunks: list[bytes] = []
                size = 0
                async for chunk in response.aiter_bytes():
                    chunks.append(chunk)
                    size += len(chunk)
                    if size > limit:  # one byte past the cap is proof there was more
                        break
                body = b"".join(chunks)[:limit]
                elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
                return PageSnapshot(
                    requested_url=url,
                    url=str(response.url),
                    status_code=response.status_code,
                    elapsed_ms=elapsed_ms,
                    html=body.decode(response.encoding or "utf-8", errors="replace"),
                    html_bytes=len(body),
                    truncated=size > limit,
                    headers={k: response.headers[k] for k in KEPT_HEADERS if k in response.headers},
                )
        except httpx.TimeoutException as exc:
            raise AuditError(f"{url} did not respond within {self._settings.fetch_timeout_s:g}s.") from exc
        except httpx.TooManyRedirects as exc:
            raise AuditError(f"{url} redirected too many times.") from exc
        except httpx.HTTPError as exc:
            raise AuditError(f"Could not fetch {url}: {type(exc).__name__}.") from exc


def pick_internal_pages(links: list[Link], home_url: str, policy: RobotsPolicy, limit: int) -> list[str]:
    """Choose up to `limit` further same-site pages, in document order (navigation tends to come first).

    One pass over the links with a set for de-duplication: O(n).
    """
    if limit <= 0:
        return []
    seen = {_page_key(home_url)}
    chosen: list[str] = []
    for link in links:
        if not link.internal:
            continue
        url = urldefrag(link.href).url
        key = _page_key(url)
        if key in seen or urlsplit(url).path.lower().endswith(NON_PAGE_SUFFIXES):
            continue
        seen.add(key)
        if policy.allows(url):
            chosen.append(url)
            if len(chosen) == limit:
                break
    return chosen


def _page_key(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.netloc.lower()}{parts.path.rstrip('/')}?{parts.query}"
