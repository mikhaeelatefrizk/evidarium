"""Follow a review from the first preview through recovery in a fresh browser."""

import csv
import io
from copy import deepcopy
from datetime import datetime

from playwright.sync_api import expect

from support import button, check_language, check_layout, download, open_review, upload

TITLES = ["Train schedules", "Station fares", "مواعيد المساء"]
RIS = b"""TY  - JOUR
TI  - Train schedules
AB  - Weekday and weekend timetables.
DO  - 10.99999/QA-RAIL
PY  - 2024
ER  -
TY  - JOUR
TI  - Second copy
DO  - 10.99999/qa-rail
ER  -
TY  - JOUR
TI  - Station fares
ER  -
"""
CSL = [
    {"title": "Copy from another source", "DOI": "https://doi.org/10.99999/qa-rail"},
    {"title": "  STATION   fares  "},
    {"title": TITLES[2], "abstract": "مقارنة مواعيد الرحلات", "type": "article-journal"},
]
QUESTION = "Which reports compare railway timetables?"
CRITERIA = "تُدرج مقارنات المواعيد وتُستبعد جداول الأسعار."
FIRST = "Both timetables are listed."
REVISED = "المقارنة غير واضحة."
SECOND = "Only prices were reported."


def progress(page, done, total):
    bar = page.locator(".solo-desk progress")
    expect(bar).to_have_attribute("max", str(total))
    expect(bar).to_have_attribute("value", str(done))


def switch(page, lang):
    button(page, "العربية" if lang == "ar" else "English").click()
    check_language(page, lang)


def preview(page, new_titles, skipped):
    panel = page.locator(".solo-preview")
    panel.locator("summary").click()
    expect(panel.locator("ol li")).to_have_text(new_titles)
    expect(panel.locator("ul li")).to_have_count(skipped)


def import_files(page, lang):
    confirm = button(page, "استيراد المراجع" if lang == "ar" else "Import references")
    cancel = button(page, "إلغاء" if lang == "ar" else "Cancel")
    upload(page, RIS, "timetable.ris")
    preview(page, TITLES[:2], 1)
    cancel.click()
    expect(page.locator(".solo-desk")).to_have_count(0)
    upload(page, RIS, "timetable.ris")
    confirm.click()
    progress(page, 0, 2)
    upload(page, CSL)
    preview(page, TITLES[2:], 2)
    progress(page, 0, 2)
    confirm.click()
    progress(page, 0, 3)
    upload(page, CSL)
    preview(page, [], 3)
    expect(confirm).to_be_disabled()
    cancel.click()
    expect(page.locator(".solo-preview")).to_have_count(0)


def test_guided_practice_focus(page, lang):
    page.set_viewport_size({"width": 390, "height": 690})
    open_review(page, lang, "solo")
    page.locator("#guide-on").click()
    sample = page.locator("#guide-sample")
    if page.context.browser.browser_type.name == "chromium":
        sample.click()  # The desktop fixture has no touch input.
    else:
        sample.tap()

    # Check before Tab or Playwright can scroll the save action into view.
    heading = page.locator("#solo-criteria-title")
    expect(heading).to_be_focused()
    expect(heading).to_have_attribute("tabindex", "-1")
    save = page.locator(".solo-protocol button[type=submit]")
    expect(save).to_be_enabled()
    expect(save).to_be_in_viewport(ratio=1)
    page.keyboard.press("Tab")
    expect(page.locator("#solo-question")).to_be_focused()
    for field in ("#solo-question", "#solo-criteria"):
        expect(page.locator(field)).to_be_editable()
        expect(page.locator(field)).not_to_have_value("")
    save.click()
    page.locator("#guide-preview-sample").click()
    expect(page.locator("#solo-preview ol li")).to_have_count(3)
    page.locator("#solo-preview button.primary").click()
    progress(page, 0, 3)
    check_layout(page)


