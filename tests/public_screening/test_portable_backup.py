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
