# Public screening browser tests

These tests exercise the deployed [personal review](https://evidarium.mikhaeelatef.chatgpt.site/screening/solo?lang=en) and [five-paper example](https://evidarium.mikhaeelatef.chatgpt.site/screening/public-papers?lang=ar). Each case runs in English and Arabic. The browser starts in the opposite language so a broken language link cannot pass by falling back to the device default.

## Run a check

After publishing an Evidarium update, open [Public screening in GitHub Actions](https://github.com/mikhaeelatefrizk/evidarium/actions/workflows/public-screening.yml), choose **Run workflow**, select the branch and run it. Check the three browser jobs. A Sites deployment alone does not trigger a GitHub event.

The workflow also runs for pull requests and pushes to main that change this folder, its workflow or the root README. It uses standard Linux runners in a public repository, needs no account credentials for Evidarium and retains no browser downloads. Existing cross-platform runtime checks still run. Changes confined to the browser suite and its documentation or wiring do not need the separate scientific engines.

For a local run, use Python 3.11 or later in a fresh virtual environment. Run these commands from the repository root with internet access.

```sh
python -m pip install -r tests/public_screening/requirements.txt
python -m playwright install chromium firefox webkit
python -m pytest tests/public_screening -v --tb=short
```

Linux hosts may also need Playwright's system libraries. The workflow uses `python -m playwright install --with-deps` on a clean runner. To narrow a local run, append `-k "webkit and ar and screen_revise"` for the Arabic recovery journey, `-k "stale_tab"` for concurrent edits or `-k "portable_backup"` for all twelve fresh-profile restores across both Windows exports.

## What a pass means

| Scenario | Evidence |
| --- | --- |
| Personal review | Preview and cancel RIS, skip duplicate records within a file and across formats, import CSL JSON, require criteria and reasons, change language with edits in progress, lock criteria after the first decision and inspect filters and history. |
| Guided practice | At 390 × 690, check that the prefilled plan focuses the criteria heading, keeps Save fully in view and lets Tab reach the editable question before importing three papers. |
| File limits | Accept exactly 1 MiB of valid UTF-8 JSON and five batches of 200 records. Reject one extra byte, a 201st record in one file, a 1,001st record in the review, malformed RIS and invalid JSON records. Compare the saved review after rejection. |
| Windows backup recovery | Start with an empty profile. Preview the synthetic Windows export, restore all three decision states and inspect the matched excerpt and both evidence revisions. Reject a corrupted historical excerpt and confirm the recovered backup remains unchanged. |
| Guided Windows backup recovery | Restore the saved report notes, chapter and bracketed citation. Inspect the actual chapter and supervisor HTML exports, then reject a damaged chapter and verify that every saved field remains intact. |
| Portable records | Read actual backup, decisions and CSL downloads. Search across Arabic titles, year and DOI, then check that filtering leaves every row in Decisions CSV. Compare titles, decisions, reasons, timestamps and revisions. Restore in an isolated profile using the other language and check full equality. Damaged backups and interchange files must leave existing work intact. |
| Browser storage | Verify temporary sessions, explicit save and resume, draft recovery and removal, protection from stale tab writes and backup when browser storage is unavailable. |
| Five-paper example | Reveal an illustrative answer without recording it as the reader's choice, revise a decision, finish the queue, compare both exports and verify opt-in, resume and reset. Reject a reference list as a review, cancel the preview, then reopen the review file and compare every decision and revision. |

The desktop Chromium, tablet-width Firefox and phone-width WebKit runs use disposable profiles. They check reading direction, language, dark theme, page errors and horizontal overflow. They simulate viewport sizes and do not establish physical device coverage.

The fixed [synthetic backup](fixtures/synthetic-windows.json) was downloaded from an anonymous Chromium session on Windows using the personal screening interface. It contains invented station observations in English and Arabic, one included reference, one excluded reference, one unreviewed reference and a revised evidence note. Each receiver starts with a fresh profile and loads the same file. The test checks its SHA-256 digest before import and compares every field of the restored backup, including timestamps and revision history. Keep the original fixture so future releases continue to check compatibility.

The [guided Windows backup](fixtures/synthetic-guided-windows.json) started with the same synthetic file. A fresh Windows Chromium session restored it, opened guided review, entered bilingual report notes and a chapter, inserted citation [1] through the reference picker, saved the changes and downloaded the backup. The test verifies that the original references and all dated revisions are intact. It also checks that the new chapter cites the first reference and the supervisor report uses the latest decision and evidence note. The receiving browser never generates either fixture.

Personal review data is invented. The five-paper example uses the site's public citations with practice decisions. The browser blocks service workers, WebSockets and unexpected traffic. Only the two guest pages and their static resources are requested. The hosting provider's optional challenge script is excluded. Only the shared frame stylesheet and navigation script accept the exact cache revision in the request allowlist. When either URL changes, confirm the deployed resource and update that pair in the test. Unexpected application requests fail the test. This is a regression check for observed requests, not a security audit.

A failing job identifies the browser, language and failed step. Check the reported page status, translated label, import or downloaded field before updating an expectation. A connection failure or a sign-in interstitial leaves the live journey unverified. No test creates accounts, requests team access or evaluates scientific conclusions.
