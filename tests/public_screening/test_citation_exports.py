"""Check the actual bibliography files from a temporary, bilingual personal review."""

import re

from playwright.sync_api import expect

from support import button, check_language, check_layout, download, open_review, upload

PRIVATE = "QZPRIVATE"
REFERENCES = [
    {
        "title": "Measuring station access",
        "type": "chapter",
        "author": [{"family": "Example", "given": "Alex"}],
        "container-title": "Transit handbook",
        "page": "12-25",
        "publisher": "Example Press",
    },
    {
        "title": "جداول القطارات المسائية",
        "type": "thesis",
        "author": [{"literal": "فريق النقل"}],
        "genre": "Master's thesis",
    },
    {
        "title": "A suburban timetable",
        "type": "article-journal",
        "author": [{"literal": "Transit group"}],
        "container-title": "Transit Journal",
    },
]


def bibliography(page, control, filename):
    expect(control).to_be_enabled()
    with page.expect_download() as event:
        control.click()
    item = event.value
    try:
        assert item.suggested_filename == filename
        assert item.failure() is None
        text = item.path().read_text(encoding="utf-8-sig")
        assert PRIVATE not in text
        return text.strip().split("\n\n")
    finally:
        item.delete()


def check_files(bib, ris, numbers):
    # These fixtures have one author and single-line fields. Check each record
    # independently, so a correct title paired with another DOI cannot pass.
    assert len(bib) == len(ris) == len(numbers)
    keys = set()
    for number, entry, record in zip(numbers, bib, ris):
        title = REFERENCES[number - 1]["title"]
        author = ["Example, Alex", "فريق النقل", "Transit group"][number - 1]
        doi = f"10.99999/qa-rail-{number}"
        year = str(2020 + number)
        lines = entry.splitlines()
        header = re.fullmatch(r"@(\w+)\{([^,\s]+),", lines[0])
        assert header, lines[0]
        kind, key = header.groups()
        assert key not in keys
        keys.add(key)
        assert lines[-1] == "}"
        fields = {}
        for line in lines[1:-1]:
            field = re.fullmatch(r"\s*(\w+)\s*=\s*\{(.*)\},?", line)
            assert field, line
            name, value = field.groups()
            assert name.lower() not in fields
            fields[name.lower()] = value
        bib_author = author if number == 1 else "{" + author + "}"
        assert fields["title"] == title and fields["author"] == bib_author
        assert fields["year"] == year and fields["doi"] == doi
        assert not {"abstract", "note", "annote", "comment"} & fields.keys()
        if number == 1:
            assert kind == "incollection" and fields["booktitle"] == "Transit handbook"
            assert "journal" not in fields
        elif number == 2:
            assert kind == "misc" and fields["howpublished"] == "Master's thesis"
        else:
            assert kind == "article" and fields["journal"] == "Transit Journal"

        tags = record.splitlines()
        assert tags[0] == "TY  - " + ["CHAP", "THES", "JOUR"][number - 1]
        assert tags[-1] == "ER  -"
        values = dict(line.split("  - ", 1) for line in tags[1:-1])
        assert len(values) == len(tags) - 2
        assert values["TI"] == title and values["AU"] == author
        assert values["PY"] == year and values["DO"] == doi
        assert not {"AB", "N1", "N2"} & values.keys()


def test_citation_exports(page, lang):
    def label(en, ar):
        return ar if lang == "ar" else en

    open_review(page, lang, "solo")
    records = [
        dict(
            source,
            DOI=f"10.99999/QA-RAIL-{i}",
            issued={"date-parts": [[2020 + i]]},
            abstract=f"{PRIVATE} abstract {i}",
            note=f"{PRIVATE} note {i}",
        )
        for i, source in enumerate(REFERENCES, 1)
    ]
    upload(page, records)
    button(page, label("Import references", "استيراد المراجع")).click()
    section = page.locator("#solo-bibliography")
    scope = section.get_by_label(label("References to export", "المراجع المطلوب تصديرها"))
    bibtex = button(section, label("Download BibTeX", "تنزيل BibTeX"))
    ris = button(section, label("Download RIS", "تنزيل RIS"))
    status = section.get_by_role("status")
    expect(scope).to_have_value("all")
    scope.select_option("included")
    expect(status).to_be_visible()
    expect(bibtex).to_be_disabled()
    expect(ris).to_be_disabled()
    scope.select_option("all")
    expect(status).to_have_count(0)

    page.locator("#solo-question").fill(PRIVATE + " question")
    page.locator("#solo-criteria").fill(PRIVATE + " criteria")
    button(page, label("Save criteria", "حفظ المعايير")).click()
    reason = page.locator("#solo-reason")
    picker = page.locator("#solo-picker")
    save = page.locator('#solo-queue form button[type="submit"]')
    expect(reason).to_be_enabled()
    for revision, (number, vote) in enumerate([(1, "include"), (2, "include"), (1, "exclude")], 1):
        picker.select_option(str(number))
        expect(page.locator("#solo-paper-heading")).to_have_text(REFERENCES[number - 1]["title"])
        page.locator(f'input[name="decision"][value="{vote}"]').check()
        reason.fill(f"{PRIVATE} reason {revision}")
        save.click()
        expect(save).to_be_disabled()

    # Prove that all private fields are in the source before checking their absence.
    backup = button(page, label("Download backup", "تنزيل نسخة احتياطية"))
    before = download(page, backup, "evidarium-solo-backup.json")
    assert PRIVATE in before["question"] and PRIVATE in before["criteria"]
    assert len(before["records"]) == 3
    assert all(PRIVATE in r["abstract"] and PRIVATE in r["note"] for r in before["records"])
    assert [r["decision"] for r in before["history"]] == ["include", "include", "exclude"]
    assert all(PRIVATE in r["reason"] for r in before["history"])

    # A pending exclusion must leave the saved inclusion in both bibliographies.
    picker.select_option("2")
    exclude = page.locator('input[name="decision"][value="exclude"]')
    exclude.check()
    reason.fill(PRIVATE + " unsaved")
    for selection, numbers in [("all", [1, 2, 3]), ("included", [2])]:
        scope.select_option(selection)
        filename = "evidarium-references-" + selection
        check_files(
            bibliography(page, bibtex, filename + ".bib"),
            bibliography(page, ris, filename + ".ris"),
            numbers,
        )
        expect(scope).to_have_value(selection)
        expect(picker).to_have_value("2")
        expect(exclude).to_be_checked()
        expect(reason).to_have_value(PRIVATE + " unsaved")
    assert download(page, backup, "evidarium-solo-backup.json") == before
    save.click()
    expect(status).to_be_visible()
    expect(bibtex).to_be_disabled()
    expect(ris).to_be_disabled()
    check_language(page, lang)
    check_layout(page)
