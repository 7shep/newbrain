"""GET /api/voice: voice-controls' page requests are served once, checked, and the queue file is removed."""
import http.client
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import server  # noqa: E402


class VoiceQueueTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.queue = os.path.join(self.tmp, "voice.json")
        for name, value in (("VOICE_QUEUE", self.queue), ("VOICE_DIR", self.tmp)):  # no real listener is touched
            p = patch.object(server, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.srv = server.Server(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def write(self, entries):
        with open(self.queue, "w", encoding="utf-8") as f:
            json.dump(entries, f)

    def entry(self, cmd="view", q="exam week", at=None, id_="abc"):
        return {"id": id_, "at": time.time() if at is None else at, "cmd": cmd, "q": q}

    def get(self, token=True, method="GET", path="/api/voice", body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1])
        headers = {"X-Brain-Token": server.TOKEN, "Content-Type": "application/json"} if token else {}
        conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
        response = conn.getresponse()
        data = json.loads(response.read() or b"{}")
        conn.close()
        return response.status, data

    def test_no_token_is_forbidden(self):
        self.write([self.entry()])
        status, _ = self.get(token=False)
        self.assertEqual(status, 403)
        self.assertTrue(os.path.exists(self.queue))

    def test_valid_entries_returned_oldest_first_and_file_removed(self):
        now = time.time()
        self.write([self.entry("pin", "", at=now - 5, id_="b"), self.entry("view", "exam week", at=now - 10, id_="a")])
        status, data = self.get()
        self.assertEqual(status, 200)
        self.assertEqual(data["requests"], [{"id": "a", "cmd": "view", "q": "exam week"},
                                             {"id": "b", "cmd": "pin", "q": ""}])
        self.assertFalse(os.path.exists(self.queue))
        self.assertEqual(self.get()[1]["requests"], [])

    def test_stale_and_future_entries_dropped(self):
        now = time.time()
        self.write([self.entry("pin", "", at=now - 61, id_="old"), self.entry("pin", "", at=now + 30, id_="future"),
                    self.entry("all", "", at=now, id_="ok")])
        self.assertEqual(self.get()[1]["requests"], [{"id": "ok", "cmd": "all", "q": ""}])

    def test_unknown_cmd_and_empty_view_dropped(self):
        now = time.time()
        self.write([self.entry("delete", "", id_="x"), self.entry("view", "   ", id_="y"),
                    self.entry("done", "", id_="w"), self.entry("today", "", id_="z"),
                    self.entry("done", "Tests pass.", id_="d")])
        self.assertEqual(self.get()[1]["requests"], [{"id": "z", "cmd": "today", "q": ""},
                                                     {"id": "d", "cmd": "done", "q": "Tests pass."}])

    def test_malformed_file_returns_empty_and_is_removed(self):
        with open(self.queue, "w", encoding="utf-8") as f:
            f.write("{not json")
        self.assertEqual(self.get()[1]["requests"], [])
        self.assertFalse(os.path.exists(self.queue))

    def test_long_question_is_cut_and_flattened(self):
        self.write([self.entry("view", "line one\nline two " + "x" * 1000)])
        q = self.get()[1]["requests"][0]["q"]
        self.assertLessEqual(len(q), 300)
        self.assertNotIn("\n", q)


    def test_without_voice_controls_the_button_is_hidden_and_post_fails(self):
        status, data = self.get()
        self.assertEqual((status, data["listener"], data["listening"]), (200, False, False))
        self.assertEqual(self.get(method="POST", path="/api/voice/listener", body={"on": True})[0], 400)
        self.assertEqual(self.get(token=False, method="POST", path="/api/voice/listener", body={"on": True})[0], 403)

    def test_listening_follows_the_listener_lock(self):
        code = ("import msvcrt, sys, time; f = open(sys.argv[1], 'a'); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); "
                "print('locked', flush=True); time.sleep(30)") if os.name == "nt" else (
                "import fcntl, sys, time; f = open(sys.argv[1], 'a'); fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); "
                "print('locked', flush=True); time.sleep(30)")
        import subprocess
        child = subprocess.Popen([sys.executable, "-c", code, os.path.join(self.tmp, "voice.lock")], stdout=subprocess.PIPE, text=True)
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)
        self.assertEqual(child.stdout.readline().strip(), "locked")
        self.assertTrue(server.voice_listening())
        child.kill()
        child.wait()
        self.assertFalse(server.voice_listening())


if __name__ == "__main__":
    unittest.main()