def test_screen_revise_and_recover(page, lang, new_page):
    def label(en, ar):
        return ar if lang == "ar" else en

    other = label("ar", "en")
    open_review(page, lang, "solo")
    button(page, label("Save on this device", "الحفظ على هذا الجهاز")).click()
    expect(page.locator(".solo")).to_have_attribute("data-mode", "local")
    import_files(page, lang)

    # Neither changing language nor an import should discard unfinished edits.
    expect(page.locator("#solo-reason")).to_have_count(0)
    question = page.get_by_label(label("Research question", "سؤال البحث"), exact=True)
    question.fill(QUESTION)
    save_rules = button(page, label("Save criteria", "حفظ المعايير"))
    expect(save_rules).to_be_disabled()
    page.locator("#solo-criteria").fill(CRITERIA)
    switch(page, other)
    expect(page.locator("#solo-question")).to_have_value(QUESTION)
    expect(page.locator("#solo-criteria")).to_have_value(CRITERIA)
    expect(page.locator("#solo-file")).to_be_disabled()
    switch(page, lang)
    save_rules.click()

    # The picker exists before the asynchronous local save has completed.
    # Wait for the decision form itself before changing the selected paper.
    reason = page.locator("#solo-reason")
    expect(reason).to_be_enabled()
    expect(page.locator(".solo")).to_have_attribute("data-mode", "local")
    picker = page.locator("#solo-picker")
    picker.select_option("1")
    expect(page.locator(".solo-paper h2")).to_have_text(TITLES[0])
    save = button(page, label("Save decision", "حفظ القرار"))
    page.get_by_role("radio", name=label("Include", "إدراج"), exact=True).check()
    reason.fill("  ")
    expect(save).to_be_disabled()
    reason.fill(FIRST)
    switch(page, other)
    expect(reason).to_have_value(FIRST)
    expect(page.locator('input[value="include"]')).to_be_checked()
    expect(picker).to_be_disabled()
    switch(page, lang)
    save.click()
    progress(page, 1, 3)
    expect(page.locator("#solo-question, #solo-criteria")).to_have_count(0)
    expect(page.locator(".solo-read strong")).to_have_text(QUESTION)
    expect(page.locator(".solo-read p")).to_have_text(CRITERIA)
    expect(page.locator(".solo-paper h2")).to_have_text(TITLES[1])

    picker.select_option("1")
    page.get_by_role("radio", name=label("Uncertain", "غير محسوم"), exact=True).check()
    reason.fill(REVISED)
    button(page, label("Save revision", "حفظ التعديل")).click()
    progress(page, 1, 3)
    filters = page.locator("#solo-filter")
    filters.select_option("uncertain")
    expect(picker.locator("option")).to_have_count(1)
    page.locator(".solo-paper summary").click()
    expect(page.locator(".solo-paper details li p")).to_have_text([FIRST, REVISED])
    check_layout(page)
    filters.select_option("unreviewed")
    expect(picker.locator("option")).to_have_count(2)
    expect(reason).to_have_value("")
    page.get_by_role("radio", name=label("Exclude", "استبعاد"), exact=True).check()
    reason.fill(SECOND)
    save.click()
    progress(page, 2, 3)
    expect(page.locator(".solo-paper h2")).to_have_text(TITLES[2])

    # Search intersects the decision filter, but the download always covers
    # every reference and the most recent saved revision for each.
    search = page.locator("#solo-search")
    search.fill("٢٠٢٤ qa-rail")
    expect(picker).to_have_count(0)
    filters.select_option("all")
    expect(picker.locator("option")).to_have_count(1)
    expect(page.locator(".solo-paper h2")).to_have_text(TITLES[0])
    with page.expect_download() as event:
        button(page, label("Decisions CSV", "القرارات CSV")).click()
    item = event.value
    try:
        assert item.suggested_filename == "evidarium-decisions.csv"
        assert item.failure() is None
        raw = item.path().read_bytes()
        assert raw.startswith(b"\xef\xbb\xbf")
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
        assert [r["Title"] for r in rows] == TITLES
        assert [r["Decision"] for r in rows] == ["uncertain", "exclude", "unreviewed"]
        assert [r["Reason"] for r in rows] == [REVISED, SECOND, ""]
        assert rows[0]["Revision"] == "2"
    finally:
        item.delete()
    search.fill("المساء")
    expect(page.locator(".solo-paper h2")).to_have_text(TITLES[2])
    button(page, label("Clear filters", "مسح عوامل التصفية")).click()
    expect(search).to_be_focused()
    expect(picker.locator("option")).to_have_count(3)

    # A returning guest must choose to resume before any saved content appears.
    open_review(page, lang, "solo")
    expect(page.locator(".solo-desk")).to_have_count(0)
    expect(question).to_have_value("")
    button(page, label("Resume saved review", "استئناف المراجعة المحفوظة")).click()
    progress(page, 2, 3)
    expect(reason).to_have_value(REVISED)

    backup = download(
        page,
        button(page, label("Download backup", "تنزيل نسخة احتياطية")),
        "evidarium-solo-backup.json",
    )
    ledger = download(
        page, button(page, label("Decisions JSON", "القرارات JSON")), "evidarium-decisions.json"
    )
    records = download(
        page,
        button(page, label("References CSL JSON", "المراجع CSL JSON")),
        "evidarium-references.csl.json",
    )
    assert backup["question"] == ledger["question"] == QUESTION
    assert backup["criteria"] == ledger["criteria"] == CRITERIA
    assert backup["records"] == records
    assert [r["title"] for r in records] == TITLES
    assert records[2]["abstract"] == CSL[2]["abstract"]
    assert all("reason" not in r and "decision" not in r for r in records)
    assert backup["history"] == ledger["history"]
    assert [(v["revision"], v["id"], v["decision"], v["reason"]) for v in ledger["history"]] == [
        (1, "1", "include", FIRST),
        (2, "1", "uncertain", REVISED),
        (3, "2", "exclude", SECOND),
    ]
    times = [datetime.fromisoformat(v["at"]) for v in ledger["history"]]
    assert all(t.tzinfo for t in times) and times == sorted(times)
    assert [(v["title"], v["decision"], v.get("reason")) for v in ledger["decisions"]] == [
        (TITLES[0], "uncertain", REVISED),
        (TITLES[1], "exclude", SECOND),
        (TITLES[2], "unreviewed", None),
    ]

    # Simulate a different device and language. Compare every field after restoration.
    fresh = new_page()
    open_review(fresh, other, "solo")
    expect(fresh.locator(".solo-desk")).to_have_count(0)
    upload(fresh, backup, backup=True)
    expect(fresh.locator(".solo-preview")).to_contain_text(QUESTION)
    expect(fresh.locator(".solo-desk")).to_have_count(0)
    button(fresh, label("تأكيد الاستعادة", "Confirm restore")).click()
    progress(fresh, 2, 3)
    check_layout(fresh)
    backup_control = button(fresh, label("تنزيل نسخة احتياطية", "Download backup"))
    assert download(fresh, backup_control, "evidarium-solo-backup.json") == backup
    corrupt = deepcopy(backup)
    corrupt["history"][0]["id"] = "999"
    for invalid in (corrupt, ledger, records, b'{"format":'):
        alert = fresh.get_by_role("alert")
        expect(alert).to_have_count(0)
        upload(fresh, invalid, backup=True)
        expect(alert).to_contain_text(
            label("لم تتغير المراجعة الحالية", "current review is unchanged")
        )
        expect(fresh.locator(".solo-preview")).to_have_count(0)
        assert download(fresh, backup_control, "evidarium-solo-backup.json") == backup
