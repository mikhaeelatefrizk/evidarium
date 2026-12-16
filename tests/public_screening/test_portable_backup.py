"""Restore a frozen synthetic Windows export on a fresh guest profile.

The producer and consumer must not share a running app, device storage, or a
fixture generated on the receiving machine. A same-session round trip could
otherwise conceal a backwards-compatibility regression.
"""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

from playwright.sync_api import expect

from support import button, check_layout, download, open_review, upload

FIXTURE = Path(__file__).parent / "fixtures" / "synthetic-windows.json"
SHA256 = "9d87288fd0c97a1825b3e33fd2d62d52546e83ea12a5cd34b9417effe403b2d3"


def test_restore_synthetic_windows_backup(page, lang):
    def label(en, ar):
        return ar if lang == "ar" else en

    raw = FIXTURE.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SHA256
    original = json.loads(raw)
    assert original["format"] == "evidarium.solo.v2"
    assert all(record["title"].startswith("Synthetic ") for record in original["records"])
    assert len(original["history"]) == 3
    assert len(original["evidence"]) == 2

    open_review(page, lang, "solo")
    expect(page.locator(".solo-desk")).to_have_count(0)
    expect(page.locator("#solo-question")).to_have_value("")
    upload(page, raw, FIXTURE.name, backup=True)
    expect(page.locator(".solo-preview")).to_contain_text(original["question"])
    expect(page.locator(".solo-desk")).to_have_count(0)
    button(page, label("Confirm restore", "تأكيد الاستعادة")).click()

    progress = page.locator(".solo-desk progress")
    expect(progress).to_have_attribute("value", "2")
    expect(progress).to_have_attribute("max", "3")
    expect(page.locator(".solo-read strong")).to_have_text(original["question"])
    expect(page.locator(".solo-read p")).to_have_text(original["criteria"])
    picker = page.locator("#solo-picker")
    reason = page.locator("#solo-reason")
    for record, choice, revision in zip(
        original["records"], ("include", "exclude", None), (2, 1, None)
    ):
        picker.select_option(record["id"])
        expect(page.locator(".solo-paper h2")).to_have_text(record["title"])
        if choice:
            expect(page.locator(f'.solo-paper input[value="{choice}"]')).to_be_checked()
            expect(reason).to_have_value(original["history"][revision]["reason"])
        else:
            expect(page.locator('.solo-paper input[type="radio"]:checked')).to_have_count(0)
            expect(reason).to_have_value("")

    evidence = original["evidence"][-1]
    table = page.get_by_role("region", name=label("Evidence table", "جدول الأدلة"), exact=True)
    expect(table.locator("[data-evidence-row]")).to_have_count(1)
    item = table.locator('[data-evidence-row="1"]')
    expect(item.locator("h3")).to_have_text(original["records"][0]["title"])
    expect(item.locator("p")).to_have_text(evidence["finding"])
    item.locator("summary").click()
    expect(item.locator("dd")).to_have_text(
        [
            evidence["population"],
            evidence["method"],
            evidence["finding"],
            evidence["limitations"],
            label("Abstract · text matched", "الملخّص · نص مطابق"),
            evidence["locator"],
            evidence["quote"],
        ]
    )
    check_layout(page)
    backup = button(page, label("Download backup", "تنزيل نسخة احتياطية"))
    assert download(page, backup, "evidarium-solo-backup.json") == original

    # A corrupt historical evidence revision must not replace the recovered review.
    damaged = deepcopy(original)
    damaged["evidence"][0]["quote"] = "Synthetic sentence absent from the abstract."
    upload(page, damaged, backup=True)
    expect(page.get_by_role("alert")).to_contain_text(
        label("current review is unchanged", "لم تتغير المراجعة الحالية")
    )
    expect(page.locator(".solo-preview")).to_have_count(0)
    assert download(page, backup, "evidarium-solo-backup.json") == original


GUIDED = FIXTURE.with_name("synthetic-guided-windows.json")
GUIDED_SHA256 = "136a5a807bb51ac775c1f7f78f15f97f779fbf4817ae3b0919de921a6b175222"


