# Theioptera workflow review — 13 October 2026

This is a bounded product review, not a benchmark, security audit, or claim of superiority. It records the interfaces directly inspected in a signed-in session and one live paper-discussion test. Account identifiers, private project text, credentials, and screenshots of private settings are deliberately excluded from this source repository.

## What was directly inspected

| Surface | Observed behavior | Implication for Evidarium |
|---|---|---|
| New-project flow | Asks intended outcome, confidence, starting experience, then an optional topic. Outcomes include learning a technique, reproducing a paper, reviewing literature, analyzing data, and building a tool. | Research guidance should adapt to the objective and experience. Do not mistake a generic chat transcript for a complete research plan. |
| Focus workspace | Conversation beside an editable project understanding, an in-progress next step, contextual materials, and deadlines. | Keep the next action small and connected to the project brief. |
| Work review | Controls to submit work for review, work on a step, or mark completion without review. | Execution, submitted evidence, and human approval are different states. |
| Materials | Paper/tool/case/note filters, search, starring, source links, notes, paper-specific conversations, URL resources. | Preserve original source identity and distinguish metadata from full text. |
| Live paper discussion | Asked for methodological limitations with exact quotations and locations. Lio explicitly reported access to metadata and a saved note only and declined to invent quotations. | Honest access reporting is a baseline expectation; it is not a unique advantage. Evidarium adds a programmatic exact-passage check and separately records human interpretation review. |
| Paper map | Search returned papers and a graph grouped references, citing works, and related works. Seeded with a reproducible-computing paper. | A citation edge or similarity edge does not establish scientific support. Relation types need explicit meaning. |
| Progress and research graph | Task area, check-in prompts, activity log, phases, and a graph section. The inspected project had no populated research graph. | No conclusion about its populated graph or reasoning quality follows from an empty state. |
| Privacy and security pages | Described AI recipients, external search disclosure, confidential-project controls, retention, export, account deletion, and limitations. These are vendor disclosures, not independently verified controls. | Show actual destinations and capability boundaries, including the fact that a model still receives selected text. |
| Navigation reliability | Opening Menu produced a blank view in this browser; the project was recoverable by returning to the dashboard. | One observation is not a general reliability verdict. |

The paper test used a published paper and a generic evaluation question. It added one question and its response to that paper's conversation. No new project, paid plan, external resource, or research decision was created. No existing research records were deleted. The onboarding tour was advanced and the navigation was expanded during inspection.

## Changes made in Evidarium following the review

- Added exact-text evidence receipts: statement, quotation, source or extracted file location, relationship, match provenance, and explicit human review.
- Added a project switch that blocks manual and model-requested external literature searches.
- Made extracted passages accessible for inspection, with extraction warnings and coverage limits visible.
- Retained explicit proposed, approved, running, completed, failed, cancelled, and interrupted execution states.

## Not established by this review

No hidden backend, paid-only feature, institution-scale workload, complete onboarding submission, overnight automation, actual file ingestion, scientific computation, microphone capture, or populated research graph was tested. Source matching and scientific correctness were not benchmarked. Theioptera's vendor statements are not evidence that every described behavior passed verification. Evidarium also needs real user trials and domain-specific evaluation before any superiority or breakthrough claim is defensible.

## Side-by-side workflow check, 16 December 2026

The Theioptera column uses the signed-in observations from 13 October above. The Evidarium column uses a fresh anonymous review in English and Arabic, with synthetic citations, a scanned PDF and a saved backup. We did not run a second model, transmit user files or obtain independent participant ratings. Product versions, inputs and dates differ.

| Task | Theioptera observation | Evidarium result | Remaining question |
|---|---|---|---|
| Start work | The onboarding flow asked about the objective and experience. | A local brief records a comparison, critique or replication goal, scope, conflicting evidence and a next action. | Which flow leads to a usable protocol sooner? |
| Request a quotation without access to the paper | The assistant reported its limited source access and declined to invent quotations. | The discussion requires an abstract. Supplying a fabricated quotation failed the check. The exact substring passed and saving required a human assessment. | Neither outcome establishes that the interpretation is correct. |
| Inspect a source | A paper map distinguished several types of links. | A reviewer can trace per-index matches, corrections, search failures and citation links. Experimental scanned text requires manual correction. | Compare citation accuracy against a hand-checked set of papers. |
| Review a decision | The observed workspace offered submission and completion controls. | Two test reviewers disagreed on an included report and the owner resolved it with a location and rationale in a local rehearsal. | Test a complete round with independent invited researchers. |
| Resume work | A project could be reopened through the dashboard. | The guest review and separate research brief reopened in fresh browser profiles. | Measure whether researchers remember to save separate files. |

### Reproducible follow-up

Use identical public papers, questions and languages, independent reviewers and counterbalanced product order. Define a correct result before testing. Record task completion, elapsed time, wrong turns, unsupported quotations, missing sources and ease on a 1–7 scale. Score factual accuracy separately from speed. Keep all attempts, including failures and withdrawals. Report sample sizes, medians, ranges and disagreements by language and task. The optional Evidarium timer measures self-reported completion and includes returning to the timer. It provides no independent evidence until volunteers participate.
