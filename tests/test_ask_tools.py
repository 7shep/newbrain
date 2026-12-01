"""The Ask agent's tools: read-only Read/Grep/Glob inside the notes folder, and no tools anywhere else.

subprocess.run is mocked, so no real claude runs and no live notes are read. Only /api/view and phone ask_claude
pass read_notes=True; the board (Arrange) call keeps its empty tool list.
"""
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import server  # noqa: E402

# phone.py reads its own flags from argv and sets environment variables when it is imported, so import it with both
# undone afterwards.
_argv, _env = sys.argv, dict(os.environ)
sys.argv = sys.argv[:1]
try:
    import phone  # noqa: E402
finally:
    sys.argv = _argv
    os.environ.clear()
    os.environ.update(_env)

DATE = "2026-11-30"
ITEMS = [{"key": "t:a", "title": "A", "score": 10, "summary": "", "why": ""}]


def fake_run(cmd, **kwargs):
    return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({"structured_output": {}}), stderr="")


class ClaudeJsonToolsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.notes = os.path.join(self.tmp, "notes")
        os.makedirs(self.notes)
        p = patch.object(server, "NOTES", self.notes)
        p.start()
        self.addCleanup(p.stop)
        p = patch("server.subprocess.run", side_effect=fake_run)
        self.run = p.start()
        self.addCleanup(p.stop)

    def call(self, **kwargs):
        server.claude_json("haiku", "low", "sys", {"q": "x"}, {"type": "object"}, **kwargs)
        cmd = self.run.call_args[0][0]
        return cmd, self.run.call_args[1]["cwd"]

    @staticmethod
    def value_after(cmd, flag):
        return cmd[cmd.index(flag) + 1]

    def test_read_notes_grants_read_only_tools_in_the_notes_folder(self):
        cmd, cwd = self.call(read_notes=True)
        self.assertEqual(self.value_after(cmd, "--tools"), "Read,Grep,Glob")
        self.assertIn("--restricted", cmd)
        self.assertIn("--safe-mode", cmd)
        self.assertEqual(self.value_after(cmd, "--permission-mode"), "dontAsk")
        disallowed = self.value_after(cmd, "--disallowedTools").split(",")
        for tool in ("Edit", "Write", "Bash"):
            self.assertIn(tool, disallowed)
        self.assertEqual(cwd, self.notes)

    def test_read_notes_tools_never_include_a_write_or_shell_tool(self):
        cmd, _ = self.call(read_notes=True)
        self.assertEqual(cmd.count("--tools"), 1)
        tools = self.value_after(cmd, "--tools").split(",")
        for tool in ("Edit", "Write", "Bash"):
            self.assertNotIn(tool, tools)

    def test_read_notes_hides_secret_files_and_variadic_flags_end_cleanly(self):
        cmd, _ = self.call(read_notes=True)
        denied = self.value_after(cmd, "--disallowedTools").split(",")
        for rule in ("Read(./calendar_sources.json)", "Read(./.env*)", "Read(./.git/**)", "Read(./.brain/**)"):
            self.assertIn(rule, denied)
        for flag in ("--tools", "--disallowedTools"):  # a variadic <tools...> must not swallow the next flag
            self.assertTrue(cmd[cmd.index(flag) + 2].startswith("--"))

    def test_without_read_notes_there_are_no_tools_and_no_notes_cwd(self):
        cmd, cwd = self.call()
        self.assertEqual(self.value_after(cmd, "--tools"), "")
        self.assertNotIn("--restricted", cmd)
        self.assertNotEqual(cwd, self.notes)

    def test_read_notes_with_missing_notes_folder_fails_closed(self):
        missing = os.path.join(self.tmp, "missing")
        with patch.object(server, "NOTES", missing):
            cmd, cwd = self.call(read_notes=True)
        self.assertEqual(self.value_after(cmd, "--tools"), "")
        self.assertNotIn("--restricted", cmd)
        self.assertNotEqual(cwd, missing)


class RouteCallsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        for target, value in ((server, "NOTES"), (server, "today")):
            p = patch.object(target, value, self.tmp if value == "NOTES" else (lambda: DATE))
            p.start()
            self.addCleanup(p.stop)
        p = patch.object(server.SYNC, "commit", return_value=True)
        p.start()
        self.addCleanup(p.stop)
        server.TOUCHED.clear()
        self.srv = server.Server(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def post(self, path, body):
        conn = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1])
        conn.request("POST", path, json.dumps(body), {"Content-Type": "application/json",
                                                      "X-Brain-Token": server.TOKEN})
        response = conn.getresponse()
        data = json.loads(response.read() or b"{}")
        conn.close()
        return response.status, data

    def test_view_reads_notes(self):
        with patch.object(server, "claude_json", return_value={"title": "T", "answer": "A.", "panels": []}) as call:
            status, data = self.post("/api/view", {"q": "what is open?", "items": ITEMS})
        self.assertEqual(status, 200, data)
        self.assertIs(call.call_args.kwargs.get("read_notes"), True)
        self.assertEqual(call.call_args.kwargs.get("timeout"), 240)

    def test_board_arrange_does_not_read_notes(self):
        with patch.object(server, "claude_json", return_value={"scores": [], "tiles": []}) as call:
            status, data = self.post("/api/board", {"items": ITEMS})
        self.assertEqual(status, 200, data)
        self.assertIs(call.call_args.kwargs.get("read_notes", False), False)


class PhoneAskTest(unittest.TestCase):
    def test_phone_ask_claude_reads_notes(self):
        with patch.object(phone.server, "claude_json", return_value={"answers": []}) as call:
            phone.ask_claude("everyday", "sys", {"notes": {}, "questions": []}, {"type": "object"})
        self.assertIs(call.call_args.kwargs.get("read_notes"), True)
        self.assertEqual(call.call_args.kwargs.get("timeout"), 240)


if __name__ == "__main__":
    unittest.main()
