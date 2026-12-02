"""Without --notes or $BRAIN_NOTES, the notes folder is personal-notes/ inside the checkout when it exists, else the
checkout's parent; never the Desktop a checkout happens to sit on."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BRAIN = Path(__file__).resolve().parents[1]


def notes_for(module, cwd, extra_path):
    env = {k: v for k, v in os.environ.items() if k != "BRAIN_NOTES"}
    code = "import sys; sys.argv = ['x']; sys.path.insert(0, %r); import %s; print(%s.NOTES)" % (str(extra_path), module, module)
    out = subprocess.run([sys.executable, "-c", code], cwd=cwd, env=env, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip().splitlines()[-1]


class NotesDefaultTest(unittest.TestCase):
    def test_build_prefers_personal_notes_inside_the_checkout(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        checkout = os.path.join(tmp, "brain")
        os.makedirs(checkout)
        shutil.copy(BRAIN / "build.py", checkout)
        self.assertEqual(notes_for("build", tmp, checkout), os.path.abspath(tmp))
        os.makedirs(os.path.join(checkout, "personal-notes"))
        self.assertEqual(notes_for("build", tmp, checkout), os.path.join(os.path.abspath(checkout), "personal-notes"))

    def test_server_matches_this_checkout(self):
        inside = BRAIN / "personal-notes"
        want = str(inside) if inside.is_dir() else str(BRAIN.parent)
        self.assertEqual(notes_for("server", str(BRAIN), BRAIN / "app"), want)


if __name__ == "__main__":
    unittest.main()
