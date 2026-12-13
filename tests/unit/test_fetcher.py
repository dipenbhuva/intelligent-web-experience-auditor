import httpx
import pytest

from tests.conftest import ORIGIN, PAGE_HEADERS, site_handler
from web_auditor.fetcher import AuditError, SiteFetcher, assert_public_host, normalize_url, pick_internal_pages
from web_auditor.models import Link


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("example.com", "https://example.com"), (" https://Example.com/a#frag ", "https://Example.com/a"),
     ("http://example.com/x?y=1", "http://example.com/x?y=1"),
     ("example.com/?next=https://a.example.org/x", "https://example.com/?next=https://a.example.org/x")],
)  # fmt: skip
def test_normalize_url_accepts(raw, expected):
    assert normalize_url(raw) == expected


@pytest.mark.parametrize("raw", ["ftp://example.com", "javascript:alert(1)", "localhost", "https://", "",
                                 "https://user:pw@example.com", "file:///etc/passwd"])  # fmt: skip
def test_normalize_url_rejects(raw):
    with pytest.raises(AuditError):
        normalize_url(raw)


@pytest.mark.parametrize("host", ["127.0.0.1", "10.0.0.8", "192.168.1.1", "169.254.169.254", "::1", "0.0.0.0"])
async def test_private_and_loopback_addresses_are_refused(host):
    with pytest.raises(AuditError, match="non-public"):
        await assert_public_host(host)


async def test_public_address_is_allowed():
    await assert_public_host("93.184.216.34")  # literal IP: no DNS lookup involved


async def test_guard_runs_on_every_request_including_redirect_targets(settings):
    guarded = settings.model_copy(update={"allow_private_hosts": False})

    def redirect_to_metadata(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "http://169.254.169.254/latest/meta-data"})

    async with SiteFetcher(guarded, httpx.MockTransport(redirect_to_metadata)) as fetcher:
        with pytest.raises(AuditError, match="non-public"):
            await fetcher.page("http://93.184.216.34/")


async def test_fetches_page_and_keeps_useful_headers(settings, site_transport):
    async with SiteFetcher(settings, site_transport) as fetcher:
        snapshot = await fetcher.page(f"{ORIGIN}/")
    assert snapshot.status_code == 200 and "<title>Northwind</title>" in snapshot.html
    assert PAGE_HEADERS.items() <= snapshot.headers.items()
    assert "server" not in snapshot.headers  # only headers the checks use are kept
    assert snapshot.html_bytes == len(snapshot.html.encode()) and not snapshot.truncated


async def test_robots_rules_are_obeyed(settings, site_transport):
    async with SiteFetcher(settings, site_transport) as fetcher:
        policy = await fetcher.robots(f"{ORIGIN}/")
    assert policy.allows(f"{ORIGIN}/about")
    assert not policy.allows(f"{ORIGIN}/private/staff")


@pytest.mark.parametrize(("status", "allowed"), [(403, False), (401, False), (404, True), (500, True)])
async def test_robots_status_codes(settings, status, allowed):
    transport = httpx.MockTransport(lambda request: httpx.Response(status))
    async with SiteFetcher(settings, transport) as fetcher:
        policy = await fetcher.robots(f"{ORIGIN}/")
    assert policy.allows(f"{ORIGIN}/") is allowed


async def test_unreachable_robots_is_noted_not_fatal(settings):
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    async with SiteFetcher(settings, httpx.MockTransport(refuse)) as fetcher:
        policy = await fetcher.robots(f"{ORIGIN}/")
    assert policy.allows(f"{ORIGIN}/") and "could not be fetched" in policy.note


@pytest.mark.parametrize(
    ("response", "message"),
    [(httpx.Response(500, headers={"content-type": "text/html"}), "HTTP 500"),
     (httpx.Response(200, headers={"content-type": "application/pdf; qs=0.001"}, content=b"%PDF"),
      r"not an HTML page \(content-type: application/pdf\)")],
)  # fmt: skip
async def test_unusable_responses_become_audit_errors(settings, response, message):
    async with SiteFetcher(settings, httpx.MockTransport(lambda request: response)) as fetcher:
        with pytest.raises(AuditError, match=message):
            await fetcher.page(f"{ORIGIN}/")


async def test_timeouts_become_audit_errors(settings):
    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow")

    async with SiteFetcher(settings, httpx.MockTransport(slow)) as fetcher:
        with pytest.raises(AuditError, match="did not respond"):
            await fetcher.page(f"{ORIGIN}/")


async def test_oversized_pages_are_truncated(settings):
    capped = settings.model_copy(update={"max_html_bytes": 100})
    transport = httpx.MockTransport(lambda r: httpx.Response(200, headers=PAGE_HEADERS, text="<p>" + "x" * 5000))
    async with SiteFetcher(capped, transport) as fetcher:
        snapshot = await fetcher.page(f"{ORIGIN}/")
    assert snapshot.truncated and snapshot.html_bytes == 100


async def test_a_page_of_exactly_the_limit_is_not_called_truncated(settings):
    capped = settings.model_copy(update={"max_html_bytes": 100})
    transport = httpx.MockTransport(lambda r: httpx.Response(200, headers=PAGE_HEADERS, content=b"x" * 100))
    async with SiteFetcher(capped, transport) as fetcher:
        snapshot = await fetcher.page(f"{ORIGIN}/")
    assert not snapshot.truncated and snapshot.html_bytes == 100


async def test_pick_internal_pages(settings, site_transport, home_page):
    async with SiteFetcher(settings, site_transport) as fetcher:
        policy = await fetcher.robots(f"{ORIGIN}/")
    links = home_page.facts.links
    # Home itself, the duplicate /about#team, the PDF, the robots-disallowed page and external links are skipped.
    assert pick_internal_pages(links, f"{ORIGIN}/", policy, 5) == [
        f"{ORIGIN}/about", f"{ORIGIN}/subscribe", f"{ORIGIN}/contact"]  # fmt: skip
    assert pick_internal_pages(links, f"{ORIGIN}/", policy, 1) == [f"{ORIGIN}/about"]
    assert pick_internal_pages(links, f"{ORIGIN}/", policy, 0) == []


def test_pick_internal_pages_treats_trailing_slash_as_same_page(settings):
    from web_auditor.fetcher import RobotsPolicy

    links = [Link(href=f"{ORIGIN}/a/", text="", internal=True), Link(href=f"{ORIGIN}/a", text="", internal=True)]
    assert pick_internal_pages(links, f"{ORIGIN}/", RobotsPolicy(None, "ua"), 5) == [f"{ORIGIN}/a/"]


def test_site_handler_serves_fixture():
    assert site_handler(httpx.Request("GET", f"{ORIGIN}/nope")).status_code == 404
