"""Check consent, recovery, write conflicts and loss of browser storage."""

from playwright.sync_api import expect

from support import button, download, open_review, upload


def test_recover_draft_only_with_consent(page, lang):
    def label(en, ar):
        return ar if lang == "ar" else en

    open_review(page, lang, "solo")
    context = page.context
    draft = label("Compare weekday routes", "مقارنة رحلات أيام العمل")
    page.locator("#solo-question").fill(draft)
    # Closing a temporary session must not create a recoverable draft.
    page.close()
    page = context.new_page()
    open_review(page, lang, "solo")
    question = page.locator("#solo-question")
    expect(question).to_have_value("")
    button(page, label("Save on this device", "الحفظ على هذا الجهاز")).click()
    expect(page.locator(".solo")).to_have_attribute("data-mode", "local")
    question.fill(draft)
    expect(page.locator(".solo-status")).to_contain_text(
        label("Draft saved on this device", "حُفظت المسودة على هذا الجهاز")
    )

    later = page.context.new_page()
    open_review(later, lang, "solo")
    expect(later.locator("#solo-question")).to_have_value("")
    button(later, label("Resume saved review", "استئناف المراجعة المحفوظة")).click()
    expect(later.locator("#solo-question")).to_have_value(draft)
    expect(later.locator("#solo-criteria")).to_have_value("")
    button(later, label("Stop saving here", "إيقاف الحفظ هنا")).click()
    button(later, label("Remove local copy", "إزالة النسخة المحلية")).click()
    expect(later.locator(".solo")).to_have_attribute("data-mode", "temporary")
    expect(later.locator("#solo-question")).to_have_value(draft)
    fresh = page.context.new_page()
    open_review(fresh, lang, "solo")
    expect(fresh.locator("#solo-question")).to_have_value("")
    expect(button(fresh, label("Save on this device", "الحفظ على هذا الجهاز"))).to_be_visible()


def test_stale_tab_cannot_replace_a_newer_decision(page, lang):
    def label(en, ar):
        return ar if lang == "ar" else en

    def export(tab):
        # The user selects the relevant tab before initiating a download.
        tab.bring_to_front()
        return download(
            tab,
            button(tab, label("Download backup", "تنزيل نسخة احتياطية")),
            "evidarium-solo-backup.json",
        )

    def resume():
        tab = page.context.new_page()
        open_review(tab, lang, "solo")
        button(tab, label("Resume saved review", "استئناف المراجعة المحفوظة")).click()
        expect(tab.locator(".solo")).to_have_attribute("data-mode", "local")
        return tab

    open_review(page, lang, "solo")
    button(page, label("Save on this device", "الحفظ على هذا الجهاز")).click()
    expect(page.locator(".solo")).to_have_attribute("data-mode", "local")
    upload(page, [{"title": "Timetable comparison"}])
    button(page, label("Import references", "استيراد المراجع")).click()
    # Imports can move focus to the new reference on the next frame. Click the
    # question as a reader would before entering text with the keyboard.
    expect(page.locator(".solo-paper h2")).to_have_text("Timetable comparison")
    expect(page.locator("#solo-file")).to_be_enabled()
    question = page.locator("#solo-question")
    question.click()
    expect(question).to_be_focused()
    question.fill("Which routes?")
    page.locator("#solo-criteria").fill("Compare timetables.")
    expect(question).to_have_value("Which routes?")
    expect(page.locator("#solo-criteria")).to_have_value("Compare timetables.")
    button(page, label("Save criteria", "حفظ المعايير")).click()
    expect(page.locator("#solo-reason")).to_be_enabled()
    original = export(page)
    stale = resume()
    assert export(stale) == original

    page.locator('input[value="include"]').check()
    page.locator("#solo-reason").fill("Newer decision")
    expect(page.locator(".solo-status")).to_contain_text(
        label("Draft saved on this device", "حُفظت المسودة على هذا الجهاز")
    )
    # Downloading during an edit must never silently confirm the draft.
    assert export(page) == original
    save = label("Save decision", "حفظ القرار")
    button(page, save).click()
    expect(page.locator(".solo-desk progress")).to_have_attribute("value", "1")
    committed = export(page)
    assert [v["reason"] for v in committed["history"]] == ["Newer decision"]

    # The automatic draft checkpoint itself should reject the stale write.
    stale.locator("#solo-reason").fill("Stale note")
    expect(stale.locator(".solo")).to_have_attribute("data-mode", "conflict")
    expect(stale.locator(".solo-status")).to_contain_text(
        label("Another tab changed this review", "غيّرت نافذة أخرى المراجعة")
    )
    expect(stale.locator("#solo-reason")).to_have_value("Stale note")
    expect(stale.locator("#solo-reason")).to_be_disabled()
    expect(button(stale, save)).to_be_disabled()
    assert export(stale) == original
    assert export(resume()) == committed


def test_unavailable_storage_still_allows_backup(page, lang):
    # Reproduce a restricted browser profile without modifying the hosted site.
    page.add_init_script("""
        Object.defineProperty(window, "indexedDB", {
            get() { throw new DOMException("Unavailable", "SecurityError"); }
        });
    """)
    open_review(page, lang, "solo", mode="memory")
    expect(page.locator(".solo-status")).to_contain_text(
        "تخزين المتصفح غير متاح" if lang == "ar" else "Browser storage is unavailable"
    )
    upload(page, [{"title": "Station map"}])
    button(page, "استيراد المراجع" if lang == "ar" else "Import references").click()
    copy = download(
        page,
        button(page, "تنزيل نسخة احتياطية" if lang == "ar" else "Download backup"),
        "evidarium-solo-backup.json",
    )
    assert [record["title"] for record in copy["records"]] == ["Station map"]
