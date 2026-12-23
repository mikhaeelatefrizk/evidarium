"""Two isolated reviewers share synthetic decisions without exchanging their backups."""

import json
import re

from playwright.sync_api import expect

from support import button, check_language, check_layout, download, open_review, upload

PRIVATE = "QZPRIVATE"
TITLES = ["Evening trains", "محطات القطار", "Station timetables"]
WHY = "The timetable includes weekends. الجدول يشمل عطلة الأسبوع."
PEER = "evidarium-peer-decisions.json"
REPORT = "evidarium-comparison.json"


def label(lang, en, ar):
    return ar if lang == "ar" else en


def backup(page, lang):
    control = button(page, label(lang, "Download backup", "تنزيل نسخة احتياطية"))
    return download(page, control, "evidarium-solo-backup.json")


def attach(page, selector, filename, value):
    field = page.locator(selector)
    expect(field).to_be_enabled()
    field.set_input_files({
        "name": filename, "mimeType": "application/json",
        "buffer": json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
    })


def screen(page, lang, order, votes):
    open_review(page, lang, "solo")
    records = [
        {
            "title": TITLES[i], "DOI": f"10.99999/qa-rail-{i}",
            "abstract": f"{PRIVATE} abstract {i}", "note": f"{PRIVATE} personal note {lang}",
        }
        for i in order
    ]
    upload(page, records)
    button(page, label(lang, "Import references", "استيراد المراجع")).click()
    export = button(page, label(lang, "Download peer file", "تنزيل ملف الزميل"))
    expect(export).to_be_disabled()
    page.locator("#solo-question").fill(PRIVATE + " timetable question")
    page.locator("#solo-criteria").fill(PRIVATE + " station criteria")
    button(page, label(lang, "Save criteria", "حفظ المعايير")).click()
    reason = page.locator("#solo-reason")
    expect(reason).to_be_enabled()
    save = page.locator('#solo-queue form button[type="submit"]')
    for number, vote in votes:
        page.locator("#solo-picker").select_option(str(number))
        expect(page.locator("#solo-paper-heading")).to_have_text(TITLES[order[number - 1]])
        page.locator(f'input[name="decision"][value="{vote}"]').check()
        reason.fill(f"{PRIVATE} {lang} {number} {vote}")
        expect(page.locator("#peer-import")).to_be_disabled()
        save.click()
        expect(save).to_be_disabled()
    expect(export).to_be_enabled()
    before = backup(page, lang)
    assert PRIVATE in before["question"] and PRIVATE in before["criteria"]
    assert all(PRIVATE in row["reason"] for row in before["history"])
    assert all(PRIVATE in row["abstract"] and PRIVATE in row["note"] for row in before["records"])
    return before


def check_private_fields(value):
    raw = json.dumps(value, ensure_ascii=False)
    assert all(token not in raw for token in [PRIVATE, "10.99999", *TITLES])


