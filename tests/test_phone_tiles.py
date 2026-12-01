"""Voice answers that come back with a tile: the tile is written as tiles/ask-*.md, the answers entry records its path,
and a bad tile never costs the answer. Claude's call is patched; the real phone.act_ask runs in a fresh process."""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BRAIN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BRAIN / "app"))
import build  # noqa: E402

# A fresh process per run: phone.py fixes its notes folder when it is imported.
CODE = r"""
import json, sys
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
sys.argv = ["phone.py", sys.argv[2]]
import phone
spec = json.load(sys.stdin)
current = {}
def fake(tier, system, payload, schema):
    if schema is phone.CLASSIFY_SCHEMA:
        return {"tiers": [{"id": q["id"], "tier": "everyday"} for q in payload["questions"]]}
    return {"answers": [{"capture": None, **current, "id": q["id"]} for q in payload["questions"]]}
with patch.object(phone, "ask_claude", side_effect=fake):
    for ask in spec["asks"]:
        current.clear()
        current.update(ask["reply"])
        try:
            phone.act_ask(ask["body"])
            print("RESULT " + json.dumps("ok"))
        except ValueError as e:
            print("RESULT " + json.dumps(str(e)))
"""

EXAMS = {"title": "Exams", "icon": "cal", "summary": "", "count": "3", "rows": [["Calc", "Mon"], ["Stats", "Wed"]]}


class PhoneTilesTest(unittest.TestCase):
    def setUp(self):
        self.notes = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.notes, ignore_errors=True)

    def run_asks(self, asks):
        p = subprocess.run([sys.executable, "-c", CODE, str(BRAIN / "app"), self.notes],
                           input=json.dumps({"asks": asks}), capture_output=True,  # ASCII: a lone surrogate travels as \ud800
                           text=True, encoding="utf-8", timeout=180)
        self.assertEqual(p.returncode, 0, p.stderr[-2000:])
        return [json.loads(line[len("RESULT "):]) for line in p.stdout.splitlines() if line.startswith("RESULT ")]

    def ask_tiles(self):
        return sorted(os.path.basename(p) for p in glob.glob(os.path.join(self.notes, "tiles", "ask-*.md")))

    def entries(self):
        with open(os.path.join(self.notes, "phone", "answers.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_null_tile_writes_no_file_and_records_null(self):
        results = self.run_asks([{"body": {"id": "a1", "text": "what is next?"},
                                  "reply": {"answer": "Nothing yet.", "tile": None}}])
        self.assertEqual(results, ["ok"])
        self.assertEqual(self.ask_tiles(), [])
        self.assertIsNone(self.entries()[-1]["tile"])

    def test_valid_tile_is_written_and_its_path_recorded(self):
        results = self.run_asks([{"body": {"id": "a1", "text": "what are my exams?"},
                                  "reply": {"answer": "Calc on Monday.", "tile": EXAMS}}])
        self.assertEqual(results, ["ok"])
        tiles = self.ask_tiles()
        self.assertEqual(len(tiles), 1)
        self.assertEqual(self.entries()[-1]["tile"], "tiles/" + tiles[0])
        with open(os.path.join(self.notes, "tiles", tiles[0]), encoding="utf-8") as f:
            self.assertIn("Asked: what are my exams?", f.read())

    def test_garbage_tile_still_saves_the_answer(self):
        results = self.run_asks([{"body": {"id": "a1", "text": "hello?"},
                                  "reply": {"answer": "Kept.", "tile": "garbage"}}])
        self.assertEqual(results, ["ok"])
        self.assertEqual(self.ask_tiles(), [])
        self.assertEqual(self.entries()[-1]["a"], "Kept.")
        self.assertIsNone(self.entries()[-1]["tile"])

    def test_tile_title_cannot_add_a_refresh_key(self):
        tile = {"title": "x\nrefresh: calc", "icon": "doc", "summary": "", "count": "", "rows": []}
        self.run_asks([{"body": {"id": "a1", "text": "q"}, "reply": {"answer": "Ok.", "tile": tile}}])
        (name,) = self.ask_tiles()
        with open(os.path.join(self.notes, "tiles", name), encoding="utf-8") as f:
            meta, _ = build.parse_frontmatter(f.read())
        self.assertNotIn("refresh", meta)
        self.assertEqual(meta["title"], "x refresh: calc")

    def test_five_asks_with_tiles_keep_the_three_newest(self):
        asks = [{"body": {"id": "a%d" % i, "text": "q%d" % i},
                 "reply": {"answer": "Ok.", "tile": {"title": "Ask", "icon": "doc", "summary": "", "count": "", "rows": []}}}
                for i in range(5)]
        self.assertEqual(self.run_asks(asks), ["ok"] * 5)
        self.assertEqual(len(self.ask_tiles()), 3)
        self.assertEqual(len(self.entries()), 5)

    def test_old_entries_without_a_tile_key_still_work(self):
        os.makedirs(os.path.join(self.notes, "phone"))
        old = [{"id": "old", "q": "old question", "a": "old answer", "tier": "everyday", "at": "2026-01-01T00:00:00"}]
        with open(os.path.join(self.notes, "phone", "answers.json"), "w", encoding="utf-8") as f:
            json.dump(old, f)
        self.assertEqual(self.run_asks([{"body": {"id": "a1", "text": "new"},
                                         "reply": {"answer": "Fine.", "tile": EXAMS}}]), ["ok"])
        entries = self.entries()
        self.assertEqual(len(entries), 2)
        self.assertNotIn("tile", entries[0])
        self.assertEqual(entries[0]["a"], "old answer")
        self.assertIsNotNone(entries[1]["tile"])

    def test_lone_surrogate_in_a_reply_keeps_the_saved_answers(self):
        os.makedirs(os.path.join(self.notes, "phone"))
        old = [{"id": "old", "q": "old question", "a": "old answer", "tier": "everyday", "at": "2026-01-01T00:00:00"}]
        with open(os.path.join(self.notes, "phone", "answers.json"), "w", encoding="utf-8") as f:
            json.dump(old, f)
        results = self.run_asks([{"body": {"id": "a1", "text": "q\ud800"},
                                  "reply": {"answer": "ok\ud800done", "capture": "note\ud800", "tile": None}}])
        self.assertEqual(results, ["ok"])
        entries = self.entries()
        self.assertEqual([e["a"] for e in entries], ["old answer", "okdone"])
        self.assertEqual(entries[1]["q"], "q")
        self.assertEqual(glob.glob(os.path.join(self.notes, "**", "*.tmp"), recursive=True), [])


class PhoneKeepTest(unittest.TestCase):
    def test_board_reaches_the_phone(self):
        notes = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, notes, ignore_errors=True)
        code = "import sys; sys.path.insert(0, sys.argv[1]); sys.argv = ['phone.py', sys.argv[2]]; import phone; print('board' in phone.KEEP)"
        p = subprocess.run([sys.executable, "-c", code, str(BRAIN / "app"), notes], capture_output=True, text=True, timeout=120)
        self.assertEqual(p.stdout.strip(), "True", p.stderr[-1000:])


if __name__ == "__main__":
    unittest.main()
