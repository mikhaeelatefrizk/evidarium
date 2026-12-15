"""Public bibliography limits, using synthetic files in disposable browser profiles."""

import json

from playwright.sync_api import expect

from support import button, check_layout, download, open_review, upload


def _rejected(page, lang, data, filename="references.json"):
    alert = page.get_by_role("alert")
    expect(alert).to_have_count(0)
    upload(page, data, filename)
    expect(alert).to_be_visible()
    expect(alert).to_contain_text("لم يُستورد شيء" if lang == "ar" else "Nothing was imported")
    expect(page.locator(".solo-preview")).to_have_count(0)


def _backup(page, lang):
    name = "تنزيل نسخة احتياطية" if lang == "ar" else "Download backup"
    return download(page, button(page, name), "evidarium-solo-backup.json")


def test_file_size_and_malformed_input(page, lang):
    open_review(page, lang, "solo")
    title = "جدول الرحلات · Timetable"
    # JSON permits trailing spaces. Both files are valid, and Arabic uses multiple bytes.
    raw = json.dumps([{"title": title}], ensure_ascii=False).encode("utf-8")
    at_limit = raw.ljust(1_048_576, b" ")
    _rejected(page, lang, at_limit + b" ")
    expect(page.locator(".solo-desk")).to_have_count(0)

    upload(page, at_limit)
    button(page, "استيراد المراجع" if lang == "ar" else "Import references").click()
    expect(page.locator(".solo-paper h2")).to_have_text(title)
    original = _backup(page, lang)
    assert [r["title"] for r in original["records"]] == [title]

    # Neither parser may commit an earlier valid row if a later row is invalid.
    _rejected(page, lang, [{"title": "West station"}, {"title": ""}])
    assert _backup(page, lang) == original
    _rejected(page, lang, b"TY  - JOUR\nTI  - East station\nER  -\nTY  - JOUR\n", "partial.ris")
    assert _backup(page, lang) == original


def test_record_limit_per_file_and_across_imports(page, lang):
    open_review(page, lang, "solo")
    records = [{"title": f"Station {n}"} for n in range(1, 202)]
    _rejected(page, lang, records)
    expect(page.locator(".solo-desk")).to_have_count(0)

    upload(page, records[:200])
    confirm = button(page, "استيراد المراجع" if lang == "ar" else "Import references")
    confirm.click()
    expect(page.locator("#solo-picker option")).to_have_count(200)
    original = _backup(page, lang)
    assert [r["title"] for r in original["records"]] == [r["title"] for r in records[:200]]

    upload(page, records[200:])
    alert = page.get_by_role("alert")
    expect(alert).to_be_visible()
    expect(alert).to_contain_text(
        "سيتجاوز العدد ٢٠٠ مرجع" if lang == "ar" else "exceed 200 references"
    )
    expect(confirm).to_be_disabled()
    check_layout(page)
    button(page, "إلغاء" if lang == "ar" else "Cancel").click()
    expect(page.locator(".solo-preview")).to_have_count(0)
    assert _backup(page, lang) == original
