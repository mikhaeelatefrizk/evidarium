# Evidarium

[![Release checks](https://github.com/mikhaeelatefrizk/evidarium/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/mikhaeelatefrizk/evidarium/actions/workflows/verify.yml) · [Latest companion release](https://github.com/mikhaeelatefrizk/evidarium/releases/latest) · [Hosted site checks](https://github.com/mikhaeelatefrizk/evidarium/actions/workflows/public-screening.yml)

**Screen references in English or Arabic.** Review titles and abstracts, record your reasons and export your decisions. Individual screening is free and runs in your browser without sign-in.

[Screen my references](https://evidarium.mikhaeelatef.chatgpt.site/screening/solo?lang=en) · [افرز مراجعي](https://evidarium.mikhaeelatef.chatgpt.site/screening/solo?lang=ar) · [English guide](https://evidarium.mikhaeelatef.chatgpt.site/guide) · [الدليل بالعربية](https://evidarium.mikhaeelatef.chatgpt.site/guide-ar)

## What you can do on the [public site](https://evidarium.mikhaeelatef.chatgpt.site/)

- **Screen your own references.** Build an individual review of up to 1,000 references. Import RIS or CSL JSON in batches of up to 200 references and 1 MiB per file. Screening runs on your device. Choose **Save on this device** to keep a local copy when browser storage is available. Download a backup before clearing browser data or switching devices. Restore the backup to recover your decisions and evidence notes. You can also export your decisions or download references in CSL JSON.
- **[Start a guided review](https://evidarium.mikhaeelatef.chatgpt.site/screening/solo?lang=en&guide=masters).** Write a question, choose criteria, search selected databases and review coverage and failures for each index. Retry individual sources and download the search log.
- **[Search the web and archives](https://evidarium.mikhaeelatef.chatgpt.site/screening/solo?lang=en#web-discovery) · [البحث في الويب والأرشيفات](https://evidarium.mikhaeelatef.chatgpt.site/screening/solo?lang=ar#web-discovery).** Search Internet Archive records in the browser. Explore Marginalia, Mojeek, Wiby and YaCy. SearXNG and the original Stract require a trusted server. Mwmbl opens without sending terms. Record missing results and unavailable sources separately. Check the original before citing a lead.
- **[Research through Tor](https://evidarium.mikhaeelatef.chatgpt.site/screening/solo?lang=en#tor-research).** Save a scriptless search plan for Tor Browser. A separate optional Python tool checks an existing local Tor connection before requesting public HTTPS metadata from Europe PMC, Crossref journal articles and DataCite. Inspect the source and instructions before use. Onion search links require manual review. The plan and results can reveal your interests.
- **Review evidence.** Compare local PDF text with the original. Experimental scan recognition attempts simple printed Latin characters and digits. Correct drafts yourself and transcribe other scripts manually. The research brief can check a pasted quotation against an abstract. Sharing a public abstract with ChatGPT is optional and manual. Save the brief and PDF notes separately.
- **[Try the five-paper example](https://evidarium.mikhaeelatef.chatgpt.site/screening/public-papers?lang=en).** Compare your reasoning with illustrative decisions. The archived video shows three papers from an earlier team demonstration.
- **[Request team access](https://evidarium.mikhaeelatef.chatgpt.site/?lang=en#guided-pilot).** The free pilot gives approved teams one private project with up to 200 references. An approved owner may invite a verified colleague using a single-use link bound to their email. Two reviewers screen titles and abstracts independently. For included reports, they consult their own copies, record full-text decisions and locations, resolve disagreements and export the decision history. Send only the access request by email. Leave out research files and private information. Approval is separate from email verification.

The general research workspace remains closed. Hosted AI is disabled. Researchers make the screening decisions and remain responsible for checking the underlying evidence.

[Run the public screening tests](tests/public_screening/README.md) to check imports, saved decisions, backup recovery and the five-paper example in both languages. The tests open the hosted pages in temporary browser profiles and use invented data for personal reviews.

## Current release

The [local companion](https://github.com/mikhaeelatefrizk/evidarium/releases/latest) runs on your computer. The [public website](https://evidarium.mikhaeelatef.chatgpt.site/) provides free screening without installation. They have separate builds and a shared release check. See [how releases are verified](docs/delivery.md) and the [setup guide](docs/local-setup.md).

## Development history

This repository documents the broader **0.8 development release**, including its standalone local edition. The release history, technical details and verification results below describe that development work. They do not establish which features are available on the public site today or validate scientific conclusions. See the [release details](docs/release-0.8.md) and [historical Phase 1 scope](docs/phase-1-product.md).

## Release 0.8 — English and Arabic workspaces

The shared language control updated navigation, review forms, analysis displays, known errors, status notices and the guide. The Arabic interface used right-to-left layout. Language changes preserved unsaved project, protocol and manuscript text. Original research content and technical interchange fields kept their supplied values. HTML and Markdown manuscript exports supported the selected language.

The redesigned workspace added focused project actions, larger review panels and mobile keyboard navigation. The release record lists 138 JavaScript tests, 13 Python tests, independent bibliography readers, numerical fixtures, TypeScript, translation coverage, browser workflows and the Windows launcher. See [release 0.8](docs/release-0.8.md) for the scope of testing and remaining hosted-account, recovery and scientific-review requirements.

## Release 0.7 — independent screening

This release introduced independent review with two distinct accounts. Reviewers submitted locked decisions against saved evidence and criteria. Peer choices stayed hidden until both submitted. Agreement recorded an outcome. Disagreements required the owner to resolve them and record a reason. Prior decisions stayed in the record. English and Arabic forms, reviewer revocation and paginated archives were included. The single-user local edition did not provide independent reviewer identities.

The independent ledger was separate from older source labels and PRISMA counts. Project JSON was designed for interchange. Researchers needed to retain original files and the independent archive separately. The [workflow audit](docs/workflow-audit-0.7.md) identified live two-account acceptance and a hosted recovery drill as outstanding checks.

## Release 0.5 — references and writing

**Writing & references** introduced previewed RIS/CSL JSON imports, duplicate preservation, CSL JSON/RIS/BibTeX exports, a saved manuscript editor with citation insertion, numbered bibliography previews, revision conflict protection/history, HTML/Markdown exports, and a screening ledger retaining decisions from earlier stages. Interrupted uploads can be resumed by reselecting the original file after part-hash verification. These features were implemented in the development workspace without requiring model access.

The release passed 59 JavaScript checks and independent RIS/BibTeX reader checks. See [release 0.5](docs/release-0.5.md) for the evidence and limits. Hosted AI was disabled. The release did not establish a complete thesis environment or validate scientific judgment.

## Release 0.4 — website computation

The development website introduced CSV descriptive statistics, native REML/Knapp–Hartung meta-analysis, UTF-8 text extraction and PDF text extraction. It recorded input checksums, required task approval and retained provenance. Extracted passages supported exact-text evidence receipts. Results included tables, CSV/JSON exports and a downloadable meta-analysis forest plot.

Evidarium implemented the native meta-analysis in JavaScript. Twenty R/metafor reference cases passed the declared tolerance. A fixed-data server check covered CSV, BCG meta-analysis and two-page PDF parsing. That check did not validate private-account flows or scientific interpretation.

The development release limited CSV and text files to 1 MiB, CSV tables to 50,000 rows, 100 columns and 250,000 cells, and meta-analysis to 3–200 independent effects. PDF files were limited to 5 MiB and 50 pages. Extraction was limited to 200,000 characters. PDF reading covered text only and reported partial coverage. Hosted AI chat was disabled. Specialist engines required separate environments.

See [release 0.4](docs/release-0.4.md) for the mechanism, verification and unfinished work.

## Release 0.3

- Fixed ASReview's real input contract, INDRA agent identity collisions and dropped-statement handling, CSV ambiguity, and meta-analysis output precision.
- Separate optional-engine environments prevent dependency conflicts with authorization and other engines.
- Real metafor, ASReview and INDRA approval-to-export workflows; bounded PySR and Docling execution checks; Docker execution and declared-boundary checks.
- Windows, macOS and Linux CI covers the real launcher, dependency installation, built UI delivery, project creation and export.
- Local **Verify this connected workflow** runs an account-specific check with actual files, computations, two cited chat turns and export. It requires explicit consent and does not fabricate a passing result. Live OAuth/inference is still unverified by the developer.
- Corrected the runtime requirement to **Node.js 24.19+ with SQLite FTS5**. Node 22.13 failed real cross-platform tests. Startup now checks the actual capability before migrating research data.

See the [release evidence and remaining blockers](docs/release-0.3.md) and [previous evidence-retrieval release](docs/release-0.2.md).

## The central idea

The broader development workspace was designed to keep an explicit research record.

1. **Question and protocol.** Save the question, eligibility criteria, and search permission in a versioned activity trail.
2. **Evidence.** Search Europe PMC, PubMed, or Crossref, retain identifiers, and make stage-specific inclusion/exclusion decisions with reasons.
3. **Originals and coverage.** Store original bytes, check upload parts, and separately record whether text extraction succeeded, was partial, or was unavailable.
4. **Evidence receipts.** Attach a scientific claim to an exact stored passage and label it as supporting, contradicting, or contextual evidence. The server checks text presence. A person separately reviews the interpretation.
5. **Computation.** Prepare a task, inspect its parameters and input fingerprint, approve it, then retain its actual result or error and execution provenance.
6. **Continuity.** Keep conversations, notes, decisions, and results with the project. Export a portable record; imported outcomes remain explicitly external.

An exact quote match proves text presence, not scientific truth. An execution record proves a particular computation ran, not that its assumptions were appropriate. These distinctions are part of the data model.

## Two deployment modes in the 0.8 development release

| Capability | Historical hosted implementation | Standalone local edition |
|---|---|---|
| Private projects and protocol | ChatGPT identity, D1 storage | Single-user local SQLite |
| Literature search and screening | Europe PMC + PubMed + Crossref | Same endpoints and workflow |
| Original file storage | R2 multipart uploads | Local filesystem multipart uploads |
| Evidence receipts | Abstracts and imported article passages | Abstracts and extracted passages |
| ChatGPT plan inference | **Not enabled** | Official open-source local-app OAuth flow |
| Scientific computation | Native CSV / REML meta-analysis / PDF and text extraction | Same native engines plus approved Python/R/optional engines |
| Project interchange | JSON, screening CSV, RIS, BibTeX, CSL JSON, drafts | Same formats; originals separately |
| Automatic cloud/local sync | **Not implemented** | Import/export only |

The standalone local edition runs on `http://127.0.0.1:4317`. Its data stays separate from browser screening and the hosted team pilot. Authorizing an optional model connection locally grants no inference permissions to the public site.

The local edition requests the account-specific model catalog after authorization. Availability and quota depend on the account and provider. The application does not import ChatGPT conversations or memory. The release record lists live authorization and inference as unverified.

## Run the local release from source

For individual screening, [open the browser version](https://evidarium.mikhaeelatef.chatgpt.site/screening/solo?lang=en). The following steps are for the separate development workspace.

1. Install **Node.js 24.19+** and **Python 3.11+**. Follow the [local setup guide](docs/local-setup.md) for system requirements.
2. Clone this repository, open its root directory and run the install and build commands below.
3. Run `bash start.sh` on macOS or Linux. On Windows, use `./start-windows.ps1` from PowerShell instead. If your organization restricts scripts, consult the individual commands in the setup guide.
4. Keep the terminal open while using the loopback application. The optional local model connection requires separate authorization. The evidence, review, native analysis and writing features work without it.

The launcher creates a project-local `.venv` and downloads the pinned base Python packages. Heavyweight scientific engines, Docker, R, Julia and model weights require separate installation. A secure OS credential store is required. Linux needs a working Secret Service/keyring session.

The following commands build the local interface and launch it on macOS or Linux.

```bash
corepack pnpm install --frozen-lockfile
corepack pnpm build:local
bash start.sh
```

Default data lives in `~/.evidarium`. See [configuration and backup](docs/local-setup.md).

## Scientific engines in the development release

**Native engine 0.4.1** corrects CSV averages and sample standard deviations when values are very large, very small or nearly equal. It checks all three input orders for the [NIST NumAcc4 benchmark](https://itl.nist.gov/div898/strd/univ/certvalues/numacc4.html) in its test suite. Decimal inputs outside the supported numeric range now prompt rescaling. Completed results retain their original version. Recreate any pending native analysis prepared with 0.4.0 and review its inputs before approval.

The separate Python companion records `decimal-summary-v1` in the provenance of new CSV summaries. Both implementations bound the length of numeric input to keep arithmetic manageable. Use at most 1,100 characters per decimal field and rescale values that cannot be represented in the exported result.

All adapters call actual packages or runtimes. Missing dependencies produce errors, not simulated research results. Several adapters now have bounded execution and reference checks, listed in the release record. **None has broad independent scientific validation.** Research interpretation still requires qualified review.

| Engine | Actual operation | Status and constraints |
|---|---|---|
| Development website PDF/text | unpdf 1.8.1 / PDF.js; UTF-8 decoding | Bounded text extraction. No OCR or layout interpretation. |
| Development website CSV/meta-analysis | Evidarium JavaScript + jStat 1.9.6 | Descriptive statistics and intercept-only REML/Knapp–Hartung; 20 R/metafor reference cases. |
| Base extraction | pypdf, python-docx, openpyxl, UTF-8 text readers | Text, CSV, DOCX and XLSX execution tested; format-specific coverage reported. No default OCR or image interpretation. |
| Descriptive CSV analysis | Python Decimal and statistics | Tested against hand calculations, the NIST NumAcc4 example and the worker protocol. |
| Docling | Structured document conversion through `DocumentConverter` | DOCX prose/table fixture passed; OCR and complex PDFs remain unverified. Additional models/resources may download. |
| metafor | R random-effects REML meta-analysis, Knapp–Hartung inference | Published 13-study reference and independent numerical calculation agree. Requires sampling variances and explicit independence confirmation. |
| ASReview | Learning from included/excluded labels, ranking remaining records | Real 3,453-record dataset processed; approval workflow checked. Preserves decisions; does not certify recall. |
| PySR | Symbolic regression, fixed-seed train/test split | Known-equation and 442-row real-data fits executed. Julia runtime setup remains substantial; equations are not established laws. |
| INDRA | Parse supplied INDRA statement JSON into mechanistic claim data | Synthetic representation/identity/rejection checks passed. No bundled PDF-to-mechanism reader or biological validation. |
| PaperQA2 | `Docs` ingestion/query with an explicitly configured local Ollama model | Optional specialist model running separately from the hosted service. |
| OpenScholar | Its upstream `run.py` in a configured local GPU environment | Experimental; requires upstream input schema, model weights, and runtime. |
| Biomni | A1 inside a configured offline Docker worker with a local model | Experimental recipe; heavy environment and suitable model required. Network-dependent tools cannot work offline. |
| Custom Python | Reviewed code in a constrained Docker container | Real Docker test passed for execution, disabled network, read-only root, artifacts and image identity. Not a security certification. |

See [engine contracts and exact parameters](docs/engines.md). We do not present optional installations as verified ready-to-use capabilities.

## Architecture of the development release

```mermaid
flowchart TD
  U[Development workspace] --> H[Hosted development API]
  U --> L[Standalone local API]
  H --> D[Private D1 records]
  H --> R[Originals in R2]
  L --> S[SQLite and local files]
  L --> A[Python authorization client]
  A --> O[OpenAI Responses]
  L --> P[Task approval and execution]
  P --> T[Trusted scientific adapters]
  P --> C[Isolated code container]
  T --> E[Results and provenance]
  C --> E
  E --> S
```

The 0.8 development architecture used a shared React interface and HTTP application. Its original hosted route used server-side ChatGPT identity checks and parent ownership checks on project records. The local API binds to loopback and rejects foreign hosts and origins. Local OAuth tokens use the OS credential store. The public screening service has a different access model, described at the top of this page.

Read [Architecture](docs/architecture.md), [Security and privacy](SECURITY.md), and [API reference](docs/api.md).

## Verification of the development release

Recorded checks included the following.

- TypeScript compilation and both frontend/deployment builds.
- HTTP-core tests covering account isolation, cross-origin rejection, DOI deduplication, exclusion reasons, upload integrity/missing parts, export/import, provider failures, task approval/failure, evidence receipts, and search restrictions.
- Python tests for known CSV results, extraction, bounded ingestion, unknown-engine rejection, and streamed-event parsing.
- A real Python worker subprocess computing a known CSV result.

The release included bounded R/Docker checks and a synthetic 20,000-message load check. These checks did not establish live OAuth, GPU, accessibility, cross-browser, concurrency, penetration-testing or scientific-validation coverage. See the [verification record](docs/verification.md) for exact results and remaining checks.

```bash
node --test tests/*.test.mjs
.venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v
EVIDARIUM_TEST_PYTHON="$PWD/.venv/bin/python" node --test tests/worker.test.mjs
```

The worker test is skipped without an explicitly provided Python environment. The tests do not silently call a model that incurs charges or use an account credential.

## Explicit limits of the development release

These figures describe the broader workspace in this repository. On the public site, each individual review holds up to 1,000 references. Each RIS or CSL JSON import accepts up to 200 references and 1 MiB. The separate team pilot allows up to 200 references in one approved project.

- Bibliography import: 1 MiB / 200 records; RIS and the documented CSL JSON subset. Manuscripts: 20 per project, 200,000 characters each, latest 50 saved revisions. Basic numbered bibliography only; not journal-specific formatting.

- File storage: **2 GiB per file**, **200 files per project**, **8 GiB per account** in this release. Any byte format can be stored within those bounds; only documented formats can be extracted.
- Uploads: 8 MiB parts checked with SHA-256. Interrupted uploads remain visible and removable; reselect the original file to verify its stored-part hashes and resume missing parts. The browser does not retain file handles between visits.
- Extraction: default 300 PDF pages, 10,000 spreadsheet rows per sheet, and 2,000,000 extracted characters. Coverage warnings are retained. These are practical bounds, not model context promises.
- CSV calculations: maximum 100,000 rows; PySR uses at most 20,000 rows/15 features. Bounds reject unsupported calculations rather than quietly analyzing a truncated dataset.
- Conversation input: at most 24 recent messages/48,000 characters plus selected evidence. Model retrieval returns up to 12 FTS5 BM25 matches across indexed project history; this is not comprehensive semantic memory. The human search interface loads 20 matches per page.
- Research loop: six model rounds; a worker run has a 35-minute upper bound. Provider context, time, and quota limits can end a request earlier. Partial output remains marked partial.
- Search: up to 20 records per Europe PMC, PubMed, or Crossref request. This is exploratory discovery, not a complete systematic search or a PRISMA-certified review.
- Import: UI accepts a 2 MiB project JSON; endpoint maximum 3 MiB, with collection limits documented in the guide. Export includes full audit history; file contents are separate.
- One local analysis and one local chat run at a time. Optional engines may need more resources than the machine provides.

## What the development release did not implement

Institutional multi-user collaboration, automatic distributed/cloud compute rental, complete citation-manager synchronization/Word integration, journal submission, complete qualitative-analysis workflows, a LaTeX thesis IDE, general audio/video transcription, autonomous wet-lab work, guaranteed discovery, universal parsing, cryptographically tamper-proof audit logs, automatic project sync, and approved hosted ChatGPT plan inference are not implemented. There are no buttons claiming these capabilities work.

A website permission prompt alone cannot grant arbitrary access to a person's computer. The standalone application and per-task approval are the concrete execution mechanism used here.

## Publishing and GitHub

The [delivery workflow](docs/delivery.md) checks the deployed English and Arabic pages against the companion release. The GitHub release job publishes verified downloads from a tested main commit. The website is published separately through ChatGPT Sites. The public checkout contains only local preview binding names.

## Roadmap and quality bar

The development roadmap calls for evaluation of citation support by researchers, extraction coverage against reference documents, study matching, reproducible statistical fixtures and completion of research workflows by users. Those findings should guide future planning and improvements.

The [Theioptera review](docs/theioptera-review.md) documents the inspected workflow and the specific improvements it informed. It does not claim Evidarium has already outperformed that product.

## Side-by-side workflow check, 16 December 2026

The Theioptera column uses the signed-in observations from 13 October in the linked review. The Evidarium column uses a fresh anonymous review in English and Arabic, with synthetic citations, a scanned PDF and a saved backup. We did not run a second model, transmit user files or obtain independent participant ratings. Product versions, inputs and dates differ.

| Task | Theioptera observation | Evidarium result | Remaining question |
|---|---|---|---|
| Start work | The onboarding flow asked about the objective and experience. | A local brief records a comparison, critique or replication goal, scope, conflicting evidence and a next action. | Which flow leads to a usable protocol sooner? |
| Request a quotation without access to the paper | The assistant reported its limited source access and declined to invent quotations. | The discussion requires an abstract. Supplying a fabricated quotation failed the check. The exact substring passed and saving required a human assessment. | Neither outcome establishes that the interpretation is correct. |
| Inspect a source | A paper map distinguished several types of links. | A reviewer can trace per-index matches, corrections, search failures and citation links. Experimental scanned text requires manual correction. | Compare citation accuracy against a hand-checked set of papers. |
| Review a decision | The observed workspace offered submission and completion controls. | Two test reviewers disagreed on an included report and the owner resolved it with a location and rationale in a local rehearsal. | Test a complete round with independent invited researchers. |
| Resume work | A project could be reopened through the dashboard. | The guest review and separate research brief reopened in fresh browser profiles. | Measure whether researchers remember to save separate files. |

### Reproducible follow-up

Use identical public papers, questions and languages, independent reviewers and counterbalanced product order. Define a correct result before testing. Record task completion, elapsed time, wrong turns, unsupported quotations, missing sources and ease on a 1–7 scale. Score factual accuracy separately from speed. Keep all attempts, including failures and withdrawals. Report sample sizes, medians, ranges and disagreements by language and task. The optional Evidarium timer measures self-reported completion and includes returning to the timer. It provides no independent evidence until volunteers participate.

## License and attribution

Original Evidarium application code is MIT licensed. Dependencies, model weights, datasets, and papers keep their own terms. `metafor` is GPL-2-or-later and invoked as an independently installed R program; this repository does not relicense it. See [third-party notices](THIRD_PARTY_NOTICES.md). Upstream starter license notices are retained. No original article text, user research, credentials, or model weights are bundled with the release.
