"""Interactions with the public pages only. All input files are made in memory."""

import json
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

ORIGIN = "https://evidarium.mikhaeelatef.chatgpt.site"
ROUTES = {"/screening/solo", "/screening/public-papers"}


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def check_layout(page):
    page.evaluate("document.fonts.ready")
    page.wait_for_function("document.documentElement.scrollWidth <= innerWidth + 1")


def check_language(page, lang):
    root = page.locator("html")
    expect(root).to_have_attribute("lang", lang)
    expect(root).to_have_attribute("dir", "rtl" if lang == "ar" else "ltr")
    expect(root).to_have_attribute("data-theme", "dark")
    expect(page.locator(f'.language-switch button[lang="{lang}"]')).to_have_attribute(
        "aria-pressed", "true"
    )
    assert parse_qs(urlsplit(page.url).query)["lang"] == [lang]


def open_review(page, lang, kind, *, mode="temporary"):
    path = f"/screening/{kind}"
    assert path in ROUTES
    response = page.goto(f"{ORIGIN}{path}?lang={lang}&theme=dark", wait_until="domcontentloaded")
    assert response and response.ok, f"{kind} returned {response and response.status}"
    assert urlsplit(page.url).path == path
    if kind == "solo":
        expect(page.locator(".solo")).to_have_attribute("data-mode", mode)
        expect(page.locator("main h1")).to_have_text(
            "افرز مراجعك" if lang == "ar" else "Screen your references"
        )
    else:
        expect(page.locator(".device-choice")).to_be_visible()
    check_language(page, lang)
    check_layout(page)


def upload(page, data, filename="references.json", *, backup=False):
    if not isinstance(data, bytes):
        data = json.dumps(data, ensure_ascii=False).encode("utf-8")
    mime = (
        "application/x-research-info-systems" if filename.endswith(".ris") else "application/json"
    )
    field = page.locator("#solo-backup" if backup else "#solo-file")
    expect(field).to_be_enabled()
    field.set_input_files({"name": filename, "mimeType": mime, "buffer": data})


def download(page, control, filename):
    with page.expect_download() as event:
        control.click()
    item = event.value
    try:
        assert item.suggested_filename == filename
        assert item.failure() is None
        return json.loads(item.path().read_text(encoding="utf-8"))
    finally:
        item.delete()
