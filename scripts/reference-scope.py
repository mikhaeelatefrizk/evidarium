"""Select CI checks for citation-only changes without starting model training.

Only the ASReview training test has an alternative check. All other numerical
and integration checks still run. A release or engine change always needs the
original full engine suite. This command never installs or runs any engine.
"""
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CITATIONS = frozenset({
    "lib/project-import.mjs", "lib/references.mjs",
})
SUPPORT = frozenset({
    "lib/core.mjs",
    "lib/research-workflow.mjs", "lib/ui-localization.mjs",
    "app/research-desk.tsx", "app/i18n/research-messages.ts",
    ".github/workflows/verify.yml", "scripts/reference-scope.py",
    "tests/test_reference_scope.py", "tests/screening-handoff.test.mjs",
    "scripts/verify-bibliography.py", "tests/writing.test.mjs",
    "tests/reference-identity.test.mjs", "tests/reference-urls.test.mjs",
    "tests/project-handoff.test.mjs", "docs/api.md", "docs/local-setup.md",
    "public/guide.html", "public/guide-ar.html", "CONTRIBUTING.md",
})


def reference_only(changes, event):
    if event not in {"push", "pull_request"}:
        return False
    names = {path for status, path in changes}
    return (bool(names & CITATIONS) and names <= CITATIONS | SUPPORT
            and all(status in {"M", "A"} for status, path in changes))


def check(base, event, cwd=ROOT):
    if not re.fullmatch(r"[0-9a-f]{40}", base) or not base.strip("0"):
        raise ValueError("A known base commit is required for automatic verification")
    raw = subprocess.check_output([
        "git", "diff", "--no-ext-diff", "--no-renames", "--name-status", "-z",
        base + "^{commit}", "HEAD", "--",
    ], cwd=cwd)
    parts = raw.decode("utf-8", "surrogateescape").split("\0")
    if parts.pop() or len(parts) % 2:
        raise ValueError("Unexpected Git diff format")
    return reference_only(list(zip(parts[::2], parts[1::2])), event)


if __name__ == "__main__":
    print("reference_only=" + ("true" if check(*sys.argv[1:]) else "false"))
