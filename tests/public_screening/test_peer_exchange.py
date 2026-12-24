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
            "URL": f"https://example.org/stations/{i}?session={PRIVATE}",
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
    assert all(PRIVATE in row["URL"] for row in before["records"])
    return before


def check_private_fields(value):
    raw = json.dumps(value, ensure_ascii=False)
    assert all(token not in raw for token in [PRIVATE, "10.99999", *TITLES])


def verify_report(page, lang, report):
    attach(page, "#peer-verify", REPORT, report)
    expect(page.locator("#peer-notice")).to_contain_text(
        label(lang, "Report verified.", "تم التحقّق من التقرير.")
    )
    expect(page.locator("#peer-pending")).to_have_count(0)
    expect(page.locator("#peer-error")).to_have_count(0)


def check_agreed_file(page, control, extension):
    # Only the third title is included by consensus. The personal list has the
    # first title, and the other reviewer saw the same records in reverse order.
    expect(control).to_be_enabled()
    with page.expect_download() as event:
        control.click()
    item = event.value
    try:
        assert item.suggested_filename == "evidarium-references-agreed." + extension
        assert item.failure() is None
        text = item.path().read_text(encoding="utf-8-sig")
    finally:
        item.delete()
    assert all(token not in text for token in (PRIVATE, WHY, *TITLES[:2], "example.org/stations"))
    assert re.findall(r"10\.99999/qa-rail-\d+", text) == ["10.99999/qa-rail-2"]
    if extension == "ris":
        assert len(re.findall(r"^TY  - ", text, re.M)) == 1
        assert re.findall(r"^TI  - (.+)$", text, re.M) == [TITLES[2]]
        assert not re.search(r"^(?:AB|N1|N2)  - ", text, re.M)
        assert text.rstrip().endswith("ER  -")
    else:
        assert len(re.findall(r"^@\w+\{", text, re.M)) == 1
        assert re.findall(r"^\s*title\s*=\s*\{(.+)\},?$", text, re.M) == [TITLES[2]]
        assert not re.search(r"^\s*(?:note|annote|abstract|comment)\s*=", text, re.M | re.I)