def read_report(page, control, filename, lang):
    """Inspect the downloaded document without navigating to it or executing its content."""
    with page.expect_download() as event:
        control.click()
    item = event.value
    try:
        assert item.suggested_filename == filename and item.failure() is None
        document = page.evaluate(
            """html => {
                const doc = new DOMParser().parseFromString(html, "text/html");
                return {
                    language: doc.documentElement.lang,
                    direction: doc.documentElement.dir,
                    text: doc.querySelector("main").textContent,
                    references: [...doc.querySelectorAll("ol > li")].map(
                        item => [item.querySelector("strong").textContent, item.textContent]
                    ),
                };
            }""",
            item.path().read_text(encoding="utf-8"),
        )
    finally:
        item.delete()
    assert document["language"] == lang
    assert document["direction"] == ("rtl" if lang == "ar" else "ltr")
    return document


def test_restore_guided_windows_backup(page, lang):
    def label(en, ar):
        return ar if lang == "ar" else en

    raw = GUIDED.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == GUIDED_SHA256
    saved = json.loads(raw)
    study = saved["study"]
    chapter = study["chapter"]
    # The entire original review, including timestamps, survived editing on Windows.
    assert {k: v for k, v in saved.items() if k != "study"} == json.loads(FIXTURE.read_bytes())
    assert saved["history"][-1]["revision"] == 3
    assert saved["evidence"][-1]["revision"] == 2
    assert chapter["results"].endswith("[1].")

    open_review(page, lang, "solo")
    expect(page.locator("#solo-question")).to_have_value("")
    upload(page, raw, GUIDED.name, backup=True)
    expect(page.locator("#review-confirm")).to_contain_text(saved["question"])
    expect(page.locator(".solo-desk")).to_have_count(0)
    button(page, label("Confirm restore", "تأكيد الاستعادة")).click()
    expect(page.locator(".solo-desk progress")).to_have_attribute("value", "2")
    page.locator("#guide-on").click()
    page.locator("#guide-step-5").click()
    expect(page.locator("#guide-step-5")).to_have_attribute("aria-current", "step")
    notes = ("summary", "limits", "next", "log")
    for field in notes:
        expect(page.locator("#guide-" + field)).to_have_value(study[field])
    page.locator("#chapter > summary").click()
    for field, value in chapter.items():
        expect(page.locator("#chapter-" + field)).to_have_value(value)
    first = saved["records"][0]
    latest = saved["evidence"][-1]
    expect(page.locator("#chapter-reference")).to_have_value(first["id"])
    expect(page.locator("#chapter-insert bdi")).to_have_text("[1]")
    evidence = page.locator(".chapter-cite details")
    evidence.locator("summary").click()
    expect(evidence.locator("p").first).to_have_text(latest["finding"])
    expect(evidence.locator("blockquote")).to_have_text(latest["quote"])
    check_layout(page)

    manuscript = read_report(page, page.locator("#chapter-download"), "evidarium-chapter.html", lang)
    report = read_report(page, page.locator("#guide-report"), f"evidarium-supervisor-{lang}.html", lang)
    assert all(value in manuscript["text"] for value in chapter.values())
    assert len(manuscript["references"]) == len(saved["records"])
    for (number, entry), record in zip(manuscript["references"], saved["records"]):
        assert number == f"[{record['id']}]"
        assert record["title"] in entry
    assert all(study[key] in report["text"] for key in notes)
    assert saved["history"][-1]["reason"] in report["text"]
    assert saved["history"][0]["reason"] not in report["text"]
    assert latest["finding"] in report["text"] and latest["quote"] in report["text"]
    assert saved["evidence"][0]["finding"] not in report["text"]
    assert download(page, page.locator("#guide-backup"), "evidarium-solo-backup.json") == saved

    # Corrupt only the chapter inside the otherwise valid review.
    page.locator("#guide-full").click()
    damaged = deepcopy(saved)
    damaged["study"]["chapter"]["results"] = ["Wrong field type"]
    upload(page, damaged, backup=True)
    expect(page.get_by_role("alert")).to_contain_text(
        label("current review is unchanged", "لم تتغير المراجعة الحالية")
    )
    expect(page.locator("#review-confirm")).to_have_count(0)
    backup = button(page, label("Download backup", "تنزيل نسخة احتياطية"))
    assert download(page, backup, "evidarium-solo-backup.json") == saved
