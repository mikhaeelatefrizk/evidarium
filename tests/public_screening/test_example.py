"""Guest decisions and the optional example answer must remain independent."""

import json

from playwright.sync_api import expect

from support import button, check_layout, download, open_review


def open_example(page, lang):
    def label(en, ar):
        return ar if lang == "ar" else en

    open_review(page, lang, "public-papers")
    expect(page.locator("main h1")).to_have_text(
        label("Public paper screening", "فرز الأوراق البحثية المنشورة")
    )
    expect(page.locator("progress")).to_have_attribute("max", "5")
    expect(page.locator("progress")).to_have_attribute("value", "0")
    expect(page.get_by_role("textbox")).to_have_value("")
    return label


def test_five_paper_review_and_exports(page, lang):
    label = open_example(page, lang)
    progress = page.locator("progress")
    reason = page.get_by_role("textbox", name=label("Reason for decision", "سبب القرار"))
    save = button(page, label("Save decision", "حفظ القرار"))
    review = button(page, label("Review JSON", "ملف المراجعة JSON"))

    button(page, label("Show example decision", "عرض القرار التوضيحي")).click()
    explanation = page.locator("#polaris-reference-text p")
    expect(explanation).to_be_visible()
    expect(explanation).to_have_attribute("lang", lang)
    expect(explanation).not_to_be_empty()
    expect(page.locator("input[type=radio]:checked")).to_have_count(0)
    expect(reason).to_have_value("")
    check_layout(page)
    initial = download(page, review, "evidarium-paper-screening.json")
    papers = initial["papers"]
    assert len(papers) == len({paper["pmid"] for paper in papers}) == 5
    assert all(p["reviewer"] is None and p["reference"]["reason"] for p in papers)
    assert initial["protocol"]["question"] and initial["protocol"]["criteria"]

    first = label("Practice A", "تدريب أ")
    revised = label("Practice B", "تدريب ب")
    expect(page.locator(".polaris-detail h2")).to_have_text(papers[0]["title"])
    page.get_by_role("radio", name=label("Uncertain", "غير محسوم"), exact=True).check()
    reason.fill("   ")
    expect(save).to_be_disabled()
    reason.fill(first)
    save.click()
    expect(progress).to_have_attribute("value", "1")
    page.get_by_role("radio", name=label("Exclude", "استبعاد"), exact=True).check()
    reason.fill(revised)
    save.click()
    expect(save).to_be_disabled()
    expect(progress).to_have_attribute("value", "1")

    # Filtering should advance through the remaining four distinct papers.
    page.get_by_role(
        "combobox", name=label("Filter by decision", "تصفية حسب القرار")
    ).select_option("unreviewed")
    for number, paper in enumerate(papers[1:], start=2):
        expect(page.locator(".polaris-detail h2")).to_have_text(paper["title"])
        expect(reason).to_have_value("")
        page.get_by_role("radio", name=label("Include", "إدراج"), exact=True).check()
        reason.fill(f"Example {number}")
        save.click()
        expect(progress).to_have_attribute("value", str(number))
    expect(page.locator(".polaris-detail h2")).to_have_text(label("Queue cleared", "القائمة فارغة"))
    check_layout(page)

    ledger = download(page, review, "evidarium-paper-screening.json")
    final = ledger["papers"]
    assert [p["reference"] for p in final] == [p["reference"] for p in papers]
    vote = final[0]["reviewer"]
    assert (vote["decision"], vote["reason"]) == ("exclude", revised)
    assert [(h["decision"], h["reason"]) for h in vote["history"]] == [("uncertain", first)]
    for number, paper in enumerate(final[1:], start=2):
        entry = paper["reviewer"]
        assert (entry["decision"], entry["reason"]) == ("include", f"Example {number}")

    csl = download(
        page,
        button(page, label("References CSL JSON", "ملف المراجع CSL JSON")),
        "evidarium-paper-references.csl.json",
    )
    assert [(r["PMID"], r["DOI"], r["title"]) for r in csl] == [
        (p["pmid"], p["doi"], p["title"]) for p in papers
    ]
    assert all("reviewer" not in r and "reference" not in r for r in csl)
    open_example(page, lang)
    expect(button(page, label("Save on this device", "حفظ على هذا الجهاز"))).to_be_visible()

    # Reopening is a separate, explicit step. A reference list cannot replace a review.
    page.locator(".example-file summary").click()
    field = page.locator("#example-review-file")

    def choose(data):
        field.set_input_files({
            "name": "review.json",
            "mimeType": "application/json",
            "buffer": json.dumps(data, ensure_ascii=False).encode("utf-8"),
        })

    choose(csl)
    expect(page.locator(".example-file [role=alert]")).to_be_visible()
    expect(page.locator(".example-preview")).to_have_count(0)
    choose(ledger)
    preview = page.locator(".example-preview")
    button(preview, label("Cancel", "إلغاء")).click()
    expect(progress).to_have_attribute("value", "0")
    choose(ledger)
    button(preview, label("Open in this tab", "فتح في هذه الصفحة")).click()
    expect(page.locator("#example-restored")).to_be_focused()
    expect(progress).to_have_attribute("value", "5")
    page.locator(".example-history summary").click()
    expect(page.locator(".example-history li p")).to_have_text([first, revised])
    assert download(page, review, "evidarium-paper-screening.json")["papers"] == final
    check_layout(page)


def test_saved_example_requires_explicit_resume(page, lang):
    label = open_example(page, lang)
    opt_in = button(page, label("Save on this device", "حفظ على هذا الجهاز"))
    resume = button(page, label("Resume saved example", "استئناف المثال المحفوظ"))
    saved_reason = label("Saved practice note", "ملاحظة تدريب محفوظة")
    opt_in.click()
    expect(opt_in).to_have_count(0)
    page.get_by_role("radio", name=label("Include", "إدراج"), exact=True).check()
    page.get_by_role("textbox").fill(saved_reason)
    button(page, label("Save decision", "حفظ القرار")).click()
    expect(page.locator("progress")).to_have_attribute("value", "1")

    open_example(page, lang)
    resume.click()
    expect(page.get_by_role("textbox")).to_have_value(saved_reason)
    expect(page.locator("progress")).to_have_attribute("value", "1")
    button(page, label("Start a fresh review", "بدء مراجعة جديدة")).click()
    expect(page.get_by_role("textbox")).to_have_value(saved_reason)
    button(page, label("Clear this review", "مسح هذه المراجعة")).click()
    expect(opt_in).to_be_visible()
    open_example(page, lang)
    expect(opt_in).to_be_visible()
