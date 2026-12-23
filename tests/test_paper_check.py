import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parents[1] / ".claude/skills/paper/check.py"
spec = importlib.util.spec_from_file_location("paper_check", SKILL)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

TEX = r"""\documentclass[10pt]{article}
\begin{document}
Success rose from 53\% to 98\% with 11{,}000 tokens \cite{a2026x}. % 777
% check:off
width=123
% check:on
\section{Limitations}
\section*{AI use}
\end{document}
"""
BIB = """@misc{a2026x,
  title = {{A \\"Uber Title}},
  author = {Ann Lee and Bo Li},
  eprint = {2601.00001},
  url = {https://arxiv.org/abs/2601.00001}
}
"""
REAL = {"2601.00001": ("A Uber title", ["Ann Lee", "Bo Li"], "2026")}


class PaperCheckTest(unittest.TestCase):
    def run_check(self, tex=TEX, bib=BIB, log="53% 98% 11,000", real=REAL, offline=False):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            for name, text in (("main.tex", tex), ("refs.bib", bib), ("experimental_log.md", log),
                               ("setup.md", ""), ("sources.md", "")):
                (folder / name).write_text(text, encoding="utf-8")
            with mock.patch.object(check, "arxiv", return_value=real):
                return check.check(folder, offline)[0]

    def test_clean_paper_passes(self):
        self.assertEqual(self.run_check(), [])

    def test_unsourced_number_fails_with_its_line(self):
        self.assertEqual(self.run_check(log="53 11,000"),
                         ["main.tex:3: number 98 is not in the evidence files"])

    def test_number_must_match_whole(self):
        self.assertTrue(self.run_check(log="53% 198% 98.5 11,000"))

    def test_checking_resumes_after_skipped_block(self):
        tex = TEX.replace("% check:on\n", "% check:on\nbut 456 here\n")
        self.assertIn("number 456", self.run_check(tex=tex)[0])

    def test_undefined_and_unused_citations(self):
        got = self.run_check(tex=TEX.replace("a2026x", "ghost"))
        self.assertEqual(got, ["cited but not in refs.bib: ghost", "in refs.bib but never cited: a2026x"])

    def test_invented_paper_wrong_title_and_wrong_author(self):
        self.assertIn("arXiv has no paper", self.run_check(real={})[0])
        self.assertIn("title differs", self.run_check(real={"2601.00001": ("Other", ["Ann Lee", "Bo Li"], "2026")})[0])
        self.assertIn("authors differ", self.run_check(real={"2601.00001": ("A Uber title", ["Ann Lee"], "2026")})[0])

    def test_required_sections(self):
        self.assertEqual(self.run_check(tex=TEX.replace(r"\section{Limitations}", "")),
                         ["no section called Limitations"])


if __name__ == "__main__":
    unittest.main()
