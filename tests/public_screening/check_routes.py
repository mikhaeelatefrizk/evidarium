"""Check the deployed guest pages with Python's standard library, without a browser.

Run python tests/public_screening/check_routes.py from the repository root.
Exit 1 indicates deployment drift. Exit 2 indicates an incomplete network check.
"""

import json
import re
import time
from collections import defaultdict
from contextlib import closing
from html.parser import HTMLParser
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from xml.etree import ElementTree

from site_config import FRAME_REVISION, ORIGIN

HOST = "evidarium.mikhaeelatef.chatgpt.site"
MAX_BYTES = 512 * 1024
RELEASE = json.loads((Path(__file__).resolve().parents[2] / "package.json").read_text("utf-8"))[
    "version"
]
HOME, GUIDE, SOLO, PAPERS = "/", "/guide", "/screening/solo", "/screening/public-papers"
HEADINGS = {
    HOME: {"en": "Evidarium", "ar": "إفيداريوم"},
    GUIDE: {"en": "A guide to screening research papers", "ar": "دليل فرز الأوراق البحثية"},
    SOLO: {"en": "Screen your references", "ar": "افرز مراجعك"},
    PAPERS: {"en": "Public paper screening", "ar": "فرز الأوراق البحثية المنشورة"},
}
DISCOVERY = {"en": "Search the web and archives", "ar": "البحث في الويب والأرشيفات"}
FRAME = f"/folio/frame.css?v={FRAME_REVISION}"
NAV = f"/folio/nav.js?v={FRAME_REVISION}"
ASSETS = {
    FRAME: ({"text/css"}, ".mw-frame"),
    NAV: ({"text/javascript", "application/javascript"}, "mw-navigation"),
    "/folio/navigation.css": ({"text/css"}, ":host"),
    "/folio/guide.css": ({"text/css"}, ".mw-frame"),
}


def arabic(route):
    return "/guide-ar" if route == GUIDE else route + "?lang=ar"


CANONICAL = {route: (route, "en") for route in HEADINGS}
CANONICAL.update({arabic(route): (route, "ar") for route in HEADINGS})
PAGES = {**CANONICAL, **{r + "?lang=en": (r, "en") for r in (HOME, SOLO, PAPERS)}}
TARGETS = ("/sitemap.xml", *PAGES, *ASSETS)


class Drift(Exception):
    """A public response or a local release setting has changed."""


class Backoff(Exception):
    """The host requested a pause. Leave remaining checks for another run."""


def require(condition, message):
    if not condition:
        raise Drift(message)


def fetch(path):
    # Never follow redirects, sitemap entries, HTML links or scripts. All requests
    # go directly to the one pinned HTTPS host, without a browser or cookies.
    require(path in TARGETS, "unexpected request path")
    for attempt in range(2):
        try:
            with closing(HTTPSConnection(HOST, timeout=8)) as connection:
                connection.request("GET", path, headers={"User-Agent": "Evidarium-route-check/1"})
                with connection.getresponse() as response:
                    status = response.status
                    if status == 429 or (status == 503 and response.getheader("Retry-After")):
                        raise Backoff(f"HTTP {status}, rerun later")
                    if status == 408 or 500 <= status < 600:
                        raise OSError(f"temporary HTTP {status}")
                    require(status == 200, f"HTTP {status}, expected 200 (redirects disabled)")
                    body = response.read(MAX_BYTES + 1)
                    require(len(body) <= MAX_BYTES, "response exceeded 512 KiB")
                    if response.length:
                        raise OSError("incomplete response")
                    return response.headers.get_content_type(), body.decode("utf-8-sig")
        except (OSError, HTTPException):
            if attempt:
                raise
            time.sleep(1)


def check_sitemap(body):
    require("<!DOCTYPE" not in body.upper(), "unexpected XML document type")
    root = ElementTree.fromstring(body)
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    require(root.tag == ns + "urlset", "expected a sitemap URL set")
    expected = {ORIGIN + path for path in CANONICAL}
    for item in root:
        locations = item.findall(ns + "loc")
        require(item.tag == ns + "url" and len(locations) == 1, "invalid sitemap entry")
        location = (locations[0].text or "").strip()
        require(location in expected, "unexpected or duplicate sitemap URL")
        expected.remove(location)
    require(not expected, "missing " + ", ".join(sorted(expected)))


class Page(HTMLParser):
    """Collect actual markup and selected labels, ignoring serialized app state."""

    def __init__(self, body):
        super().__init__()
        self.tags = defaultdict(list)
        self.labels = defaultdict(list)
        self.active = {}
        self.feed(body)
        self.close()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        self.tags[tag].append(attributes)
        if tag in ("h1", "a", "summary", "caption") or (
            tag == "p" and attributes.get("class") == "eyebrow"
        ):
            self.active[tag] = (attributes, [])

    def handle_data(self, data):
        if self.cdata_elem not in ("script", "style"):
            for _, parts in self.active.values():
                parts.append(data)

    def handle_endtag(self, tag):
        if tag in self.active:
            attrs, parts = self.active.pop(tag)
            self.labels[tag].append((attrs.get("href"), " ".join("".join(parts).split())))

    def hrefs(self, rel):
        return [link.get("href") or "" for link in self.tags["link"] if link.get("rel") == rel]


