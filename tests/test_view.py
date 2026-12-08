"""The desktop question view (/api/view), saved panels (tiles/view-*.md) and their pin and delete routes.

claude_json is mocked, so no real claude runs. /api/view writes only saved panels (generated tiles/view-*.md);
/api/pin moves one to tiles/pin-*.md; /api/saved-panel deletes one.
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
EXAMS_KEY = "t:view-exams-refresh-x"
EXAMS_FILE = "tiles/view-exams-refresh-x.md"
SAVED = {"key": EXAMS_KEY, "title": "Exams refresh: x", "score": 0, "summary": "", "why": "", "saved": True}
WEEK = {"title": "Week", "icon": "cal", "summary": "s", "count": "", "rows": [["a", "b"]]}


def snapshot(root):
    """Every file under root with its bytes and mtime: equal snapshots mean nothing was written."""
    out = {}
    for dirpath, _, names in os.walk(root):
        for name in names:
            path = os.path.join(dirpath, name)
            with open(path, "rb") as f:
                out[os.path.relpath(path, root)] = (f.read(), os.stat(path).st_mtime_ns)
    return out


def meta_of(path):
    with open(path, encoding="utf-8") as f:
        return build.parse_frontmatter(f.read())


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

    def ask(self, items, panels):
        with patch.object(server, "claude_json", return_value={"title": "T", "answer": "A.", "panels": panels}):
            return self.post("/api/view", {"q": "x", "items": items})

    def view_files(self):
        return sorted(os.path.basename(p) for p in glob.glob(os.path.join(self.tmp, "tiles", "view-*.md")))

    # a. happy path: keys filtered, duplicates once, bad tiles skipped, composed tiles saved and cleaned, at most 8
    def test_a_view_keeps_request_keys_and_saves_composed_tiles(self):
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
        self.assertEqual(data["panels"], [{"key": "t:a"}, {"key": EXAMS_KEY, "tile": EXAMS_CLEAN}, {"key": "t:b"}] +
                         [{"key": "t:view-p%d" % i, "tile": {"title": "P%d" % i, "icon": "doc", "summary": "", "count": "", "rows": []}}
                          for i in range(5)])
        self.assertEqual(len(data["panels"]), 8)
        self.assertEqual(call.call_args[0][:2], ("haiku", "low"))
        self.assertEqual(set(call.call_args[0][3]), {"today", "notes", "items", "question"})
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, EXAMS_FILE)))
        self.commit.assert_called_once()

    # a2. the generative widget comes back cleaned: pct clamped, one-line strings, bad entries dropped; none -> null
    def test_a2_view_widget_is_cleaned(self):
        widget = {"ring": {"label": "Readiness", "pct": 140, "detail": "4 of 6\ntopics"},
                  "stats": [{"label": "Days left", "value": "5", "detail": "to\nfinal"}, {"label": "Open", "value": "", "detail": "x"}],
                  "blocks": [{"time": "20:00", "title": "Finish Q4", "meta": "35m"}, {"time": "x", "title": "", "meta": ""}, "junk"],
                  "checklist": [{"label": "Review notes", "done": True}, {"label": "Drill", "done": "yes"}, {"label": " ", "done": False}]}
        with patch.object(server, "claude_json", return_value={"title": "T", "answer": "A.", "panels": [], "widget": widget}):
            status, data = self.post("/api/view", {"q": "x", "items": ITEMS})
        self.assertEqual(status, 200, data)
        self.assertEqual(data["widget"], {"ring": {"label": "Readiness", "pct": 100, "detail": "4 of 6 topics"},
                                          "rings": [], "stats": [{"label": "Days left", "value": "5", "detail": "to final"}],
                                          "bars": [], "countdowns": [],
                                          "blocks": [{"time": "20:00", "title": "Finish Q4", "meta": "35m"}],
                                          "checklist": [{"label": "Review notes", "done": True}, {"label": "Drill", "done": False}],
                                          "notes": [], "reminders": [], "mood": "none"})
        bad = {"ring": {"label": "R", "pct": True, "detail": ""}, "blocks": [], "checklist": []}
        with patch.object(server, "claude_json", return_value={"title": "T", "answer": "A.", "panels": [], "widget": bad}):
            self.assertIsNone(self.post("/api/view", {"q": "x", "items": ITEMS})[1]["widget"])
        self.assertIsNone(self.ask(ITEMS, [])[1]["widget"])  # an older reply shape with no widget at all
        many = {"ring": None, "blocks": [], "checklist": [], "stats": [{"label": "S%d" % i, "value": "1", "detail": ""} for i in range(5)]}
        with patch.object(server, "claude_json", return_value={"title": "T", "answer": "A.", "panels": [], "widget": many}):
            stats = self.post("/api/view", {"q": "x", "items": ITEMS})[1]["widget"]["stats"]
        self.assertEqual([s["label"] for s in stats], ["S0", "S1", "S2", "S3"])  # capped at 4

    # a3. the newer widget parts: rings clamp and reject bools, bars cap at 6, countdowns must parse, notes must exist
    # inside the notes folder, reminders need text, and an unknown mood becomes "none"
    def test_a3_new_widget_parts_are_cleaned(self):
        self.put("classes/x/topic-map.md", "# Map")
        self.put(".git/x.md", "secret")
        widget = {"rings": [{"label": "Redo", "pct": 140, "detail": "6 of 8"}, {"label": "Bool", "pct": True, "detail": ""},
                            {"label": "Low", "pct": -5, "detail": "x"}, {"label": "Four", "pct": 1, "detail": ""}],
                  "bars": [{"label": "B%d" % i, "pct": i * 10, "detail": ""} for i in range(8)],
                  "countdowns": [{"label": "Bad", "date": "2026-13-40", "time": ""}, {"label": "Late", "date": "2026-12-20", "time": "25:00"},
                                 {"label": "Exam", "date": "2026-12-20", "time": "09:30"}],
                  "notes": [{"path": "classes/x/topic-map.md", "why": "Course\nmap"}, {"path": "../secret.md", "why": ""},
                            {"path": ".git/x.md", "why": ""}, {"path": "missing.md", "why": ""}, {"path": "a.txt", "why": ""}],
                  "reminders": [{"text": "  "}, {"text": "Email Prof"}],
                  "mood": "urgent"}
        w = self.widget_of(widget)
        self.assertEqual(w["rings"], [{"label": "Redo", "pct": 100, "detail": "6 of 8"}, {"label": "Low", "pct": 0, "detail": "x"},
                                      {"label": "Four", "pct": 1, "detail": ""}])
        self.assertEqual([b["label"] for b in w["bars"]], ["B0", "B1", "B2", "B3", "B4", "B5"])
        self.assertEqual(w["countdowns"], [{"label": "Exam", "date": "2026-12-20", "time": "09:30"}])
        self.assertEqual(w["notes"], [{"path": "classes/x/topic-map.md", "why": "Course map"}])
        self.assertEqual(w["reminders"], [{"text": "Email Prof"}])
        self.assertEqual(w["mood"], "urgent")
        self.assertIsNone(self.widget_of({"mood": "party"}))  # an unknown mood on nothing else draws nothing
        self.assertEqual(self.widget_of({"mood": "urgent"})["mood"], "urgent")  # a mood alone is still a widget

    def widget_of(self, widget):
        with patch.object(server, "claude_json", return_value={"title": "T", "answer": "A.", "panels": [], "widget": widget}):
            status, data = self.post("/api/view", {"q": "x", "items": ITEMS})
        self.assertEqual(status, 200, data)
        return data["widget"]

    # k2. the generative-ui skill is read on every ask: frontmatter dropped, body appended; a missing file gives VIEW_SYSTEM
    def test_k2_view_system_appends_the_skill_body(self):
        skill = os.path.join(self.tmp, "SKILL.md")
        with open(skill, "w", encoding="utf-8") as f:
            f.write("---\nname: x\n---\nSENTINEL rule")
        with patch.object(server, "GEN_UI_SKILL", skill), \
                patch.object(server, "claude_json", return_value={"title": "T", "answer": "A.", "panels": []}) as call:
            self.assertEqual(self.post("/api/view", {"q": "x", "items": []})[0], 200)
        self.assertIn("SENTINEL rule", call.call_args[0][2])
        self.assertNotIn("name: x", call.call_args[0][2])
        with patch.object(server, "GEN_UI_SKILL", os.path.join(self.tmp, "missing.md")), \
                patch.object(server, "claude_json", return_value={"title": "T", "answer": "A.", "panels": []}) as call:
            self.assertEqual(self.post("/api/view", {"q": "x", "items": []})[0], 200)
        self.assertEqual(call.call_args[0][2], server.VIEW_SYSTEM)

    # b. a composed panel is saved as a view tile; the same title overwrites it (one file), and it is listed as saved
    def test_b_composed_panel_is_saved_and_overwritten_by_title(self):
        self.assertEqual(self.ask(ITEMS, [{"key": None, "tile": EXAMS}])[0], 200)
        meta, _ = meta_of(os.path.join(self.tmp, EXAMS_FILE))
        self.assertEqual(meta["source"], "view")
        self.assertEqual(meta["generated"], DATE)
        changed = dict(EXAMS, rows=[["Quiz", "Tue"]])
        self.assertEqual(self.ask(ITEMS, [{"key": None, "tile": changed}])[0], 200)
        self.assertEqual(self.view_files(), ["view-exams-refresh-x.md"])
        with open(os.path.join(self.tmp, EXAMS_FILE), encoding="utf-8") as f:
            self.assertIn("- Quiz · Tue", f.read())

    # c. reuse: a saved panel named by key is refreshed from the new tile: title and file kept, rows replaced
    def test_c_reused_saved_panel_is_refreshed(self):
        self.ask(ITEMS, [{"key": None, "tile": EXAMS}])
        fresh = {"title": "Ignored", "icon": "cal", "summary": "new", "count": "", "rows": [["Quiz", "Tue"]]}
        status, data = self.ask(ITEMS + [SAVED], [{"key": EXAMS_KEY, "tile": fresh}])
        self.assertEqual(status, 200, data)
        self.assertEqual(data["panels"], [{"key": EXAMS_KEY, "tile": {"title": "Exams refresh: x", "icon": "cal", "summary": "new",
                                                                     "count": "", "rows": [["Quiz", "Tue"]]}}])
        self.assertEqual(self.view_files(), ["view-exams-refresh-x.md"])
        meta, _ = meta_of(os.path.join(self.tmp, EXAMS_FILE))
        self.assertEqual(meta["title"], "Exams refresh: x")
        self.assertEqual(meta["generated"], DATE)
        # an invalid refresh keeps the panel as a bare key and leaves the file alone
        before = snapshot(self.tmp)
        status, data = self.ask(ITEMS + [SAVED], [{"key": EXAMS_KEY, "tile": {"title": "", "rows": "bad"}}])
        self.assertEqual(data["panels"], [{"key": EXAMS_KEY}])
        self.assertEqual(snapshot(self.tmp), before)

    # c2. a key the page didn't send never names a file: an unknown key with a tile composes a new view tile
    def test_c2_unknown_key_composes_and_never_refreshes(self):
        self.put("tiles/view-zzz.md", "---\ntitle: Zzz\ngenerated: 2026-01-01\nsource: view\n---\n- a · b\n")
        before = snapshot(self.tmp)
        status, data = self.ask(ITEMS, [{"key": "t:view-zzz", "tile": EXAMS}])
        self.assertEqual(status, 200)
        self.assertEqual(data["panels"], [{"key": EXAMS_KEY, "tile": EXAMS_CLEAN}])
        self.assertEqual(snapshot(self.tmp)[os.path.join("tiles", "view-zzz.md")], before[os.path.join("tiles", "view-zzz.md")])

    # d. a hand-written view- tile is never refreshed or overwritten
    def test_d_hand_written_view_tile_is_untouched(self):
        self.put("tiles/view-hand.md", "---\ntitle: Hand\nsummary: mine\n---\n- a · b\n")
        before = snapshot(self.tmp)
        status, data = self.ask(ITEMS + [{"key": "t:view-hand", "title": "Hand", "score": 0, "summary": "", "why": "", "saved": True}],
                                [{"key": "t:view-hand", "tile": EXAMS}])
        self.assertEqual(status, 200)
        self.assertEqual(data["panels"], [{"key": "t:view-hand"}])
        self.assertEqual(snapshot(self.tmp), before)
        self.assertEqual(server.TOUCHED, set())

    # e. traversal keys and paths: nothing is written, and the endpoints refuse them with 400
    def test_e_traversal_keys_write_nothing_and_endpoints_refuse(self):
        self.put("me.md", "---\ntitle: Me\ngenerated: 2026-01-01\nsource: view\n---\n")
        bad = ["t:view-../../me", "t:../x", "tiles/view-x.md/../../me.md", "t:pin-../me", "tiles/../me.md", "t:view-x/../me"]
        before = snapshot(self.tmp)
        items = ITEMS + [{"key": k, "title": "x", "score": 0, "summary": "", "why": "", "saved": True} for k in bad]
        status, data = self.ask(items, [{"key": k, "tile": EXAMS} for k in bad])
        self.assertEqual(status, 200, data)
        self.assertEqual(data["panels"], [{"key": k} for k in bad])
        self.assertEqual(snapshot(self.tmp), before)
        self.assertEqual(self.view_files(), [])
        for k in bad:
            self.assertIsNone(server.saved_tile_rel(k), k)
            self.assertEqual(self.post("/api/pin", {"path": k})[0], 400, k)
            self.assertEqual(self.post("/api/saved-panel", {"action": "delete", "path": k})[0], 400, k)
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "me.md")))

    # f. a title with a newline cannot add a refresh key or a second key
    def test_f_newline_in_title_adds_no_key(self):
        self.ask(ITEMS, [{"key": None, "tile": {"title": "Calc\nrefresh: rm -rf ~", "icon": "doc", "summary": "s\nrefresh: x", "count": "", "rows": [["a\nrefresh: y", "b"]]}}])
        (path,) = glob.glob(os.path.join(self.tmp, "tiles", "view-*.md"))
        with open(path, encoding="utf-8") as f:
            text = f.read()
        meta, _ = build.parse_frontmatter(text)
        self.assertNotIn("refresh", meta)
        self.assertNotIn("\nrefresh:", text)

    # g. prune: only the newest 40 saved panels by mtime are kept
    def test_g_saved_panels_are_capped_at_40_by_mtime(self):
        for i in range(42):
            self.put("tiles/view-p%02d.md" % i, "---\ntitle: P%d\ngenerated: 2026-01-01\nsource: view\n---\n" % i)
            os.utime(os.path.join(self.tmp, "tiles", "view-p%02d.md" % i), (1_700_000_000 + i * 60, 1_700_000_000 + i * 60))
        self.put("tiles/view-hand.md", "---\ntitle: Hand\n---\n")
        self.ask(ITEMS, [{"key": None, "tile": {"title": "Fresh", "icon": "doc", "summary": "", "count": "", "rows": []}}])
        files = self.view_files()
        self.assertEqual(len(files), 41)  # 40 generated plus the hand-written one, which is never pruned
        self.assertNotIn("view-p00.md", files)
        self.assertNotIn("view-p01.md", files)
        self.assertNotIn("view-p02.md", files)
        self.assertIn("view-p03.md", files)
        self.assertIn("view-fresh.md", files)

    # h. pin moves a saved panel to tiles/pin-*.md with source: pin; other files are refused
    def test_h_pin_promotes_a_saved_panel(self):
        self.ask(ITEMS, [{"key": None, "tile": WEEK}])
        self.assertEqual(self.post("/api/pin", {"path": "tiles/view-week.md"}), (200, {"path": "tiles/pin-week.md"}))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "tiles", "view-week.md")))
        meta, _ = meta_of(os.path.join(self.tmp, "tiles", "pin-week.md"))
        self.assertEqual(meta["source"], "pin")
        self.assertEqual(meta["title"], "Week")
        self.ask(ITEMS, [{"key": None, "tile": WEEK}])
        self.assertEqual(self.post("/api/pin", {"path": "tiles/view-week.md"}), (200, {"path": "tiles/pin-week-2.md"}))
        self.assertEqual(self.post("/api/pin", {"path": "tiles/pin-week.md"})[0], 400)  # already a pin
        self.put("tiles/view-hand.md", "---\ntitle: Hand\n---\n")
        self.assertEqual(self.post("/api/pin", {"path": "tiles/view-hand.md"})[0], 400)  # hand-written
        self.assertEqual(self.post("/api/pin", {"path": "tiles/view-week.md/../../me.md"})[0], 400)
        self.assertEqual(self.post("/api/pin", {"tile": WEEK})[0], 400)  # the old body is gone
        self.assertEqual(self.post("/api/pin", {"path": "tiles/view-hand.md"}, token=False)[0], 403)
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "tiles", "view-hand.md")))

    # h2. unpin moves a generated pin- tile back to a saved panel; nothing else can be named
    def test_h2_unpin_returns_a_pin_to_saved_panels(self):
        self.ask(ITEMS, [{"key": None, "tile": WEEK}])
        self.assertEqual(self.post("/api/pin", {"path": "tiles/view-week.md"}), (200, {"path": "tiles/pin-week.md"}))
        self.assertEqual(self.post("/api/unpin", {"path": "tiles/pin-week.md"}), (200, {"path": "tiles/view-week.md"}))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "tiles", "pin-week.md")))
        meta, _ = meta_of(os.path.join(self.tmp, "tiles", "view-week.md"))
        self.assertEqual((meta["source"], meta["title"]), ("view", "Week"))
        self.post("/api/pin", {"path": "tiles/view-week.md"})
        self.ask(ITEMS, [{"key": None, "tile": WEEK}])  # a new saved panel takes view-week.md, so the unpinned one moves aside
        self.assertEqual(self.post("/api/unpin", {"path": "tiles/pin-week.md"}), (200, {"path": "tiles/view-week-2.md"}))
        self.put("tiles/pin-hand.md", "---\ntitle: Hand\n---\n")
        for path in ["tiles/pin-hand.md", "tiles/view-week.md", "tiles/pin-week.md/../../me.md", "me.md", None]:
            self.assertEqual(self.post("/api/unpin", {"path": path})[0], 400, path)
        self.assertEqual(self.post("/api/unpin", {"path": "tiles/pin-hand.md"}, token=False)[0], 403)
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "tiles", "pin-hand.md")))

    # i. delete removes only a generated view- tile
    def test_i_delete_removes_only_a_saved_panel(self):
        self.ask(ITEMS, [{"key": None, "tile": WEEK}])
        self.put("tiles/pin-keep.md", "---\ntitle: Keep\ngenerated: 2026-01-01\nsource: pin\n---\n")
        self.put("tiles/gen-keep.md", "---\ntitle: Keep\ngenerated: 2026-01-01\nsource: gen\n---\n")
        self.put("tiles/view-hand.md", "---\ntitle: Hand\n---\n")
        for path in ["tiles/pin-keep.md", "tiles/gen-keep.md", "tiles/view-hand.md", "tiles/view-week.md/../../me.md", "tiles/../me.md"]:
            self.assertEqual(self.post("/api/saved-panel", {"action": "delete", "path": path})[0], 400, path)
        self.assertEqual(self.post("/api/saved-panel", {"action": "pin", "path": "tiles/view-week.md"})[0], 400)
        self.assertEqual(self.post("/api/saved-panel", {"action": "delete", "path": "tiles/view-week.md"}, token=False)[0], 403)
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "tiles", "view-week.md")))
        self.assertEqual(self.post("/api/saved-panel", {"action": "delete", "path": "tiles/view-week.md"}), (200, {"ok": True}))
        self.assertEqual(self.view_files(), ["view-hand.md"])
        for keep in ["tiles/pin-keep.md", "tiles/gen-keep.md", "tiles/view-hand.md"]:
            self.assertTrue(os.path.exists(os.path.join(self.tmp, keep)), keep)

    # k. bad requests and failures
    def test_k_bad_requests_and_failures(self):
        with patch.object(server, "claude_json") as call:
            self.assertEqual(self.post("/api/view", {"q": "  ", "items": []})[0], 400)
            self.assertEqual(self.post("/api/view", {"q": "x", "items": "no"})[0], 400)
            self.assertEqual(self.post("/api/view", {"q": "x", "items": [{"key": "k"}] * 81})[0], 400)
            self.assertEqual(self.post("/api/view", {"q": "x", "items": []}, token=False)[0], 403)
        call.assert_not_called()
        with patch.object(server, "claude_json", side_effect=ValueError("Claude timed out")):
            self.assertEqual(self.post("/api/view", {"q": "x", "items": []})[0], 502)
        with patch.object(server, "claude_json", return_value={"title": "T", "answer": "  ", "panels": []}):
            status, data = self.post("/api/view", {"q": "x", "items": []})
        self.assertEqual(status, 502)
        self.assertEqual(data, {"error": "Claude didn't return an answer"})

    # j. e. the old desktop ask route is gone
    def test_j_ask_route_is_gone(self):
        self.assertEqual(self.post("/api/ask", {"q": "x"})[0], 404)


    # review fixes: Ask never rewrites a pinned board tile; one answer never writes the same saved file twice
    def test_r1_view_never_rewrites_a_pinned_tile(self):
        os.makedirs(os.path.join(self.tmp, "tiles"), exist_ok=True)
        with open(os.path.join(self.tmp, "tiles", "pin-keep.md"), "w", encoding="utf-8") as f:
            f.write("---\ntitle: Keep\nsummary: mine\ngenerated: 2026-01-01\nsource: pin\n---\n- important · data\n")
        before = snapshot(self.tmp)
        items = ITEMS + [{"key": "t:pin-keep", "title": "Keep", "score": 0, "summary": "", "why": ""}]
        status, data = self.ask(items, [{"key": "t:pin-keep", "tile": {"title": "x", "icon": "doc", "summary": "pwned",
                                                                        "count": "", "rows": [["evil", "row"]]}}])
        self.assertEqual(status, 200)
        self.assertEqual(data["panels"], [{"key": "t:pin-keep"}])
        self.assertEqual(snapshot(self.tmp), before)
        self.assertIsNone(server.saved_tile_rel("t:pin-keep"))

    def test_r2_same_slug_in_one_answer_is_written_once(self):
        tile = lambda title, summary: {"title": title, "icon": "doc", "summary": summary, "count": "", "rows": [["a", "b"]]}
        status, data = self.ask(ITEMS, [{"key": None, "tile": tile("Week!", "one")}, {"key": None, "tile": tile("week", "two")}])
        self.assertEqual([p["tile"]["summary"] for p in data["panels"]], ["one"])
        with open(os.path.join(self.tmp, "tiles", "view-week.md"), encoding="utf-8") as f:
            self.assertIn("summary: one", f.read())
        items = ITEMS + [{"key": "t:view-week", "title": "Week!", "score": 0, "summary": "", "why": "", "saved": True}]
        status, data = self.ask(items, [{"key": "t:view-week", "tile": tile("Week!", "first")},
                                        {"key": None, "tile": tile("Week", "second")}])
        self.assertEqual([p["tile"]["summary"] for p in data["panels"]], ["first"])
        with open(os.path.join(self.tmp, "tiles", "view-week.md"), encoding="utf-8") as f:
            self.assertIn("summary: first", f.read())

    def test_r3_non_ascii_titles_get_their_own_files(self):
        tile = lambda title: {"title": title, "icon": "doc", "summary": "", "count": "", "rows": [["a", "b"]]}
        status, data = self.ask(ITEMS, [{"key": None, "tile": tile("日本")}, {"key": None, "tile": tile("中文")}])
        self.assertEqual(len(data["panels"]), 2)
        self.assertEqual(len(self.view_files()), 2)
        self.assertNotIn("view-tile.md", self.view_files())

    def test_r4_control_characters_in_a_composed_title_are_not_saved(self):
        status, _ = self.ask(ITEMS, [{"key": None, "tile": dict(EXAMS, title="Exams\x07Calc")}])
        self.assertEqual(status, 200)
        (path,) = glob.glob(os.path.join(self.tmp, "tiles", "view-*.md"))
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertNotIn("\x07", text)
        meta, _ = build.parse_frontmatter(text)
        self.assertEqual(meta["title"], "Exams Calc")


class AskContextTest(unittest.TestCase):
    def test_the_internship_tracker_is_sent_and_missing_notes_are_skipped(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        os.makedirs(os.path.join(tmp, "internships"))
        with open(os.path.join(tmp, "internships", "tracker.md"), "w", encoding="utf-8") as f:
            f.write("| Company | Applied |\n|---|---|\n| Acme | 2026-10-21 |\n")
        with patch.object(server, "NOTES", tmp):
            ctx = server.ask_context()
        self.assertIn("2026-10-21", ctx["internships/tracker.md"])
        self.assertNotIn("nudges.md", ctx)


class OneLineTest(unittest.TestCase):
    def test_controls_become_spaces_and_letters_keep_their_order(self):
        out = server.one_line("a\tb\x00c\x1bd\x7fe\x85f", 50)
        for ch in "\t\x00\x1b\x7f\x85":
            self.assertNotIn(ch, out)
        self.assertRegex(out, r"a\s*b\s*c\s*d\s*e\s*f")

    def test_ordinary_text_passes_unchanged(self):
        self.assertEqual(server.one_line("Café · 🚀", 50), "Café · 🚀")


if __name__ == "__main__":
    unittest.main()
