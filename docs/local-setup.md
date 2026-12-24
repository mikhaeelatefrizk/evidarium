# Local setup and operation

## Requirements

Node.js 24.19 or newer; Python 3.11 or newer with `venv`; a desktop browser; an operating-system credential store; outbound HTTPS access to OpenAI for authorization/inference and to Europe PMC/PubMed/Crossref when literature search is enabled. Package installation needs access to the configured Python package index. Optional tools have separate requirements.

Use the [prebuilt local ZIP](https://github.com/mikhaeelatefrizk/evidarium/releases/latest/download/evidarium-local.zip) for the shortest installation. Compare its SHA-256 with [checksums.json](https://github.com/mikhaeelatefrizk/evidarium/releases/latest/download/checksums.json) from the same release. Extract it to a folder where your user account can write. Run `bash start.sh` on macOS/Linux or `./start-windows.ps1` on Windows. No administrator privileges are needed by the app itself.

If you prefer individual commands:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r companion/requirements.txt
node companion/server.mjs
```

On Windows substitute `py -3 -m venv .venv` and `.venv/Scripts/python.exe`. These commands assume the prebuilt ZIP; a source checkout also needs `corepack pnpm install --frozen-lockfile` and `corepack pnpm build:local`.

## Authorization

The app opens OpenAI's authorization page in your system browser. Passwords and verification codes are entered there, not into Evidarium. PKCE, state, nonce, ID-token signature, issuer, audience, expiry, identity, and the granted plan-usage scope are checked. Dynamic registration is retained for reauthorization. The callback listener exists on an ephemeral loopback port for up to five minutes.

The initial release supports one ChatGPT account registration per data directory. For a different account, use a separate `EVIDARIUM_DATA_DIR`; this also separates research data. A multiple-account picker is not implemented. Disconnect attempts remote refresh-session revocation and removes local tokens, while retaining the registration mapping. If revocation cannot be confirmed, the UI reports it. You can also revoke access in ChatGPT settings.

Tokens are kept in `keyring`, never a plaintext fallback. A working Windows Credential Manager, macOS Keychain, or Linux desktop Secret Service is required. A headless machine without a credential store fails with an explanation. The app does not borrow Codex credentials, scrape ChatGPT cookies, or treat a ChatGPT website session as an API credential.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `EVIDARIUM_DATA_DIR` | `~/.evidarium` | Local project database, original files, identity mapping, and job snapshots. |
| `EVIDARIUM_PORT` | `4317` | Loopback port, 1024–65535. Host binding remains `127.0.0.1`. |
| `EVIDARIUM_PYTHON` | Project `.venv` Python | Base interpreter for authorization and built-in workers; registered optional engines use their own interpreters. |
| `EVIDARIUM_NO_OPEN` | unset | Set to `1` to avoid automatically opening the workspace browser. |
| `EVIDARIUM_OLLAMA_MODEL` | unset | Explicit locally installed specialist model for PaperQA2. |
| `EVIDARIUM_OPENSCHOLAR_DIR` | unset | Installed upstream OpenScholar repository. |
| `EVIDARIUM_OPENSCHOLAR_PYTHON` | worker Python | Interpreter for the configured OpenScholar environment. |
| `EVIDARIUM_OPENSCHOLAR_MODEL` | upstream OpenScholar 8B model ID | Local specialist model selection; may download weights. |

Environment variables are read by the local process. Never put tokens into source files or a public hosting manifest.

## Check references before screening

Open **Reference library** and preview a RIS or CSL JSON file. **Matching DOI** and **Matching reference details** keep the first record and its saved decisions. **Same title, different details** adds another record. For example, two annual reports may have the same title and different publication years. Compare the originals before counting them as separate studies. Missing details or a changed catalogue identifier can also cause a repeat to appear separately.

If a project import reports that two references would share one record, nothing was written. Keep the original export. Check both references, decisions and linked citations in the original project before preparing a corrected copy. Opening a fresh project avoids conflicts with records you already have. Previously skipped references cannot be recovered from a title alone. Revisit the original bibliography and check the linked evidence.

## Backup and transfer

Close Evidarium before copying the data directory for a filesystem backup, so SQLite WAL data is consistent. Back up the entire data directory, not only `research.sqlite`. OS-keyring credentials are separate and are not part of the project backup. Reauthorize on a new machine rather than copying session tokens.

Project JSON export is portable research metadata, including messages, notes, decisions, receipts, run records, and audit events. Download each original separately. Import into a new empty project when you want a separate copy. Source IDs in recognized citations in notes and manuscripts are remapped. Check page details after transfer. Code examples retain their original text. File citations cannot resolve until the corresponding originals are separately supplied; imported claims retain their quoted text but are labeled externally supplied and unreviewed. Imported run results are not marked as locally executed.

The project file accepts up to 1,000 sources, 100 notes, 500 messages, 100 tasks, 500 receipts, 1,000 audit entries and 20 manuscripts. The database saves the import in one transaction. If the connection drops, check the destination before retrying. A successful retry can duplicate notes or drafts.

To keep screening decisions, use the project JSON export. A matching citation can reuse a saved record only if its details, screening stage, decision and reason agree. If the importer reports a conflict, keep both copies and restore into a new empty project. Check conflicting identifiers or missing exclusion reasons against the original records. [Project restore checks](api.md#project-restore-checks) lists the conditions that stop an import.

## Recovery

- **Port in use:** close the existing local app or choose another `EVIDARIUM_PORT`.
- **Worker cannot start:** rerun the launcher and inspect the dependency-install error.
- **Authorization unavailable:** verify account eligibility and finish the official OpenAI flow. No API billing fallback is enabled.
- **429/model limit:** inspect ChatGPT usage; wait or explicitly choose another available model. The app will not silently switch models.
- **Interrupted response:** partial text is retained; send a narrower follow-up. Automatic retries are avoided because they can duplicate work or consumption.
- **App stopped during a run:** the next startup marks its record interrupted. Prepare and approve a new run after inspecting the original.
- **Incomplete upload:** choose **Resume with original file** under Files and reselect the original. Evidarium checks previous part hashes before sending missing parts. A currently interrupted part can be retried after its two-minute reservation expires. Changed originals require a new upload; the incomplete entry can be deleted when no longer needed.
- **Optional package missing:** install the documented engine in its isolated environment. An installation alone is not scientific validation.

Stopping an app process does not guarantee every external runtime stops immediately. Cancellation kills the local worker process tree and asks Docker to remove its named container. If the operating system or Docker is unresponsive, inspect running processes/containers yourself.

## Optional engine environments

Close the app and run `python3 scripts/install-engine.py asreview`, `indra`, `pysr`, or `docling` (Windows: `python` instead of `python3`). Each installs in its own directory beneath the selected `EVIDARIUM_DATA_DIR`. This prevents incompatible SymPy/filelock dependencies from breaking other engines or OAuth. PySR and Docling can require several GiB of packages and model/runtime downloads. No installed dependency is treated as a passing scientific test.

The installer builds a fresh environment and writes `engine-runtimes.json` only after success; failed attempts do not overwrite the existing registration. Previous successful environments are retained for manual cleanup/rollback. It maps `screen_rank`, `mechanism_graph`, `symbolic_regression`, and `docling` to local Python executables. Research imports cannot change this file. A missing configured interpreter is an error, not a fallback. Native extraction continues using the base environment; only `engine: "docling"` selects the Docling environment.

## Live account acceptance

After signing in locally, select a model and expand **Verify this connected workflow**. Its consent covers only the two known fixture computations and two chat turns (up to twelve inference requests). It creates a separate verification project and retains failures honestly. This checks account-specific execution and reference resolution; a pass is not a scientific-quality certification.

The equivalent command is `node scripts/verify-live.mjs --model <selected-catalog-slug> --use-chatgpt-plan --approve-fixture-analysis`. Run it while the local app is open. The report contains model/usage/check results and project IDs, not OAuth credentials. Do not upload a personal report publicly without reviewing its contents.
