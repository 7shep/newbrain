"""The desktop question view (/api/view) and pinned panels (/api/pin); /api/ask is gone.

claude_json is mocked, so no real claude runs. /api/view must write nothing; only a pinned panel is saved.
"""
import glob
import http.client
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import build  # noqa: E402
import server  # noqa: E402

DATE = "2026-11-30"
ITEMS = [{"key": "t:a", "title": "A", "score": 10, "summary": "", "why": ""},
         {"key": "t:b", "title": "B", "score": 20, "summary": "", "why": ""}]
EXAMS = {"title": "Exams\nrefresh: x", "icon": "cal", "summary": "s", "count": "", "rows": [["Calc", "Mon"]]}
EXAMS_CLEAN = {"title": "Exams refresh: x", "icon": "cal", "summary": "s", "count": "", "rows": [["Calc", "Mon"]]}


def snapshot(root):
    """Every file under root with its bytes and mtime: equal snapshots mean nothing was written."""
    out = {}
    for dirpath, _, names in os.walk(root):
        for name in names:
            path = os.path.join(dirpath, name)
            with open(path, "rb") as f:
                out[os.path.relpath(path, root)] = (f.read(), os.stat(path).st_mtime_ns)
    return out


class ViewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.old_notes = server.NOTES
        server.NOTES = self.tmp
        self.addCleanup(setattr, server, "NOTES", self.old_notes)
        server.TOUCHED.clear()
        p = patch.object(server, "today", return_value=DATE)
        p.start()
        self.addCleanup(p.stop)
        p = patch.object(server.SYNC, "commit", return_value=True)
        self.commit = p.start()
        self.addCleanup(p.stop)
        self.srv = server.Server(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def put(self, rel, data):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data.encode("utf-8"))

    def post(self, path, body, token=True):
        conn = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1])
        headers = {"Content-Type": "application/json"}
        if token:
            headers["X-Brain-Token"] = server.TOKEN
        conn.request("POST", path, json.dumps(body), headers)
        response = conn.getresponse()
        data = json.loads(response.read() or b"{}")
        conn.close()
        return response.status, data

    # a. happy path: keys filtered, duplicates once, bad tiles skipped, composed tiles cleaned, at most 8
    def test_a_view_keeps_request_keys_and_cleaned_composed_tiles(self):
        panels = [{"key": "t:a", "tile": None},
                  {"key": "t:zzz", "tile": None},
                  {"key": "t:a", "tile": None},
                  {"key": None, "tile": "garbage"},
                  {"key": None, "tile": EXAMS},
                  {"key": "t:b", "tile": None}]
        panels += [{"key": None, "tile": {"title": "P%d" % i, "icon": "doc", "summary": "", "count": "", "rows": []}}
                   for i in range(5)]
        reply = {"title": "Week\nplan", "answer": "Two exams.\nSee below.", "panels": panels}
        with patch.object(server, "claude_json", return_value=reply) as call:
            status, data = self.post("/api/view", {"q": "what matters?", "items": ITEMS})
        self.assertEqual(status, 200, data)
        self.assertEqual(data["title"], "Week plan")
        self.assertEqual(data["answer"], "Two exams. See below.")
        self.assertEqual(data["panels"], [{"key": "t:a"}, {"tile": EXAMS_CLEAN}, {"key": "t:b"}] +
                         [{"tile": {"title": "P%d" % i, "icon": "doc", "summary": "", "count": "", "rows": []}} for i in range(5)])
        self.assertEqual(len(data["panels"]), 8)
        self.assertEqual(call.call_args[0][:2], ("haiku", "low"))
        self.assertEqual(set(call.call_args[0][3]), {"today", "notes", "items", "question"})

    # b. nothing is written, and nothing is queued for commit
    def test_b_view_writes_nothing(self):
        self.put("tiles/gen-old.md", "---\ntitle: Old\ngenerated: 2026-01-01\nsource: gen\n---\n")
        self.put("claude/board.json", json.dumps({"date": DATE, "scores": {}}))
        before, touched = snapshot(self.tmp), set(server.TOUCHED)
        reply = {"title": "T", "answer": "A.", "panels": [{"key": None, "tile": EXAMS}]}
        with patch.object(server, "claude_json", return_value=reply):
            status, _ = self.post("/api/view", {"q": "x", "items": ITEMS})
        self.assertEqual(status, 200)
        self.assertEqual(snapshot(self.tmp), before)
        self.assertEqual(server.TOUCHED, touched)
        self.commit.assert_not_called()

    # c. bad requests and failures
    def test_c_bad_requests_and_failures(self):
        with patch.object(server, "claude_json") as call:
            self.assertEqual(self.post("/api/view", {"q": "  ", "items": []})[0], 400)
            self.assertEqual(self.post("/api/view", {"q": "x", "items": "no"})[0], 400)
            self.assertEqual(self.post("/api/view", {"q": "x", "items": []}, token=False)[0], 403)
        call.assert_not_called()
        with patch.object(server, "claude_json", side_effect=ValueError("Claude timed out")):
            self.assertEqual(self.post("/api/view", {"q": "x", "items": []})[0], 502)
        with patch.object(server, "claude_json", return_value={"title": "T", "answer": "  ", "panels": []}):
            status, data = self.post("/api/view", {"q": "x", "items": []})
        self.assertEqual(status, 502)
        self.assertEqual(data, {"error": "Claude didn't return an answer"})

    # d. pinned panels: written as pin files, kept by prune, same-title collisions get -2
    def test_d_pin_writes_a_kept_panel(self):
        tile = {"title": "Week", "icon": "cal", "summary": "s", "count": "", "rows": [["a", "b"]]}
        self.assertEqual(self.post("/api/pin", {"tile": tile}), (200, {"path": "tiles/pin-week.md"}))
        self.assertEqual(self.post("/api/pin", {"tile": tile}), (200, {"path": "tiles/pin-week-2.md"}))
        with open(os.path.join(self.tmp, "tiles", "pin-week.md"), encoding="utf-8") as f:
            meta, _ = build.parse_frontmatter(f.read())
        self.assertEqual(meta["source"], "pin")
        self.assertIn("generated", meta)
        server.prune_gen_tiles("ask", 0)
        server.prune_gen_tiles("gen", 0)
        self.assertEqual(sorted(os.path.basename(p) for p in glob.glob(os.path.join(self.tmp, "tiles", "pin-*.md"))),
                         ["pin-week-2.md", "pin-week.md"])
        self.assertEqual(self.post("/api/pin", {"tile": "x"})[0], 400)
        self.assertEqual(self.post("/api/pin", {"tile": {"icon": "cal"}})[0], 400)
        self.assertEqual(self.post("/api/pin", [1])[0], 400)

    # e. the old desktop ask route is gone
    def test_e_ask_route_is_gone(self):
        self.assertEqual(self.post("/api/ask", {"q": "x"})[0], 404)


if __name__ == "__main__":
    unittest.main()
