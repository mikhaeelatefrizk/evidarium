"""Test both path classification and real Git changes in a disposable checkout."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

spec = spec_from_file_location("scope", Path(__file__).resolve().parents[1] / "scripts/reference-scope.py")
scope = module_from_spec(spec)
spec.loader.exec_module(scope)


class VerificationScope(unittest.TestCase):
    def test_only_explicit_paths_can_use_the_handoff(self):
        citation = [("M", "lib/references.mjs")]
        self.assertTrue(scope.reference_only(citation, "push"))
        self.assertTrue(scope.reference_only(citation + [("A", "tests/reference-urls.test.mjs")], "pull_request"))
        self.assertFalse(scope.reference_only([], "pull_request"))
        for name in ("lib/core.mjs", "app/research-desk.tsx", "lib/research-workflow.mjs"):
            self.assertFalse(scope.reference_only([("M", name)], "pull_request"))
        self.assertFalse(scope.reference_only([("M", ".github/workflows/verify.yml")], "push"))
        self.assertFalse(scope.reference_only(citation, "workflow_dispatch"))
        for path in ("companion/server.mjs", "companion/evidarium_agent/tools.py",
                     "companion/engines/asreview.txt", "tests/integration/engines.test.mjs",
                     "package.json", "pnpm-lock.yaml", "scripts/publish-companion.sh",
                     "lib/references.mjs\n", "lib/core.mjs.bak", "lib/a-b.mjs"):
            with self.subTest(path=path):
                self.assertFalse(scope.reference_only(citation + [("M", path)], "push"))
        for status in ("D", "T", "U", "R"):
            self.assertFalse(scope.reference_only([(status, "lib/references.mjs")], "push"))

    def test_compare_commits_and_reject_unknown_base(self):
        with TemporaryDirectory() as tmp:
            def git(*args):
                return subprocess.check_output(["git", "-c", "user.name=Test", "-c",
                                                "user.email=person@example.invalid",
                                                "-c", "commit.gpgsign=false", *args],
                                               cwd=tmp, stderr=subprocess.PIPE).decode().strip()
            git("init", "-q")
            git("commit", "--allow-empty", "-m", "fixture")
            base = git("rev-parse", "HEAD")
            p = Path(tmp, "lib", "references.mjs")
            p.parent.mkdir()
            p.write_text("export {}\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-m", "references")
            self.assertTrue(scope.check(base, "pull_request", tmp))
            old = git("rev-parse", "HEAD")
            git("mv", "lib/references.mjs", "lib/core.mjs")
            git("commit", "-m", "rename")
            self.assertFalse(scope.check(old, "push", tmp))
            for invalid in ("", "0"*40, "HEAD", "--help"):
                with self.assertRaises(ValueError):
                    scope.check(invalid, "push", tmp)