def settle_and_export(page, lang, earlier):
    choice, reason = page.locator("#peer-choice"), page.locator("#peer-reason")
    record = button(page, label(lang, "Record resolution", "حفظ قرار الحسم"))
    jump = page.locator("#peer-next-unresolved")
    ris, bib = page.locator("#peer-agreed"), page.locator("#peer-agreed-bibtex")
    pending, error = page.locator("#peer-pending"), page.locator("#peer-error")
    # Same peer, backup, key and number of outcomes. Change the reason only,
    # then the decision only. The genuine older report must not replace either.
    for vote, explanation in [("include", WHY + " Revised"), ("exclude", WHY)]:
        choice.select_option(vote)
        reason.fill(explanation)
        expect(page.locator("#peer-verify")).to_be_disabled()
        expect(jump).to_be_disabled()
        record.click()
        expect(error).to_have_count(0)
        attach(page, "#peer-verify", REPORT, earlier)
        expect(error).to_contain_text(label(lang, "Report does not match", "التقرير غير مطابق"))
        expect(choice).to_have_value(vote)
        expect(reason).to_have_value(explanation)
        expect(pending).to_be_visible()
        expect(ris).to_be_disabled()
        expect(bib).to_be_disabled()

    # Jump from the agreements filter to the one outstanding uncertain record.
    # Move focus before the next frame, as a fast keyboard user can do.
    # Locator.press would refocus the button, concealing delayed focus theft.
    expect(jump).to_be_enabled()
    page.locator("#peer-filter").evaluate("""async select => {
        select.focus();
        select.value = "same";
        select.dispatchEvent(new Event("change", {bubbles: true}));
        document.getElementById("peer-next-unresolved").focus();
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    }""")
    expect(page.locator("#peer-paper")).to_contain_text(TITLES[1])
    expect(jump).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#peer-filter")).to_have_value("review")
    expect(page.locator("#peer-paper")).to_be_focused()
    expect(page.locator("#peer-paper")).to_contain_text(TITLES[2])
    choice.select_option("exclude")
    reason.fill(PRIVATE + " no weekend schedule")
    record.click()
    expect(jump).to_be_disabled()
    expect(page.locator("#peer-agreed-note")).to_contain_text(
        label(lang, "All references were excluded", "استُبعدت كل المراجع")
    )
    expect(ris).to_be_disabled()
    expect(bib).to_be_disabled()
    page.locator("#peer-remove").click()
    expect(jump).to_be_enabled()
    expect(choice).to_have_value("")
    expect(reason).to_have_value("")
    choice.select_option("include")
    reason.fill(PRIVATE + " weekend schedule confirmed")
    record.click()
    expect(jump).to_be_disabled()
    check_agreed_file(page, ris, "ris")
    check_agreed_file(page, bib, "bib")
    expect(pending).to_be_visible()

    # Check that reopening a settled inclusion invalidates both lists and
    # that the previous complete report cannot silently finish it again.
    current = download(page, page.locator("#peer-report"), REPORT)
    assert [r["resolution"] and r["resolution"]["decision"] for r in current["rows"]] == [
        "exclude", None, "include",
    ]
    verify_report(page, lang, current)
    page.locator("#peer-remove").click()
    expect(ris).to_be_disabled()
    expect(bib).to_be_disabled()
    attach(page, "#peer-verify", REPORT, current)
    expect(error).to_contain_text(label(lang, "Report does not match", "التقرير غير مطابق"))
    expect(choice).to_have_value("")
    expect(pending).to_be_visible()
    partial = download(page, page.locator("#peer-report"), REPORT)
    assert partial["rows"][2]["resolution"] is None
    verify_report(page, lang, partial)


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
    expect(page.locator("#peer-verify")).to_be_disabled()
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
    filters = page.locator("#peer-filter")
    filters.focus()
    filters.select_option("same")
    expect(page.locator("#peer-paper")).to_contain_text(TITLES[1])
    expect(filters).to_be_focused()
    expect(choice).to_have_count(0)
    report = download(page, page.locator("#peer-report"), REPORT)
    check_private_fields(report)
    assert report["peerFingerprint"] == packet["fingerprint"]
    assert report["format"] == "evidarium.comparison.v2"
    assert set(report) == {"format", "peerFingerprint", "localFingerprint", "rows", "fingerprint"}
    assert all(re.fullmatch(r"[0-9a-f]{64}", report[k]) for k in ("fingerprint", "localFingerprint"))
    assert {r["key"] for r in report["rows"]} == {d["key"] for d in packet["decisions"]}
    assert [(r["record"], r["here"], r["other"], r["status"]) for r in report["rows"]] == [
        ("1", "include", "exclude", "conflict"),
        ("2", "exclude", "exclude", "same"),
        ("3", "uncertain", "include", "uncertain"),
    ]
    assert [r["resolution"] for r in report["rows"]] == [
        {"decision": "include", "rationale": WHY}, None, None,
    ]
    # A browser can discard a requested download. Discard warnings must
    # survive it until a saved, matching report has actually been checked.
    expect(page.locator("#peer-pending")).to_be_visible()
    page.once("dialog", keep)
    page.locator("#peer-close").click()
    assert prompts == ["confirm", "confirm"]
    expect(dialog).to_be_visible()
    legacy = {
        "format": "evidarium.comparison.v1", "peerFingerprint": packet["fingerprint"],
        "rows": report["rows"],
    }
    attach(page, "#peer-verify", REPORT, legacy)
    expect(page.locator("#peer-error")).to_contain_text(
        label(lang, "Older reports cannot be verified", "لا يمكن التحقّق من التقارير القديمة")
    )
    expect(page.locator("#peer-legacy")).to_have_count(0)
    expect(page.locator("#peer-pending")).to_be_visible()
    verify_report(page, lang, report)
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
    # Older plain reports cannot establish the saved revision. Inspect without
    # taking over the current resolution or marking an item as resolved.
    attach(fresh, "#peer-resume", REPORT, legacy)
    panel = fresh.locator("#peer-legacy")
    expect(panel).to_be_visible()
    expect(panel).to_be_focused()
    expect(fresh.locator("#peer-legacy-title")).to_be_in_viewport()
    expect(panel).to_contain_text(label(other, "Read only", "للقراءة فقط"))
    fresh.locator("#peer-legacy-review").click()
    expect(fresh.locator("#peer-former")).to_contain_text(WHY)
    expect(fresh.locator("#peer-choice")).to_have_value("")
    expect(fresh.locator("#peer-reason")).to_have_value("")
    assert all(r["resolution"] is None for r in download(fresh, fresh.locator("#peer-report"), REPORT)["rows"])
    fresh.locator("#peer-legacy-dismiss").click()
    expect(panel).to_have_count(0)
    expect(fresh.locator("#peer-former")).to_have_count(0)
    attach(fresh, "#peer-resume", REPORT, report)
    expect(fresh.locator("#peer-reason")).to_have_value(WHY)
    expect(fresh.locator("#peer-choice")).to_have_value("include")
    expect(fresh.locator("#peer-notice")).to_have_text(re.compile(label(other, "Report restored", "استُعيد التقرير")))
    assert download(fresh, fresh.locator("#peer-report"), REPORT) == report

    altered = json.loads(json.dumps(report))
    altered["rows"][0]["resolution"]["decision"] = "exclude"
    attach(fresh, "#peer-resume", REPORT, altered)
    alert = fresh.get_by_role("dialog").get_by_role("alert")
    expect(alert).to_contain_text(label(other, "Cannot open this report", "تعذّر فتح التقرير"))
    assert download(fresh, fresh.locator("#peer-report"), REPORT) == report
    settle_and_export(fresh, other, report)
    fresh.locator("#peer-close").click()
    assert backup(fresh, other) == here
    assert backup(colleague, other) == there

    # Return to exactly the same vote label, but for a different reason. The
    # previous comparison must not resume silently against the revised review.
    save = fresh.locator('#solo-queue form button[type="submit"]')
    for decision, reason in [("exclude", "Timetable withdrawn"), ("include", "Corrected timetable")]:
        fresh.locator("#solo-picker").select_option("1")
        fresh.locator(f'input[name="decision"][value="{decision}"]').check()
        fresh.locator("#solo-reason").fill(reason)
        save.click()
        expect(save).to_be_disabled()
    revised = backup(fresh, other)
    assert len(revised["history"]) == len(here["history"]) + 2
    assert revised["history"][-1]["reason"] == "Corrected timetable"
    attach(fresh, "#peer-import", PEER, packet)
    attach(fresh, "#peer-verify", REPORT, report)
    expect(alert).to_contain_text(label(other, "reasons have changed", "تغيّرت قرارات الفرز"))
    attach(fresh, "#peer-resume", REPORT, report)
    expect(alert).to_contain_text(label(other, "Reopen the exact backup", "افتح النسخة الاحتياطية"))
    expect(alert).to_contain_text(label(other, "reasons have changed", "تغيّرت قرارات الفرز"))
    expect(fresh.locator("#peer-choice")).to_have_value("")
    expect(fresh.locator("#peer-reason")).to_have_value("")
    clean = download(fresh, fresh.locator("#peer-report"), REPORT)
    assert clean["localFingerprint"] != report["localFingerprint"]
    assert all(r["resolution"] is None for r in clean["rows"])
    assert "Corrected timetable" not in json.dumps(clean)
    fresh.locator("#peer-close").click()
    assert backup(fresh, other) == revised
    check_language(fresh, other)
    check_layout(fresh)


