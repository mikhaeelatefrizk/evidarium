"""Keep distinct reports and their decisions separate across a personal review restore."""

import json
from urllib.parse import quote

from playwright.sync_api import expect

from support import button, check_language, check_layout, download, open_review, upload

BACKUP = "evidarium-solo-backup.json"
TITLE = "Holiday train timetables"
QUESTION = "Which timetables cover weekend services?"
CRITERIA = "نُدرج جداول رحلات عطلة الأسبوع."


def test_publication_identity(page, lang, new_page):
    def label(en, ar):
        return ar if lang == "ar" else en

    other = label("ar", "en")
    prefix = "https://example.invalid/"
    path = "س" * 700
    suffix = "/a%2Fb%23c?line=A%26B#page-2"
    expected_url = prefix + quote(path, safe="") + suffix
    assert len(expected_url) > 4000
    first = {
        "type": "article-journal",
        "title": TITLE,
        "author": [{"literal": "Fictional Transit Observatory"}],
        "issued": {"date-parts": [[2025]]},
        "container-title": "City Transit Reports",
        "issue": "2",
        "page": "10-12",
        "URL": prefix + "weekday",
        "note": "Original note",
    }
    # Changing only one field at a time catches a matcher that relies on any
    # one of title, journal or URL. Personal notes never create a new report.
    rows = [
        first,
        {**first, "container-title": "Regional Transit Reports"},
        dict(first, issue="3"),
        dict(first, page="14-16"),
        dict(first, URL=prefix + path + suffix, note="يُراجع جدول العطلة"),
    ]
    open_review(page, lang, "solo")
    upload(page, [*rows, dict(rows[-1], note="Do not overwrite the earlier note")])
    preview = page.locator("#solo-preview")
    expect(preview.locator("ol li")).to_have_count(5)
    expect(preview.locator("ul li")).to_have_count(1)
    button(page, label("Import references", "استيراد المراجع")).click()
    progress = page.locator(".solo-desk progress")
    expect(progress).to_have_attribute("max", "5")
    page.locator("#solo-question").fill(QUESTION)
    page.locator("#solo-criteria").fill(CRITERIA)
    button(page, label("Save criteria", "حفظ المعايير")).click()
    reason = page.locator("#solo-reason")
    expect(reason).to_be_enabled()
    votes = [("5", "include", "يشمل رحلات نهاية الأسبوع"), ("1", "exclude", "Weekdays only")]
    for count, (record, choice, why) in enumerate(votes, 1):
        page.locator("#solo-picker").select_option(record)
        page.locator(f'input[name="decision"][value="{choice}"]').check()
        reason.fill(why)
        page.locator('#solo-queue form button[type="submit"]').click()
        expect(progress).to_have_attribute("value", str(count))

    # Restore the actual file bytes, including the browser's URL serialization.
    with page.expect_download() as event:
        button(page, label("Download backup", "تنزيل نسخة احتياطية")).click()
    item = event.value
    try:
        assert item.suggested_filename == BACKUP
        assert item.failure() is None
        raw = item.path().read_bytes()
    finally:
        item.delete()
    original = json.loads(raw)
    expected = [*rows[:-1], dict(rows[-1], URL=expected_url)]
    assert len(original["records"]) == len(expected)
    for number, (record, fields) in enumerate(zip(original["records"], expected), 1):
        assert record["id"] == str(number)
        assert {key: record[key] for key in fields} == fields
    assert [(v["id"], v["decision"], v["reason"]) for v in original["history"]] == votes
    assert original["criteria"] == CRITERIA and original["question"] == QUESTION
    csl = download(
        page,
        button(page, label("References CSL JSON", "المراجع CSL JSON")),
        "evidarium-references.csl.json",
    )
    assert csl == original["records"]
    check_language(page, lang)
    check_layout(page)

    fresh = new_page()
    open_review(fresh, other, "solo")
    upload(fresh, raw, BACKUP, backup=True)
    expect(fresh.locator(".solo-preview")).to_contain_text(QUESTION)
    expect(fresh.locator(".solo-desk")).to_have_count(0)
    button(fresh, label("تأكيد الاستعادة", "Confirm restore")).click()
    expect(fresh.locator(".solo-desk progress")).to_have_attribute("value", "2")
    expect(fresh.locator(".solo-desk progress")).to_have_attribute("max", "5")
    picker = fresh.locator("#solo-picker")
    for record, choice, why in votes:
        picker.select_option(record)
        expect(fresh.locator(f'input[name="decision"][value="{choice}"]')).to_be_checked()
        expect(fresh.locator("#solo-reason")).to_have_value(why)
    for record in ("2", "3", "4"):
        picker.select_option(record)
        expect(fresh.locator('input[name="decision"]:checked')).to_have_count(0)
        expect(fresh.locator("#solo-reason")).to_have_value("")

    upload(fresh, csl)
    expect(fresh.locator("#solo-preview ul li")).to_have_count(5)
    expect(fresh.locator("#solo-preview ol li")).to_have_count(0)
    expect(button(fresh, label("استيراد المراجع", "Import references"))).to_be_disabled()
    button(fresh.locator("#solo-preview"), label("إلغاء", "Cancel")).click()
    export = button(fresh, label("تنزيل نسخة احتياطية", "Download backup"))
    assert download(fresh, export, BACKUP) == original
    expect(fresh.locator(".solo")).to_have_attribute("data-mode", "temporary")
    check_language(fresh, other)
    check_layout(fresh)
