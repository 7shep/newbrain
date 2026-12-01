"""phone.py --notify: the morning Discord message. urlopen is patched in a fresh process (phone.py fixes its notes
folder on import), and the recorded requests go to a results file so the URL never reaches the captured output."""
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BRAIN = Path(__file__).resolve().parents[1]

# A fresh process per run. The child reads its spec from stdin and writes the recorded requests to argv[3].
CODE = r"""
import json, sys, urllib.error, urllib.request
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
RESULTS = sys.argv[3]
sys.argv = ["phone.py", sys.argv[2], "--notify"]
import phone
spec = json.load(sys.stdin)
calls = []
class FakeResponse:
    status = 204
    def __enter__(self):
        return self
    def __exit__(self, *exc):
        return False
def fake_urlopen(req, timeout=None):
    calls.append({"url": req.full_url, "timeout": timeout, "headers": dict(req.header_items()),
                  "body": json.loads(req.data.decode("utf-8"))})
    if spec.get("http_error"):
        raise urllib.error.HTTPError(req.full_url, spec["http_error"], "error", {}, None)
    return FakeResponse()
code = 0
with patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
    try:
        phone.notify()
    except SystemExit as e:
        code = e.code
with open(RESULTS, "w", encoding="utf-8") as f:
    json.dump({"exit": code, "calls": calls}, f)
"""

URL = "https://discord.com/api/webhooks/123456789/abcDEF_-xyz"


def nudge(i, title, status="open", due=None, snooze_until=""):
    return ("## N-%03d · %s\n- status: %s\n- due: %s\n- snooze_until: %s\n- why: private detail %d\n"
            % (i, title, status, due or "", snooze_until, i))


class NotifyTest(unittest.TestCase):
    def setUp(self):
        self.notes = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.notes, ignore_errors=True)
        self.today = datetime.date.today()
        self.iso = lambda days: (self.today + datetime.timedelta(days=days)).isoformat()
        self.scratch = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.scratch, ignore_errors=True)

    def write_notes(self, nudges, upcoming=()):
        with open(os.path.join(self.notes, "nudges.md"), "w", encoding="utf-8") as f:
            f.write("# Nudges\n\n" + "\n".join(nudges))
        lines = "\n".join(upcoming)
        with open(os.path.join(self.notes, "now.md"), "w", encoding="utf-8") as f:
            f.write("---\nheadline: test\n---\n# Now\n\n## Upcoming\n%s\n" % lines)

    def run_notify(self, url=None, http_error=None):
        env = {k: v for k, v in os.environ.items() if k != "BRAIN_DISCORD_WEBHOOK"}
        if url is not None:
            env["BRAIN_DISCORD_WEBHOOK"] = url
        results = os.path.join(self.scratch, "results.json")
        p = subprocess.run([sys.executable, "-c", CODE, str(BRAIN / "app"), self.notes, results],
                           input=json.dumps({"http_error": http_error}), capture_output=True, text=True,
                           encoding="utf-8", env=env, timeout=180)
        with open(results, encoding="utf-8") as f:
            recorded = json.load(f)
        self.assertEqual(p.stderr, "", p.stderr[-2000:])
        return recorded["exit"], p.stdout, recorded  # the child records the exit code it would have raised

    def test_message_has_overdue_due_today_and_today_events_only(self):
        self.write_notes([
            nudge(1, "Send Priya two meeting times", due=self.iso(-76)),
            nudge(2, "Book the room", due=self.iso(0)),
            nudge(3, "Tomorrow item", due=self.iso(1)),
            nudge(4, "Done item", status="done", due=self.iso(-1)),
            nudge(5, "Declined item", status="no", due=self.iso(-1)),
            nudge(6, "No date item"),
            nudge(7, "Snoozed and expired", status="snoozed", due=self.iso(-3), snooze_until=self.iso(-1)),
            nudge(8, "Snoozed until future", status="snoozed", due=self.iso(-2), snooze_until=self.iso(5)),
            nudge(9, "Ping @everyone about it", due=self.iso(0)),
        ], upcoming=["- %s 14:30 · CISC 235 quiz" % self.today.isoformat(),
                     "- %s · Dentist" % self.today.isoformat(),
                     "- %s 09:00 · Tomorrow class" % self.iso(1)])
        code, out, rec = self.run_notify(URL)
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "notify: sent")
        (call,) = rec["calls"]
        content = call["body"]["content"]
        for wanted in ["Send Priya two meeting times (76d overdue)", "Snoozed and expired (3d overdue)",
                       "Book the room", "Ping @everyone about it", "14:30 CISC 235 quiz", "Dentist"]:
            self.assertIn(wanted, content)
        for unwanted in ["Tomorrow item", "Done item", "Declined item", "No date item",
                         "Snoozed until future", "Tomorrow class", "private detail"]:
            self.assertNotIn(unwanted, content)
        self.assertLess(content.index("**Overdue**"), content.index("**Due today**"))
        self.assertLess(content.index("**Due today**"), content.index("**Today**"))

    def test_nothing_due_sends_no_request(self):
        self.write_notes([nudge(1, "Later", due=self.iso(3))], upcoming=["- %s · Later event" % self.iso(3)])
        code, out, rec = self.run_notify(URL)
        self.assertEqual((code, out.strip(), rec["calls"]), (0, "notify: nothing today", []))

    def test_unset_env_sends_no_request(self):
        self.write_notes([nudge(1, "Due now", due=self.iso(0))])
        code, out, rec = self.run_notify(None)
        self.assertEqual((code, rec["calls"]), (0, []))
        self.assertIn("BRAIN_DISCORD_WEBHOOK not set; skipping", out)

    def test_non_discord_url_is_refused_without_echoing_it(self):
        self.write_notes([nudge(1, "Due now", due=self.iso(0))])
        bad = "https://evil.example/api/webhooks/1/abc"
        code, out, rec = self.run_notify(bad)
        self.assertEqual((code, rec["calls"]), (1, []))
        self.assertIn("is not a Discord webhook URL", out)
        self.assertNotIn("evil.example", out)

    def test_valid_url_posts_safely_and_writes_no_files(self):
        self.write_notes([nudge(1, "Ping @everyone about it", due=self.iso(0)),
                          nudge(2, "Huge " + "x" * 400, due=self.iso(-1))])
        before = sorted(str(p) for p in Path(self.notes).rglob("*"))
        code, out, rec = self.run_notify(URL)
        self.assertEqual(code, 0)
        self.assertNotIn("123456789", out)
        self.assertNotIn("webhooks", out)
        self.assertEqual(out.strip(), "notify: sent")
        (call,) = rec["calls"]
        self.assertEqual(call["url"], URL)
        self.assertEqual(call["body"]["allowed_mentions"], {"parse": []})
        self.assertEqual(call["body"]["username"], "Brain")
        self.assertLessEqual(len(call["body"]["content"]), 1900)
        self.assertIn("@everyone", call["body"]["content"])
        self.assertTrue(call["headers"]["User-agent"].startswith("DiscordBot"))
        self.assertEqual(before, sorted(str(p) for p in Path(self.notes).rglob("*")))

    def test_http_error_reports_status_without_the_url(self):
        self.write_notes([nudge(1, "Due now", due=self.iso(0))])
        code, out, rec = self.run_notify(URL, http_error=404)
        self.assertEqual(code, 1)
        self.assertIn("404", out)
        self.assertNotIn("123456789", out)
        self.assertNotIn("webhooks", out)


if __name__ == "__main__":
    unittest.main()
