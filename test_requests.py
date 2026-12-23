import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import claim
import process_request
from process_request import apply, Reject, Review


class Requests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("titles.json", "README.md"):
            shutil.copy(Path(claim.HERE) / name, self.root)
        self.write("claims.json", {"schema": 1, "claims": []})
        self.write("contributors.json", {
            "1": {"who": "Alice", "credits": ["Team"], "sources": {"Alice/patch": 42}},
            "2": {"who": "Bob", "credits": [], "sources": {}}
        })
        here = patch.object(claim, "HERE", tmp.name)
        here.start()
        self.addCleanup(here.stop)
        self.game = "Mezase! Kanji Ou"
        self.release = dict(url="https://github.com/Alice/patch/releases/tag/Game_v1.0", version="1.0", by="Team")

    def write(self, name, data):
        (self.root / name).write_text(json.dumps(data))

    def request(self, command, author=1, **fields):
        return apply(author, dict(command=command, game=self.game, **fields))

    def claims(self):
        return claim.load_claims(True)[0]["claims"]

    def test_ownership(self):
        self.request("claim")
        self.assertTrue(self.request("claim", 2).startswith("Taken:"))
        self.request("done", 2)
        self.request("claim", status="paused", note="Script: 3/10 chapters")
        self.assertEqual(self.claims()[0]["status"], "paused")
        self.assertIn("Script: 3/10 chapters", (self.root / "README.md").read_text())
        self.request("claim", 2, lang="ja")
        self.request("drop")
        self.assertEqual([c["who"] for c in self.claims()], ["Bob"])

    def test_denied(self):
        for author, fields in [(3, {}), (1, {"who": "Bob"}), (1, {"status": "invalid"}),
                               (1, {"local": True}), (1, {"note": "two\nlines"})]:
            with self.assertRaises(Reject):
                self.request("claim", author, **fields)
        with self.assertRaises(Review):
            self.request("claim", anyway=True)
        with self.assertRaises(Review):
            self.request("claim", note="Patch: https://example.org")
        with self.assertRaises(Review):
            self.request("release", **self.release)
        self.assertEqual(self.claims(), [])

    @patch.dict("os.environ", GITHUB_ACTIONS="true", GITHUB_EVENT_NAME="issues")
    @patch("claim.token", return_value=None)
    @patch("claim.http")
    def test_only_real_requests_queue_review(self, http, token):
        path = self.root / "event.json"
        for preview in (True, False):
            http.reset_mock()
            body = dict(command="claim", game=self.game, anyway=True, dry_run=preview)
            issue = {"user": {"id": 1}, "number": 9, "body": json.dumps(body)}
            self.write(path.name, {"issue": issue})
            with patch.dict("os.environ", GITHUB_EVENT_PATH=str(path)):
                process_request.main()
            calls = http.call_args_list
            self.assertTrue(calls[0].args[3]["body"].startswith("[claim.py] Review:"))
            self.assertEqual(len(calls), 2 if preview else 1)
            if preview:
                self.assertEqual(calls[1].args[3]["state"], "closed")
        self.assertEqual(self.claims(), [])

    @patch("claim.token", return_value=None)
    @patch("claim.http")
    def test_release(self, http, token):
        self.request("claim")
        with self.assertRaises(Review):
            self.request("release", url="https://example.org")
        with self.assertRaises(Reject):
            self.request("release", by="Bob")
        with self.assertRaises(Review):
            self.request("release", **dict(self.release, version="1.1"))
        http.assert_not_called()
        release = json.dumps(dict(html_url=self.release["url"], tag_name="Game_v1.0", draft=False, prerelease=False))
        http.side_effect = [json.dumps(dict(id=rid, private=False, full_name="Alice/patch")) if rid else release
                            for rid in (43, None, 42, None, 42, None)]
        with self.assertRaises(Reject):
            self.request("release", **self.release)
        self.assertEqual(len(self.claims()), 1)
        self.request("release", partial=True, **self.release)
        self.assertEqual(self.claims(), [])
        self.assertEqual(claim.Titles().english(self.game)[0], "partial")
        self.request("release", **self.release)
        self.assertEqual(claim.Titles().english(self.game)[1], [("Team", "1.0", "complete", self.release["url"])])


if __name__ == "__main__":
    unittest.main()
