"""Generated tiles: what the board and ask tiles write, how they are kept safe, and their routes.

Every test uses a temp notes folder and a mocked claude_json, so no real claude runs and no live notes are read.
"""
import glob
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

BRAIN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRAIN / "app"))
import build  # noqa: E402
import server  # noqa: E402
from sync import Sync  # noqa: E402

DATE = "2026-11-30"
ITEMS = [{"key": "t:a", "title": "A", "score": 10, "summary": "", "why": ""},
         {"key": "t:b", "title": "B", "score": 20, "summary": "", "why": ""},
         {"key": "t:c", "title": "C", "score": 30, "summary": "", "why": ""}]
OLD_GEN = "---\ntitle: Old\ngenerated: 2026-01-01\nsource: gen\n---\n- a · b\n"
# A fresh process per state() check: server.py fixes its notes folder when it is imported.
STATE_CODE = "import json, sys\nsys.path.insert(0, sys.argv[1])\nimport server\nprint(json.dumps(server.state()['board']))\n"


class GenTilesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.old_notes = server.NOTES
        server.NOTES = self.tmp
        server.TOUCHED.clear()
        self.clock = patch.object(server, "today", return_value=DATE)
        self.clock.start()
        self.commit = patch.object(server.SYNC, "commit", return_value=True)
        self.commit_mock = self.commit.start()  # the temp folder is not a git repo; record the commits instead
        self.srv = None

    def tearDown(self):
        if self.srv:
            self.srv.shutdown()
            self.srv.server_close()
        self.commit.stop()
        self.clock.stop()
        server.NOTES = self.old_notes
        shutil.rmtree(self.tmp, ignore_errors=True)

    # helpers
    def put(self, rel, text):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def read(self, rel):
        with open(os.path.join(self.tmp, rel), encoding="utf-8") as f:
            return f.read()

    def tiles(self, pattern):
        return sorted(os.path.basename(p) for p in glob.glob(os.path.join(self.tmp, "tiles", pattern)))

    def tile(self, slug):
        (t,) = [t for t in server.custom_tiles() if t["slug"] == slug]
        return t

    def serve(self):
        self.srv = server.Server(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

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

    # a. frontmatter
    def test_title_and_summary_cannot_add_frontmatter_keys(self):
        specs = [{"title": "Exam\nrefresh: calc.exe"}, {"title": "A refresh: x"},
                 {"title": "T", "summary": "s\r\nicon: x\n---\nbody"}]
        for spec in specs:
            with self.subTest(spec=spec):
                rel = server.write_gen_tile("gen", spec)
                meta, _ = build.parse_frontmatter(server.read(rel))
                self.assertLessEqual(set(meta), {"title", "icon", "summary", "count", "score", "generated", "source"})
                self.assertNotIn("refresh", meta)
        with patch.object(server.subprocess, "run") as run:
            tiles = server.custom_tiles()
        run.assert_not_called()
        self.assertEqual(len(tiles), 3)

    # b. path traversal
    def test_titles_cannot_escape_the_tiles_folder(self):
        tiles_dir = os.path.realpath(os.path.join(self.tmp, "tiles"))
        for title in ("../../me", "..\\..\\x"):
            with self.subTest(title=title):
                rel = server.write_gen_tile("gen", {"title": title})
                self.assertRegex(rel, r"^tiles/gen-[a-z0-9-]+\.md$")
                full = os.path.realpath(os.path.join(self.tmp, rel))
                self.assertTrue(full.startswith(tiles_dir + os.sep))
                self.assertTrue(os.path.isfile(full))

    # c. row injection
    def test_row_cells_cannot_add_rows_or_columns(self):
        server.write_gen_tile("gen", {"title": "Injected", "rows": [["a\n- injected · row", "b · c"]]})
        t = self.tile("gen-injected")
        self.assertEqual(t["rows"], [["a - injected - row", "b - c"]])
        for cell in t["rows"][0]:
            self.assertNotIn("\n", cell)
        server.write_gen_tile("gen", {"title": "Many", "rows": [["r%d" % i, "v"] for i in range(20)]})
        self.assertEqual(len(self.tile("gen-many")["rows"]), 8)

    # d. icon and score
    def test_icon_and_score_are_checked(self):
        server.write_gen_tile("gen", {"title": "Icon", "icon": "evil"})
        self.assertEqual(self.tile("gen-icon")["icon"], "doc")
        server.write_gen_tile("gen", {"title": "High", "score": 500})
        self.assertEqual(self.tile("gen-high")["score"], 100)
        server.write_gen_tile("gen", {"title": "Low", "score": -3})
        self.assertEqual(self.tile("gen-low")["score"], 0)
        for name, score in (("bool", True), ("text", "50")):
            with self.subTest(score=score):
                rel = server.write_gen_tile("gen", {"title": name, "score": score})
                meta, _ = build.parse_frontmatter(server.read(rel))
                self.assertNotIn("score", meta)
                self.assertIsNone(self.tile("gen-" + name)["score"])

    # e. pruning
    def test_prune_only_deletes_generated_tiles_of_its_kind(self):
        self.put("tiles/gen-mine.md", "---\ntitle: Mine\n---\n- a · b\n")
        self.put("tiles/notes.md", "---\ntitle: Notes\n---\n")
        server.write_gen_tile("gen", {"title": "Board one"})
        server.prune_gen_tiles("gen", 0)
        self.assertEqual(self.tiles("*.md"), ["gen-mine.md", "notes.md"])
        self.assertIn("tiles/gen-board-one.md", server.TOUCHED)
        for i in range(5):
            server.write_gen_tile("ask", {"title": "Question %d" % i}, note="Asked: q")
        self.assertEqual(len(self.tiles("ask-*.md")), 5)
        server.prune_gen_tiles("ask", 3)
        survivors = self.tiles("ask-*.md")
        self.assertEqual(len(survivors), 3)
        self.assertTrue(all(s.endswith(("-question-2.md", "-question-3.md", "-question-4.md")) for s in survivors), survivors)

    # f. board, happy path
    def test_board_route_saves_scores_and_tiles_and_replaces_old_generated_tiles(self):
        self.serve()
        self.put("tiles/gen-old.md", OLD_GEN)
        reply = {"scores": [{"key": "t:a", "score": 80, "why": "Exam tomorrow"},
                            {"key": "t:zzz", "score": 90, "why": "not asked"},
                            {"key": "t:b", "score": 500, "why": "Overdue"},
                            {"key": "t:c", "score": "abc", "why": "bad"}],
                 "tiles": [{"title": "Exam week", "icon": "cal", "summary": "Three exams", "count": "3",
                            "rows": [["Calc", "Mon"]], "score": 70},
                           {"title": "Second", "icon": "evil", "summary": "", "count": "", "rows": []}]}
        with patch.object(server, "claude_json", return_value=reply) as call:
            status, data = self.post("/api/board", {"items": ITEMS})
        self.assertEqual(status, 200, data)
        self.assertEqual(data["tiles"], ["tiles/gen-exam-week.md", "tiles/gen-second.md"])
        self.assertEqual(data["board"], {"date": DATE, "scores": {"t:a": {"score": 80, "why": "Exam tomorrow"},
                                                                  "t:b": {"score": 100, "why": "Overdue"}}})
        self.assertEqual(json.loads(self.read("claude/board.json")), data["board"])
        self.assertEqual(self.tiles("gen-*.md"), ["gen-exam-week.md", "gen-second.md"])
        self.assertEqual(self.tile("gen-exam-week")["score"], 70)
        payload = call.call_args[0][3]
        self.assertEqual(set(payload), {"today", "notes", "items"})
        self.assertEqual(self.commit_mock.call_args[0][1], "brain: arrange board")

    # g. board, claude fails
    def test_board_failure_writes_nothing(self):
        self.serve()
        self.put("claude/board.json", json.dumps({"date": DATE, "scores": {"t:a": {"score": 1, "why": "keep"}}}))
        self.put("tiles/gen-old.md", OLD_GEN)
        board_before = self.read("claude/board.json")
        with patch.object(server, "claude_json", side_effect=ValueError("Claude voice answer timed out")):
            status, data = self.post("/api/board", {"items": ITEMS})
        self.assertEqual(status, 502)
        self.assertIn("error", data)
        self.assertEqual(self.read("claude/board.json"), board_before)
        self.assertEqual(self.tiles("gen-*.md"), ["gen-old.md"])
        self.assertEqual(self.read("tiles/gen-old.md"), OLD_GEN)
        self.commit_mock.assert_not_called()

    # h. board, bad requests
    def test_board_needs_the_token_and_valid_items(self):
        self.serve()
        with patch.object(server, "claude_json") as call:
            self.assertEqual(self.post("/api/board", {"items": ITEMS}, token=False)[0], 403)
            self.assertEqual(self.post("/api/board", {"items": "x"})[0], 400)
            self.assertEqual(self.post("/api/board", {"items": [{"key": "k%d" % i} for i in range(41)]})[0], 400)
            self.assertEqual(self.post("/api/board", {"items": [{"key": "k" * 61}]})[0], 400)
            self.assertEqual(self.post("/api/ask", {"q": "x"}, token=False)[0], 403)
        call.assert_not_called()

    # i. state() carries only today's board
    def test_state_carries_only_todays_board(self):
        today = date.today()
        cases = [
            (json.dumps({"date": today.isoformat(), "scores": {}}), True),
            (json.dumps({"date": (today - timedelta(days=1)).isoformat(), "scores": {}}), False),
            ("{not json", False),
        ]
        env = dict(os.environ, BRAIN_NOTES=self.tmp)
        for text, expect in cases:
            with self.subTest(text=text):
                self.put("claude/board.json", text)
                result = subprocess.run([sys.executable, "-c", STATE_CODE, str(BRAIN / "app")], env=env,
                                        capture_output=True, text=True, timeout=120)
                self.assertEqual(result.returncode, 0, result.stderr[-2000:])
                board = json.loads(result.stdout.strip().splitlines()[-1])
                self.assertEqual(board, json.loads(text) if expect else None)

    # j. ask
    def test_ask_writes_a_tile_only_when_the_answer_has_one(self):
        self.serve()
        with patch.object(server, "claude_json", return_value={"answer": "Nothing yet.", "tile": None}):
            self.assertEqual(self.post("/api/ask", {"q": "anything?"}), (200, {"answer": "Nothing yet.", "tile": None}))
        self.assertEqual(self.tiles("ask-*.md"), [])
        tile = {"title": "Exams", "icon": "cal", "summary": "", "count": "", "rows": [["Calc", "Mon"]]}
        with patch.object(server, "claude_json", return_value={"answer": "Calc on Monday.", "tile": tile}):
            status, data = self.post("/api/ask", {"q": "what are my exams?"})
        self.assertEqual(status, 200)
        self.assertRegex(data["tile"], r"^tiles/ask-\d+-exams\.md$")
        self.assertEqual(self.tiles("ask-*.md"), [os.path.basename(data["tile"])])
        self.assertIn("Asked: what are my exams?", self.read(data["tile"]))

    def test_ask_keeps_the_three_newest_tiles(self):
        self.serve()
        tile = {"title": "Question", "icon": "doc", "summary": "", "count": "", "rows": [["a", "b"]]}
        for i in range(5):
            with patch.object(server, "claude_json", return_value={"answer": "ok", "tile": tile}):
                self.assertEqual(self.post("/api/ask", {"q": "q%d" % i})[0], 200)
        self.assertEqual(len(self.tiles("ask-*.md")), 3)

    def test_ask_rejects_empty_questions_and_writes_nothing_when_claude_fails(self):
        self.serve()
        with patch.object(server, "claude_json") as call:
            self.assertEqual(self.post("/api/ask", {"q": "  "})[0], 400)
            self.assertEqual(self.post("/api/ask", {"q": 5})[0], 400)
        call.assert_not_called()
        with patch.object(server, "claude_json", side_effect=ValueError("Claude voice answer failed")):
            status, _ = self.post("/api/ask", {"q": "x"})
        self.assertEqual(status, 502)
        self.assertEqual(self.tiles("ask-*.md"), [])

    def by_path(self, rel):
        return next(t for t in server.custom_tiles() if t["path"] == rel)

    # A1. claude failures use neutral wording, never "voice"
    def test_claude_failures_do_not_say_voice(self):
        self.serve()
        cases = [
            {"side_effect": FileNotFoundError()},
            {"side_effect": subprocess.TimeoutExpired("claude", 180)},
            {"return_value": subprocess.CompletedProcess([], 1, "", "boom")},
        ]
        for case in cases:
            with self.subTest(case=case):
                with patch.object(server.subprocess, "run", **case):
                    status, data = self.post("/api/ask", {"q": "x"})
                self.assertEqual(status, 502)
                self.assertNotIn("voice", data["error"].lower())
                self.assertEqual(self.tiles("ask-*.md"), [])

    # A2. a title, summary or count that the frontmatter parser would reread reads back as written
    def test_quoted_bracketed_and_braced_values_read_back_as_written(self):
        for text in ("[x]", "{a}", '"quoted"'):
            with self.subTest(text=text):
                rel = server.write_gen_tile("gen", {"title": text, "summary": text, "count": text})
                t = self.by_path(rel)
                self.assertEqual((t["title"], t["summary"], t["count"]), (text, text, text))

    # A3. same-title tiles in one board batch each get their own file
    def test_same_title_tiles_in_one_batch_do_not_overwrite(self):
        self.serve()
        tiles = [{"title": "Week", "icon": "cal", "summary": s, "count": "", "rows": []} for s in ("first", "second")]
        with patch.object(server, "claude_json", return_value={"scores": [], "tiles": tiles}):
            status, data = self.post("/api/board", {"items": ITEMS})
        self.assertEqual(status, 200)
        self.assertEqual(data["tiles"], ["tiles/gen-week.md", "tiles/gen-week-2.md"])
        self.assertEqual([self.by_path(r)["summary"] for r in data["tiles"]], ["first", "second"])

    # lone surrogates from a model or a request must not break the write or the board
    def test_lone_surrogates_do_not_break_writes_or_the_board(self):
        self.serve()
        reply = {"scores": [{"key": "t:a", "score": 5, "why": "x\ud800"}],
                 "tiles": [{"title": "a\ud800b", "icon": "doc", "summary": "s", "count": "", "rows": []}]}
        items = [{"key": "t:a", "title": "a\ud800b", "score": 1, "summary": "", "why": ""}]
        with patch.object(server, "claude_json", return_value=reply):
            status, data = self.post("/api/board", {"items": items})
        self.assertEqual(status, 200, data)
        self.assertEqual(data["tiles"], ["tiles/gen-ab.md"])
        self.assertEqual(data["board"]["scores"]["t:a"]["why"], "x")
        self.assertEqual(glob.glob(os.path.join(self.tmp, "tiles", "*.tmp")) + glob.glob(os.path.join(self.tmp, "claude", "*.tmp")), [])

    # a hand-written tiles/gen-<slug>.md (no generated marker) is never overwritten
    def test_a_hand_written_gen_file_is_never_overwritten(self):
        self.serve()
        mine = "---\ntitle: Mine\n---\n- hand · written\n"
        os.makedirs(os.path.join(self.tmp, "tiles"), exist_ok=True)
        with open(os.path.join(self.tmp, "tiles", "gen-week.md"), "wb") as f:
            f.write(mine.encode("utf-8"))
        tile = {"title": "Week", "icon": "cal", "summary": "new", "count": "", "rows": []}
        with patch.object(server, "claude_json", return_value={"scores": [], "tiles": [tile]}):
            status, data = self.post("/api/board", {"items": ITEMS})
        self.assertEqual(status, 200, data)
        self.assertEqual(data["tiles"], ["tiles/gen-week-2.md"])
        with open(os.path.join(self.tmp, "tiles", "gen-week.md"), "rb") as f:
            self.assertEqual(f.read(), mine.encode("utf-8"))


class DeletionCommitTest(unittest.TestCase):
    """Real git and the real Sync.commit: a pruned tile's deletion is committed, and a path that is neither on disk
    nor tracked cannot make the commit fail."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.git_ok = lambda *args: subprocess.run(["git", "-C", self.tmp, *args], check=True, capture_output=True, text=True).stdout.strip()
        self.git_ok("init", "-q")
        self.git_ok("config", "user.name", "Test")
        self.git_ok("config", "user.email", "test@example.invalid")
        os.makedirs(os.path.join(self.tmp, "phone"))  # Sync is only on in a repo with a phone folder
        for target, value in ((server, "NOTES"), (server, "SYNC")):
            p = patch.object(target, value, self.tmp if value == "NOTES" else Sync(self.tmp))
            p.start()
            self.addCleanup(p.stop)
        p = patch.object(Sync, "push", return_value=True)  # no network: the commit is what is under test
        p.start()
        self.addCleanup(p.stop)
        p = patch.object(server, "today", return_value=DATE)
        p.start()
        self.addCleanup(p.stop)
        server.TOUCHED.clear()

    def test_pruned_tile_deletion_is_committed(self):
        server.write_gen_tile("gen", {"title": "Old"})
        server.Handler.commit_touched(object(), "brain: first")
        self.assertEqual(self.git_ok("ls-files", "tiles"), "tiles/gen-old.md")
        server.prune_gen_tiles("gen", 0)
        server.write_gen_tile("gen", {"title": "New"})
        server.TOUCHED.add("tiles/ghost.md")  # neither on disk nor tracked
        server.Handler.commit_touched(object(), "brain: second")
        self.assertEqual(self.git_ok("ls-files", "tiles"), "tiles/gen-new.md")
        self.assertEqual(self.git_ok("status", "--porcelain", "--", "tiles"), "")
        self.assertEqual(self.git_ok("rev-list", "--count", "HEAD"), "2")
        self.assertEqual(server.TOUCHED, set())


if __name__ == "__main__":
    unittest.main()
