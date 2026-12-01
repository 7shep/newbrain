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
        p = patch.object(server, "VOICE_QUEUE", self.queue)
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

    def get(self, token=True):
        conn = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1])
        headers = {"X-Brain-Token": server.TOKEN} if token else {}
        conn.request("GET", "/api/voice", headers=headers)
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
        self.assertEqual(data, {"requests": [{"id": "a", "cmd": "view", "q": "exam week"},
                                             {"id": "b", "cmd": "pin", "q": ""}]})
        self.assertFalse(os.path.exists(self.queue))
        self.assertEqual(self.get()[1], {"requests": []})

    def test_stale_and_future_entries_dropped(self):
        now = time.time()
        self.write([self.entry("pin", "", at=now - 61, id_="old"), self.entry("pin", "", at=now + 30, id_="future"),
                    self.entry("all", "", at=now, id_="ok")])
        self.assertEqual(self.get()[1]["requests"], [{"id": "ok", "cmd": "all", "q": ""}])

    def test_unknown_cmd_and_empty_view_dropped(self):
        now = time.time()
        self.write([self.entry("delete", "", id_="x"), self.entry("view", "   ", id_="y"),
                    self.entry("today", "", id_="z")])
        self.assertEqual(self.get()[1]["requests"], [{"id": "z", "cmd": "today", "q": ""}])

    def test_malformed_file_returns_empty_and_is_removed(self):
        with open(self.queue, "w", encoding="utf-8") as f:
            f.write("{not json")
        self.assertEqual(self.get()[1], {"requests": []})
        self.assertFalse(os.path.exists(self.queue))

    def test_long_question_is_cut_and_flattened(self):
        self.write([self.entry("view", "line one\nline two " + "x" * 1000)])
        q = self.get()[1]["requests"][0]["q"]
        self.assertLessEqual(len(q), 300)
        self.assertNotIn("\n", q)


if __name__ == "__main__":
    unittest.main()