STARTER = "evidarium-reviewer-start.json"


def finish_timetable_review(page, lang, first_vote):
    expect(page.locator("#solo-reason")).to_be_enabled()
    save = page.locator('#solo-queue form button[type="submit"]')
    for number, vote in enumerate((first_vote, "exclude"), start=1):
        page.locator("#solo-picker").select_option(str(number))
        expect(page.locator("#solo-paper-heading")).to_have_text(TITLES[number - 1])
        page.locator(f'input[name="decision"][value="{vote}"]').check()
        page.locator("#solo-reason").fill(f"{PRIVATE} {lang} {number} {vote}")
        save.click()
        expect(save).to_be_disabled()
    result = backup(page, lang)
    assert [row["decision"] for row in result["history"]] == [first_vote, "exclude"]
    assert all(row["reason"].startswith(f"{PRIVATE} {lang} ") for row in result["history"])
    return result


def inspect_materials(panel, expected):
    preview = panel.locator(".start-preview")
    expect(preview.locator("dd")).to_have_text([expected["question"], expected["criteria"]])
    preview.locator("summary").click()
    for index, record in enumerate(expected["records"]):
        preview.locator("select").select_option(index=index)
        expect(preview.locator("p[dir=auto]")).to_have_text(record["title"])
        assert json.loads(preview.locator("pre").inner_text()) == record


