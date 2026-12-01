"""Note paths use "/" on every OS, so INDEX.md written on Windows matches the phone Action's (Linux) copy."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BRAIN = Path(__file__).resolve().parents[1]


class BuildPathsTest(unittest.TestCase):
    def test_paths_and_index_links_use_forward_slashes(self):
        notes = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, notes, ignore_errors=True)
        os.makedirs(os.path.join(notes, "projects"))
        with open(os.path.join(notes, "projects", "demo.md"), "w", encoding="utf-8") as f:
            f.write("---\nname: Demo\nstatus: active\nupdated: 2026-11-30\nsummary: A demo.\n---\n# Demo\n")
        env = dict(os.environ, BRAIN_NOTES=notes)
        code = "import sys; sys.path.insert(0, sys.argv[1]); import build; print([d['path'] for d in build.load_notes()])"
        out = subprocess.run([sys.executable, "-c", code, str(BRAIN)], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(out.stdout.strip(), "['projects/demo.md']", out.stderr[-1000:])
        subprocess.run([sys.executable, str(BRAIN / "build.py")], env=env, capture_output=True, timeout=60, check=True)
        with open(os.path.join(notes, "INDEX.md"), encoding="utf-8") as f:
            index = f.read()
        self.assertIn("(projects/demo.md)", index)
        self.assertNotIn("\\", index)


if __name__ == "__main__":
    unittest.main()
