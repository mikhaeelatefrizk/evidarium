"""Isolated guest sessions. No real user profile, account, service worker or remote write."""

from contextlib import ExitStack, contextmanager
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

from site_config import FRAME_REVISION, ORIGIN
from support import ROUTES

VIEWPORTS = {"chromium": (1366, 864), "firefox": (820, 1180), "webkit": (390, 844)}


@pytest.fixture(params=["en", "ar"])
def lang(request):
    return request.param


@pytest.fixture(scope="session", params=VIEWPORTS)
def browser(request):
    with sync_playwright() as engines:
        instance = getattr(engines, request.param).launch()
        try:
            yield instance
        finally:
            instance.close()


def allowed_read(request):
    url = urlsplit(request.url)
    if f"{url.scheme}://{url.netloc}" != ORIGIN or request.method != "GET":
        return False
    if url.path == "/favicon.svg" and not url.query:
        return request.resource_type == "image"
    # Only these two shared assets use a cache revision. Reject all other
    # query strings on static resources, including extra or duplicate fields.
    if url.query == f"v={FRAME_REVISION}" and (url.path, request.resource_type) in {
        ("/folio/frame.css", "stylesheet"),
        ("/folio/nav.js", "script"),
    }:
        return True
    if url.path in ROUTES:
        return request.resource_type == "document" and parse_qs(
            url.query, keep_blank_values=True
        ) in (
            {"lang": ["en"], "theme": ["dark"]},
            {"lang": ["ar"], "theme": ["dark"]},
        )
    return (
        request.resource_type in {"font", "script", "stylesheet", "image"}
        and not url.query
        and url.path.startswith(("/_next/static/", "/folio/"))
    )


@contextmanager
def guest(browser, lang):
    failures = []
    engine = browser.browser_type.name
    width, height = VIEWPORTS[engine]
    ctx = browser.new_context(
        viewport={"width": width, "height": height},
        has_touch=engine != "chromium",
        is_mobile=engine == "webkit",
        # The explicit link must win even on a device set to the other language.
        locale="en-US" if lang == "ar" else "ar-EG",
        service_workers="block",
        accept_downloads=True,
        reduced_motion="reduce",
    )
    ctx.set_default_timeout(12_000)
    ctx.set_default_navigation_timeout(40_000)
    expect.set_options(timeout=12_000)

    def guard(route):
        req = route.request
        # Infrastructure scripts are outside the app. Block them like other unneeded traffic.
        if (
            req.method == "GET"
            and req.resource_type == "script"
            and req.url.startswith(ORIGIN + "/cdn-cgi/challenge-platform/")
        ):
            route.abort()
        elif (
            req.url == ORIGIN + "/search/managed"
            and req.method == "GET"
            and req.resource_type == "fetch"
            and req.post_data_buffer is None
            and not {"authorization", "cookie", "referer", "api-key", "x-evidarium-token"}.intersection(
                req.all_headers()
            )
        ):
            # The review checks hosted availability on mount. Answer only the
            # anonymous, keyword-free probe locally. Never allow a live query.
            route.fulfill(
                json={"version": 1, "engines": []},
                headers={"Cache-Control": "private, no-store"},
            )
        elif allowed_read(req):
            route.continue_()
        else:
            failures.append(f"Unexpected {req.method} {req.resource_type} request")
            route.abort()

    def block_socket(socket):
        failures.append("Unexpected WebSocket")
        socket.close()

    ctx.route("**/*", guard)
    ctx.route_web_socket("**/*", block_socket)
    ctx.on("weberror", lambda err: failures.append(f"Page error: {err.error}"))
    try:
        yield ctx.new_page()
    finally:
        try:
            # Keep the guest guard active until every page has closed, then
            # drain outstanding handlers before releasing the network context.
            for tab in ctx.pages:
                tab.close()
            ctx.unroute_all(behavior="wait")
        finally:
            ctx.close()
        assert not failures, failures


@pytest.fixture
def new_page(browser, lang):
    """Each call also creates a new storage partition, as on a different device."""
    with ExitStack() as stack:

        def create():
            return stack.enter_context(guest(browser, lang))

        yield create


@pytest.fixture
def page(new_page):
    return new_page()
