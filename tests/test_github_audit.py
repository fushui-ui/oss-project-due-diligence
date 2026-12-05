import importlib.util
from pathlib import Path
from unittest import TestCase, mock

spec = importlib.util.spec_from_file_location("github_audit", Path(__file__).resolve().parents[1] / "scripts/github_audit.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class AuditTests(TestCase):
    def check(self, published=(), commits=()):
        def get(path, params=None):
            if path == "/repos/demo/tool":
                return {"full_name":"demo/tool","html_url":"https://github.com/demo/tool","stargazers_count":2,"forks_count":1,"open_issues_count":0,"archived":False,"fork":False}
            if path.endswith("/commits"):
                return commits
            if path.endswith("/releases/latest"):
                raise RuntimeError("GitHub API 404")
            if path.endswith("/releases"):
                return published
            raise AssertionError(path)
        with mock.patch.object(mod, "get", side_effect=get):
            return mod.audit("demo/tool")

    def test_invalid_name(self):
        with self.assertRaises(ValueError):
            mod.audit("invalid")

    def test_empty(self):
        row = self.check()
        self.assertIsNone(row["latest_stable_release"])
        self.assertIsNone(row["most_recent_published_release_among_20"])
        self.assertEqual(row["commits_90d_lower_bound"], 0)

    def test_prerelease_not_stable(self):
        row = self.check(published=[{"tag_name":"v1-beta","prerelease":True,"published_at":"2026-01-01T00:00:00Z"}])
        self.assertIsNone(row["latest_stable_release"])
        self.assertTrue(row["most_recent_published_release_among_20"]["prerelease"])

    def test_capped_count(self):
        row = self.check(commits=[{}] * 100)
        self.assertEqual(row["commits_90d_lower_bound"], 100)
        self.assertTrue(row["commits_90d_capped_at_100"])
