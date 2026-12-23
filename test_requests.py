import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import claim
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
        self.release = dict(url="https://github.com/Alice/patch/releases/tag/v1.0", version="1.0", by="Team")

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
        self.request("claim", status="paused", note="Back soon")
        self.assertEqual(self.claims()[0]["status"], "paused")
        self.assertIn("Back soon", (self.root / "README.md").read_text())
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
            self.request("release", **self.release)
        self.assertEqual(self.claims(), [])

    @patch("claim.token", return_value=None)
    @patch("claim.http")
    def test_release(self, http, token):
        self.request("claim")
        with self.assertRaises(Review):
            self.request("release", url="https://example.org")
        with self.assertRaises(Reject):
            self.request("release", by="Bob")
        http.assert_not_called()
        release = json.dumps(dict(html_url=self.release["url"], tag_name="v1.0", draft=False, prerelease=False))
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