def check_page(body, route, lang):
    page = Page(body)
    canonical = route if lang == "en" else arabic(route)
    require(page.hrefs("canonical") == [ORIGIN + canonical], f"expected canonical {canonical}")
    alternates = [
        (a.get("hreflang"), a.get("href")) for a in page.tags["link"] if a.get("rel") == "alternate"
    ]
    expected = {"en": ORIGIN + route, "ar": ORIGIN + arabic(route), "x-default": ORIGIN + route}
    require(len(alternates) == len(expected) and dict(alternates) == expected, "alternate links")
    require(page.labels["h1"] == [(None, HEADINGS[route][lang])], f"expected {lang} heading")

    wrapper = "launch-shell" if route == HOME else "polaris-screen"
    roots = (
        page.tags["html"]
        if route == GUIDE
        else [d for d in page.tags["div"] if wrapper in (d.get("class") or "").split()]
    )
    direction = "rtl" if lang == "ar" else "ltr"
    require(
        [(r.get("lang"), r.get("dir")) for r in roots] == [(lang, direction)],
        f"expected {lang} {direction} content",
    )

    styles = page.hrefs("stylesheet")
    scripts = [s.get("src") or "" for s in page.tags["script"]]
    require([s for s in styles if "/folio/frame.css" in s] == [FRAME], f"expected {FRAME}")
    require([s for s in scripts if "/folio/nav.js" in s] == [NAV], f"expected {NAV}")

    links = page.labels["a"]
    if route in (HOME, GUIDE):
        target = f"{SOLO}?lang={lang}#web-discovery"
        require(
            [(url, text) for url, text in links if url and "#web-discovery" in url]
            == [(target, DISCOVERY[lang])],
            f"expected discovery link to {target}",
        )
        require(any(url == f"{PAPERS}?lang={lang}" for url, _ in links), "five-paper link")
    if route == HOME:
        guide = GUIDE if lang == "en" else arabic(GUIDE)
        require(any(url == guide for url, _ in links), f"missing link to {guide}")
    elif route == GUIDE:
        require("/folio/guide.css" in styles, "missing guide stylesheet")
        prefix = "Release" if lang == "en" else "الإصدار"
        for tag in ("p", "caption"):
            text = " ".join(label for _, label in page.labels[tag])
            versions = re.findall(rf"{prefix}\s+(\S+)", text)
            require(versions == [RELEASE], f"expected guide {tag} release {RELEASE}")
    elif route == SOLO:
        for tag, marker in (
            ("details", "web-discovery"),
            ("input", "web-terms"),
            ("select", "web-source"),
            ("button", "web-open"),
            ("input", "solo-file"),
        ):
            require(sum(t.get("id") == marker for t in page.tags[tag]) == 1, f"expected #{marker}")
        require((None, DISCOVERY[lang]) in page.labels["summary"], "discovery summary")
    else:
        require(
            any(d.get("id") == "polaris-reference-text" for d in page.tags["div"]),
            "missing example reference",
        )


def check(path):
    mime, body = fetch(path)
    if path == "/sitemap.xml":
        require(mime in ("text/xml", "application/xml"), "expected XML")
        check_sitemap(body)
    elif path in ASSETS:
        types, marker = ASSETS[path]
        require(mime in types and marker in body, "unexpected asset type or content")
    else:
        require(mime == "text/html", "expected HTML")
        check_page(body, *PAGES[path])


def main():
    if ORIGIN != f"https://{HOST}" or not re.fullmatch(r"[0-9]{8}", FRAME_REVISION):
        print("DRIFT  Check the public origin and eight-digit FRAME_REVISION in site_config.py")
        return 1
    print(f"Evidarium {RELEASE} | {HOST} | frame {FRAME_REVISION}")
    passed = drift = network = 0
    for path in TARGETS:
        try:
            check(path)
        except Backoff as error:
            network += 1
            print(f"NETWORK  {path}  {error}")
            break
        except (OSError, HTTPException) as error:
            network += 1
            print(f"NETWORK  {path}  {type(error).__name__} {error}", flush=True)
        except (Drift, UnicodeError, ElementTree.ParseError) as error:
            drift += 1
            print(f"DRIFT    {path}  {error}", flush=True)
        else:
            passed += 1
            print(f"OK       {path}", flush=True)
    skipped = len(TARGETS) - passed - drift - network
    print(
        f"{passed}/{len(TARGETS)} passed | {drift} drift | {network} network failures | {skipped} skipped"
    )
    return 1 if drift else 2 if network else 0


if __name__ == "__main__":
    raise SystemExit(main())
