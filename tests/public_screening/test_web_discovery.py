"""Check external handoffs without opening a provider or sending a search."""

from datetime import date
from urllib.parse import parse_qsl, urlsplit

from playwright.sync_api import expect

from support import button, check_layout, download, open_review


def test_web_discovery_and_manual_lead(page, lang):
    def label(en, ar):
        return ar if lang == "ar" else en

    # Keep the normal guest request guard. Capture only the browser's intended
    # navigation, so no external page receives even the fictional keywords.
    page.add_init_script("""
        window.capturedHandoffs = [];
        window.open = (...args) => { window.capturedHandoffs.push(args); return null; };
    """)
    open_review(page, lang, "solo")
    panel = page.locator("details:has(#web-source)").last
    panel.locator("summary").first.click()
    source = panel.locator("#web-source")
    launch = panel.locator("#web-open")
    terms = label("Synthetic rail & station 2024", "مثال افتراضي للقطارات & المحطات ٢٠٢٤")
    panel.locator("#web-terms").fill(terms)
    destinations = {
        "Marginalia": ("https://marginalia-search.com/search", "query"),
        "Mojeek": ("https://www.mojeek.com/search", "q"),
        "Internet Archive": ("https://archive.org/search", "q"),
        "Wiby": ("https://wiby.me/", "q"),
        "YaCy": ("https://yacy.searchlab.eu/yacysearch.html", "query"),
        "SearXNG": ("https://search.example.org/search", "q"),
        "Stract": ("https://search.example.org/search", "q"),
        "Mwmbl": ("https://mwmbl.org/", None),
    }
    assert sorted(source.locator("option").all_text_contents()) == sorted(destinations)
    for provider, (target, key) in destinations.items():
        source.select_option(label=provider)
        if provider in ("SearXNG", "Stract"):
            panel.locator("#web-server").fill("https://search.example.org")
        if provider == "Mwmbl":
            expect(launch).to_have_text(label("Open without sharing terms", "فتح دون إرسال الكلمات"))
            expect(panel).to_contain_text(label("AI ranking", "الذكاء الاصطناعي"))
            expect(panel.locator('a[href="https://mwmbl.org/privacy"]')).to_be_visible()
        # Changing the selected provider must never trigger a search.
        assert page.evaluate("window.capturedHandoffs.length") == 0
        launch.click()
        [call] = page.evaluate("window.capturedHandoffs.splice(0)")
        href, window_name, features = call
        assert window_name == "_blank"
        assert {"noopener", "noreferrer"} <= set(features.split(","))
        if key is None:
            assert href == target
        else:
            url = urlsplit(href)
            assert url._replace(query="").geturl() == target
            expected = f"({terms}) AND mediatype:texts" if provider == "Internet Archive" else terms
            assert parse_qsl(url.query, keep_blank_values=True) == [(key, expected)]
    check_layout(page)

    # Only an explicit reviewer action should add a search outcome.
    source.select_option(label="Mojeek")
    outcome = panel.locator("details:has(#web-log)").last
    outcome.locator("summary").first.click()
    outcome.locator("#web-status").select_option("checked")
    outcome.locator("#web-count").fill("3")
    outcome.locator("#web-log").click()
    expect(outcome).to_contain_text(label("Added to this review", "أُضيف إلى هذه المراجعة"))
    expect(page.locator(".solo-desk")).to_have_count(0)

    lead = panel.locator("details:has(#web-title)").last
    lead.locator("summary").first.click()
    title = label("Synthetic station report", "تقرير افتراضي عن المحطات")
    address = "https://example.org/fictional-station-report"
    lead.locator("#web-title").fill(title)
    lead.locator("#web-page").fill(address)
    lead.locator("#web-lead-manual").click()
    preview = page.locator(".solo-preview")
    warning = label("Unverified web lead", "إشارة ويب غير متحقّق منها")
    expect(preview).to_contain_text("Mojeek · " + warning)
    preview.locator("summary").click()
    expect(preview.locator("ol li")).to_have_text([title])
    expect(page.locator(".solo-desk")).to_have_count(0)
    confirm = button(page, label("Import references", "استيراد المراجع"))
    confirm.click()
    expect(page.locator(".solo-paper h2")).to_have_text(title)
    expect(page.locator(".solo-paper")).to_contain_text(warning)

    # A changed title must not create a second record for the same public page.
    lead.locator("#web-title").fill(title + " 2")
    lead.locator("#web-lead-manual").click()
    expect(preview.locator("ul li")).to_have_count(1)
    expect(confirm).to_be_disabled()
    button(page, label("Cancel", "إلغاء")).click()
    expect(preview).to_have_count(0)
    check_layout(page)

    backup = button(page, label("Download backup", "تنزيل نسخة احتياطية"))
    saved = download(page, backup, "evidarium-solo-backup.json")
    [record] = saved["records"]
    assert (record["title"], record["URL"], record["type"]) == (title, address, "webpage")
    assert warning in record["note"] and "Mojeek" in record["note"]
    date.fromisoformat(record["note"].split(" · ")[-1])
    assert saved["history"] == []
    report = saved["study"]["log"]
    assert report.count(terms) == 1
    assert label("Results examined 3", "فُحصت النتائج 3") in report
    assert "Mojeek · " + warning in report
    assert "Mwmbl" not in report
    assert page.evaluate("window.capturedHandoffs.length") == 0