def test_peer_exchange(page, lang, new_page):
    other = "ar" if lang == "en" else "en"
    colleague = new_page()
    here = screen(page, lang, [0, 1, 2], [(1, "include"), (2, "exclude"), (3, "uncertain")])
    there = screen(colleague, other, [2, 1, 0], [
        (1, "include"), (2, "exclude"), (3, "include"), (3, "exclude"),
    ])
    packet = download(colleague, colleague.locator("#peer-export"), PEER)
    check_private_fields(packet)
    assert set(packet) == {"format", "fingerprint", "salt", "protocol", "decisions"}
    assert packet["format"] == "evidarium.peer.v1"
    assert len({row["key"] for row in packet["decisions"]}) == 3
    assert all(set(row) == {"key", "decision"} for row in packet["decisions"])
    assert sorted(row["decision"] for row in packet["decisions"]) == ["exclude", "exclude", "include"]
    assert backup(colleague, other) == there

    attach(page, "#peer-import", PEER, packet)
    dialog = page.get_by_role("dialog", name=label(lang, "Compare decisions", "مقارنة القرارات"))
    expect(dialog).to_be_visible()
    expect(page.locator("#peer-result")).to_be_focused()
    expect(page.locator("#peer-filter")).to_have_value("review")
    expect(page.locator("#peer-paper")).to_contain_text(TITLES[0])
    expect(page.locator("#peer-here")).to_have_text(label(lang, "Include", "إدراج"))
    expect(page.locator("#peer-other")).to_have_text(label(lang, "Exclude", "استبعاد"))
    assert dialog.evaluate("box => box.scrollWidth <= box.clientWidth + 1")
    assert page.evaluate("getComputedStyle(document.documentElement).overflowY") == "hidden"
    if lang == "ar":
        expect(page.locator("#peer-status")).to_contain_text(" من ")
        expect(page.locator("#peer-count")).to_contain_text(" من ")
    choice, reason = page.locator("#peer-choice"), page.locator("#peer-reason")
    record = button(dialog, label(lang, "Record resolution", "حفظ قرار الحسم"))
    choice.select_option("exclude")
    # Preserve a long paste, including any qualifications at the end.
    too_long = "x" * 2000 + " withdrawn"
    reason.fill(too_long)
    expect(reason).to_have_value(too_long)
    expect(record).to_be_disabled()
    expect(page.locator("#peer-reason-error")).to_be_visible()
    reason.fill("  ")
    expect(page.locator("#peer-reason-error")).to_have_count(0)
    expect(record).to_be_disabled()
    expect(page.locator("#peer-report")).to_be_disabled()
    expect(page.locator("#peer-filter")).to_be_disabled()
    page.locator("#peer-cancel").click()
    expect(choice).to_have_value("")
    expect(reason).to_have_value("")
    choice.select_option("include")
    reason.fill(WHY)
    record.click()
    expect(page.locator("#peer-remove")).to_be_visible()
    # Reject the browser's discard confirmation. The saved explanation must survive.
    prompts = []

    def keep(dialog):
        prompts.append(dialog.type)
        dialog.dismiss()

    page.once("dialog", keep)
    page.locator("#peer-close").click()
    assert prompts == ["confirm"]
    expect(reason).to_have_value(WHY)
    page.locator("#peer-next").click()
    expect(page.locator("#peer-paper")).to_contain_text(TITLES[2])
    expect(page.locator("#peer-here")).to_have_text(label(lang, "Uncertain", "غير محسوم"))
    expect(page.locator("#peer-other")).to_have_text(label(lang, "Include", "إدراج"))
    page.locator("#peer-filter").select_option("same")
    expect(page.locator("#peer-paper")).to_contain_text(TITLES[1])
    expect(choice).to_have_count(0)
    report = download(page, page.locator("#peer-report"), REPORT)
    check_private_fields(report)
    assert report["peerFingerprint"] == packet["fingerprint"]
    assert {r["key"] for r in report["rows"]} == {d["key"] for d in packet["decisions"]}
    assert [(r["record"], r["here"], r["other"], r["status"]) for r in report["rows"]] == [
        ("1", "include", "exclude", "conflict"),
        ("2", "exclude", "exclude", "same"),
        ("3", "uncertain", "include", "uncertain"),
    ]
    assert [r["resolution"] for r in report["rows"]] == [
        {"decision": "include", "rationale": WHY}, None, None,
    ]
    page.locator("#peer-close").click()
    expect(dialog).to_be_hidden()
    expect(page.locator("#peer-import")).to_be_focused()
    assert backup(page, lang) == here

    # Start fresh. The same titles with different criteria must fail closed.
    fresh = new_page()
    open_review(fresh, other, "solo")
    confirm = button(fresh, label(other, "Confirm restore", "تأكيد الاستعادة"))
    incompatible = dict(here, criteria="Other eligibility criteria")
    upload(fresh, incompatible, backup=True)
    confirm.click()
    attach(fresh, "#peer-import", PEER, packet)
    expect(fresh.locator("#solo-peer").get_by_role("alert")).to_contain_text(
        label(other, "question or criteria differ", "يختلف السؤال أو معايير الفرز")
    )
    expect(fresh.get_by_role("dialog")).to_have_count(0)
    assert backup(fresh, other) == incompatible

    upload(fresh, here, backup=True)
    confirm.click()
    attach(fresh, "#peer-import", PEER, packet)
    expect(fresh.locator("#peer-reason")).to_have_value("")
    attach(fresh, "#peer-resume", REPORT, report)
    expect(fresh.locator("#peer-reason")).to_have_value(WHY)
    expect(fresh.locator("#peer-choice")).to_have_value("include")
    expect(fresh.locator("#peer-notice")).to_have_text(re.compile(label(other, "Report restored", "استُعيد التقرير")))
    assert download(fresh, fresh.locator("#peer-report"), REPORT) == report
    fresh.locator("#peer-close").click()
    assert backup(fresh, other) == here
    check_language(fresh, other)
    check_layout(fresh)
