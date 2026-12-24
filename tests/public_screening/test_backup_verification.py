"""A download request alone cannot establish that a personal backup is recoverable."""

import json

from playwright.sync_api import expect

from support import button, check_language, check_layout, download, open_review, upload


def expect_warning(page, active):
    # Check the cancelable event contract. Browser policies govern whether
    # the user sees an actual navigation prompt, especially on mobile.
    page.wait_for_function(
        """active => !window.dispatchEvent(
            new Event('beforeunload', {cancelable:true})
        ) === active""",
        arg=active,
    )


def test_verify_downloaded_backup(page, lang):
    def label(en, ar):
        return ar if lang == "ar" else en

    open_review(page, lang, "solo")
    upload(page, [{"title": "Train access · محطة القطار", "note": 'Platform: "two"'}])
    button(page, label("Import references", "استيراد المراجع")).click()
    page.locator("#solo-question").fill("How often do weekend trains run?")
    page.locator("#solo-criteria").fill("Timetables only · جداول المواعيد")
    button(page, label("Save criteria", "حفظ المعايير")).click()
    save = page.locator('#solo-queue form button[type="submit"]')
    export = button(page, label("Download backup", "تنزيل نسخة احتياطية"))
    check = page.locator("#solo-verify")
    state = page.locator("#solo-verify-status")
    expect(check).to_have_accessible_name(label("Verify backup", "التحقّق من النسخة الاحتياطية"))
    verified = label("Backup verified.", "تم التحقّق من النسخة الاحتياطية.")
    requested = label("Download requested.", "طُلب التنزيل.")
    different = label("Backup does not match.", "النسخة الاحتياطية غير مطابقة.")
    invalid = label("Could not verify this file.", "تعذّر التحقّق من الملف.")
    filename = "evidarium-solo-backup.json"

    def verify(data, result):
        raw = data if isinstance(data, str) else json.dumps(data, sort_keys=True, ensure_ascii=False)
        expect(check).to_be_enabled()
        check.set_input_files({"name": filename, "mimeType": "application/json", "buffer": raw.encode()})
        expect(state).to_contain_text(result)

    def vote(choice, why):
        page.locator("#solo-picker").select_option("1")
        page.locator(f'input[name="decision"][value="{choice}"]').check()
        page.locator("#solo-reason").fill(why)
        expect(check).to_be_disabled()
        save.click()
        expect(save).to_be_disabled()
        expect(check).to_be_enabled()
        expect_warning(page, True)

    vote("include", "Railway reports only")
    previous = download(page, export, filename)
    expect(state).to_contain_text(requested)
    expect_warning(page, True)
    verify(previous, verified)
    expect_warning(page, False)
    vote("exclude", "تعديل بعد قراءة الجدول")
    expect(state).not_to_contain_text(verified)
    # Prevent just the next generated anchor from starting a transfer.
    page.evaluate("""() => {
      function stop(e) {
        if (!e.target.closest('a[download]')) return;
        e.preventDefault();
        document.removeEventListener('click', stop, true);
        document.documentElement.dataset.cancelledDownload = 'yes';
      }
      document.addEventListener('click', stop, true);
    }""")
    export.click()
    expect(page.locator("html")).to_have_attribute("data-cancelled-download", "yes")
    expect(state).to_contain_text(requested)
    expect_warning(page, True)
    current = download(page, export, filename)
    assert len(current["history"]) == 2
    assert previous["history"] == current["history"][:1]
    verify(previous, different)
    expect_warning(page, True)
    changed = json.loads(json.dumps(current))
    changed["history"][0]["reason"] = "Different earlier explanation"
    verify(changed, different)
    expect_warning(page, True)
    verify("{", invalid)
    expect_warning(page, True)
    duplicate = '{"question":"ignore me",' + json.dumps(current)[1:]
    verify(duplicate, different)
    expect_warning(page, True)
    assert download(page, export, filename) == current
    verify(current, verified)
    expect_warning(page, False)
    expect(page.locator(".solo")).to_have_attribute("data-mode", "temporary")
    assert download(page, export, filename) == current
    expect(state).to_contain_text(requested)
    expect_warning(page, True)
    verify(current, verified)
    expect_warning(page, False)
    check_language(page, lang)
    check_layout(page)