def test_reviewer_starter(page, lang, new_page):
    other = "ar" if lang == "en" else "en"
    question = "How often do weekend trains run?"
    criteria = "Include studies comparing weekday and weekend departure times."
    citations = [
        {
            "type": "article-journal", "title": TITLES[i], "DOI": f"10.99999/qa-rail-{i}",
            "author": [{"literal": "Fictional Transit Observatory"}],
            "issued": {"date-parts": [[2022 + i]]},
        }
        for i in range(2)
    ]
    full = [
        dict(citations[0], URL="https://example.org/transit/weekends",
             abstract="We compared weekday and weekend departures at twelve stations over six weeks."),
        dict(citations[1], URL="https://example.org/transit/platforms",
             abstract="أحصينا عدد الأرصفة المتاحة في عشر محطات خلال شهر واحد."),
    ]
    open_review(page, lang, "solo")
    upload(page, [dict(row, note=PRIVATE + " personal note") for row in full])
    button(page, label(lang, "Import references", "استيراد المراجع")).click()
    page.locator("#solo-question").fill(question)
    page.locator("#solo-criteria").fill(criteria)
    button(page, label(lang, "Save criteria", "حفظ المعايير")).click()
    original = finish_timetable_review(page, lang, "include")
    assert all(PRIVATE in row["note"] for row in original["records"])
    expect(page.locator("#starter-open")).to_have_count(0)

    panel = page.locator("#reviewer-start")
    panel.locator(":scope > summary").click()
    abstracts, links = panel.locator("#start-abstracts"), panel.locator("#start-links")
    expect(abstracts).not_to_be_checked()
    expect(links).not_to_be_checked()
    warning = label(lang, "Both reviewers must open", "على كل مراجع فتح")
    expect(panel.locator("#start-rule")).to_contain_text(warning)
    panel.locator("#start-preview").click()
    clean = {"format": "evidarium.reviewer-start.v1", "question": question,
             "criteria": criteria, "records": citations}
    inspect_materials(panel, clean)
    assert download(page, panel.locator("#start-download"), STARTER) == clean

    # Changing either choice invalidates the old download. No notes, IDs or votes even with both.
    abstracts.check()
    expect(panel.locator("#start-download")).to_have_count(0)
    expect(panel.locator("#start-rule")).to_contain_text(warning)
    panel.locator("#start-preview").click()
    expect(panel.locator("#start-download")).to_be_visible()
    links.check()
    expect(panel.locator("#start-download")).to_have_count(0)
    expect(panel.locator("#start-rule")).to_contain_text(
        label(lang, "while you keep this review", "بينما تتابع مراجعتك الحالية")
    )
    panel.locator("#start-preview").click()
    inspect_materials(panel, dict(clean, records=full))
    check_layout(page)
    starter = download(page, panel.locator("#start-download"), STARTER)
    assert starter == dict(clean, records=full)
    assert backup(page, lang) == original

    colleague = new_page()
    open_review(colleague, other, "solo")
    field = colleague.locator("#starter-open")
    expect(field).to_be_enabled()
    save_here = button(colleague, label(other, "Save on this device", "الحفظ على هذا الجهاز"))
    confirm = colleague.locator("#review-confirm")
    blank = dict(starter, records=[dict(row, id=str(i)) for i, row in enumerate(full, start=1)])
    # Reject even well-formed files carrying history under a citation. Interleave valid
    # previews so a lingering alert from one rejection cannot satisfy the next check.
    disguised = [dict(full_row) for full_row in starter["records"]]
    disguised[1]["history"] = original["history"]
    for invalid in (dict(starter, history=original["history"]), dict(starter, records=disguised)):
        attach(colleague, "#starter-open", STARTER, invalid)
        expect(colleague.locator(".solo-status").get_by_role("alert")).to_contain_text(
            label(other, "Choose an original Evidarium reviewer starter", "اختر ملف بداية أصليًا")
        )
        expect(confirm).to_have_count(0)
        expect(colleague.locator("#solo-question")).to_have_value("")
        attach(colleague, "#starter-open", STARTER, starter)
        expect(confirm).to_be_focused()
        expect(save_here).to_be_disabled()
        expect(confirm.locator("h2")).to_have_text(
            label(other, "Start a separate review?", "بدء مراجعة منفصلة؟")
        )
        expect(colleague.locator(".solo-status").get_by_role("alert")).to_have_count(0)
        inspect_materials(confirm, blank)
        check_layout(colleague)
        if "history" in invalid:
            button(confirm, label(other, "Cancel", "إلغاء")).click()
            expect(field).to_be_focused()
            expect(save_here).to_be_enabled()
            expect(colleague.locator("#solo-question")).to_have_value("")
            expect(colleague.locator("#solo-queue")).to_have_count(0)
            # Even an unsaved question closes the starter route until deliberately cleared.
            colleague.locator("#solo-question").fill(PRIVATE + " unfinished question")
            expect(field).to_have_count(0)
            colleague.locator("#solo-question").fill("")
            expect(field).to_be_enabled()

    colleague.locator("#starter-confirm").click()
    expect(field).to_have_count(0)
    expect(colleague.locator("#peer-export")).to_be_disabled()
    assert backup(colleague, other) == dict(blank, format=original["format"], history=[])
    independent = finish_timetable_review(colleague, other, "exclude")
    packet = download(colleague, colleague.locator("#peer-export"), PEER)
    check_private_fields(packet)
    attach(page, "#peer-import", PEER, packet)
    expect(page.locator("#peer-paper")).to_contain_text(TITLES[0])
    report = download(page, page.locator("#peer-report"), REPORT)
    check_private_fields(report)
    for item in (packet, report):
        text = json.dumps(item, ensure_ascii=False)
        assert all(s not in text for s in (question, criteria, full[0]["abstract"], "example.org"))
    assert report["peerFingerprint"] == packet["fingerprint"]
    assert [(r["record"], r["here"], r["other"], r["status"]) for r in report["rows"]] == [
        ("1", "include", "exclude", "conflict"),
        ("2", "exclude", "exclude", "same"),
    ]
    page.locator("#peer-close").click()

    # A starter is never a personal backup. Even the restore route cannot overwrite work.
    upload(page, starter, STARTER, backup=True)
    expect(page.locator(".solo-status").get_by_role("alert")).to_contain_text(
        label(lang, "Choose a valid Evidarium solo backup", "اختر نسخة احتياطية صالحة")
    )
    expect(page.locator("#review-confirm")).to_have_count(0)
    assert backup(page, lang) == original
    assert backup(colleague, other) == independent
    check_language(colleague, other)
    check_language(page, lang)
