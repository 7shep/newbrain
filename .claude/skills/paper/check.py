#!/usr/bin/env python3
"""Check a paper's numbers and citations. Standard library only (uses curl).

    check.py paper/                 check paper/main.tex and paper/refs.bib
    check.py paper/ --offline       skip the arXiv and link checks
    check.py bib 2608.26130 ...     print BibTeX from arXiv's own records

A number passes if it appears in experimental_log.md, setup.md or sources.md.
That shows it has a source, not that the sentence uses it correctly.
Lines between "% check:off" and "% check:on" (plot styling) are skipped.
"""
import re
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

EVIDENCE = ("experimental_log.md", "setup.md", "sources.md")
ATOM = {"a": "http://www.w3.org/2005/Atom"}
NUMBER = re.compile(r"(?<![A-Za-z\d.])\d+(?:[.,]\d+)*")


def norm(number):
    return number.replace(",", "")


def plain(text):
    text = re.sub(r"\\[a-zA-Z]+|\\.|[{}$]", "", text)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def paper_numbers(tex):
    """(line number, number) for each number in the body text."""
    found, skip = [], False
    body = tex.find(r"\begin{document}")
    first = tex[:max(body, 0)].count("\n")
    for i, line in enumerate(tex.split("\n"), 1):
        if "% check:off" in line:
            skip = True
        elif "% check:on" in line:
            skip = False
        if not skip and i > first:
            line = re.sub(r"(?<!\\)%.*", "", line)
            line = re.sub(r"\\(?:cite[a-z]*|ref|label|url|href|input|includegraphics|vspace|hspace)\*?"
                          r"(?:\[[^\]]*\])*\{[^}]*\}", " ", line)
            line = line.replace("{,}", ",").replace(r"\,", ",")
            found += [(i, m.group()) for m in NUMBER.finditer(line)]
    return found


def bib_entries(bib):
    out = {}
    for m in re.finditer(r"@\w+\{\s*([^,\s]+)\s*,(.*?)\n\}", bib, re.S):
        fields = dict((k.lower(), v.strip()) for k, v in re.findall(
            r"^\s*(\w+)\s*=\s*\{(.*)\}\s*,?\s*$", m.group(2), re.M))
        out[m.group(1)] = fields
    return out


def cited_keys(tex):
    tex = re.sub(r"(?<!\\)%.*", "", tex)
    return {k.strip() for m in re.finditer(r"\\cite[a-z]*\*?(?:\[[^\]]*\])*\{([^}]*)\}", tex)
            for k in m.group(1).split(",")}


def curl(*args):
    return subprocess.run(["curl", "-sSL", "-m", "20", *args], capture_output=True, text=True)


def arxiv(ids):
    """{id: (title, [authors], year)}; raises if arXiv can't be read."""
    r = curl("-G", "https://export.arxiv.org/api/query", "--data-urlencode",
             "id_list=" + ",".join(ids), "--data-urlencode", "max_results=%d" % len(ids))
    try:
        feed = ET.fromstring(r.stdout)
    except ET.ParseError:
        raise RuntimeError("arXiv gave no readable answer: " + (r.stderr or r.stdout)[:120])
    out = {}
    for e in feed.findall("a:entry", ATOM):
        text = lambda tag: re.sub(r"\s+", " ", e.findtext("a:" + tag, "", ATOM)).strip()
        key = re.sub(r"v\d+$", "", text("id").split("/abs/")[-1])
        out[key] = (text("title"), [a.findtext("a:name", "", ATOM) for a in e.findall("a:author", ATOM)],
                    text("published")[:4])
    return out


def check(folder, offline=False):
    """Return (problems, notes)."""
    problems, notes = [], []
    tex = (folder / "main.tex").read_text(encoding="utf-8")
    bib_file = folder / "refs.bib"
    bib = bib_entries(bib_file.read_text(encoding="utf-8")) if bib_file.exists() else {}

    known = set()
    for name in EVIDENCE:
        if (folder / name).exists():
            known |= {norm(n) for n in NUMBER.findall((folder / name).read_text(encoding="utf-8"))}
        else:
            problems.append("missing evidence file: " + name)
    numbers = paper_numbers(tex)
    for line, n in numbers:
        if norm(n) not in known:
            problems.append("main.tex:%d: number %s is not in the evidence files" % (line, n))
    notes.append("%d numbers checked" % len(numbers))

    cited = cited_keys(tex)
    problems += ["cited but not in refs.bib: " + k for k in sorted(cited - set(bib))]
    problems += ["in refs.bib but never cited: " + k for k in sorted(set(bib) - cited)]
    for heading in ("Limitations", "AI use"):
        if not re.search(r"\\section\*?\{" + heading, tex):
            problems.append("no section called " + heading)
    for word in ("TODO", "TITLE", "DATE", "??"):
        if word in tex:
            problems.append("placeholder left in main.tex: " + word)

    if offline:
        notes.append("citations NOT checked online")
        return problems, notes
    ids = {f["eprint"]: k for k, f in bib.items() if "eprint" in f}
    if ids:
        try:
            real = arxiv(sorted(ids))
        except RuntimeError as err:
            problems.append(str(err))
            real = None
        for eid, key in sorted(ids.items()) if real is not None else []:
            if eid not in real:
                problems.append("%s: arXiv has no paper %s" % (key, eid))
                continue
            title, authors, _ = real[eid]
            if plain(title) != plain(bib[key].get("title", "")):
                problems.append("%s: title differs from arXiv: %s" % (key, title))
            if [plain(a) for a in authors] != [plain(a) for a in bib[key].get("author", "").split(" and ")]:
                problems.append("%s: authors differ from arXiv: %s" % (key, ", ".join(authors)))
    links = [(k, f["url"]) for k, f in bib.items() if "url" in f and "eprint" not in f]
    links += [("main.tex", u) for u in sorted(set(re.findall(r"\\(?:url|href)\{([^}]*)\}", tex)))]
    with ThreadPoolExecutor(4) as pool:
        codes = pool.map(lambda kv: curl("-o", "/dev/null", "-w", "%{http_code}", kv[1]).stdout, links)
    for (key, url), code in zip(links, codes):
        if code != "200":
            problems.append("%s: %s answered %s" % (key, url, code or "nothing"))
    notes.append("%d arXiv entries and %d links checked" % (len(ids), len(links)))
    return problems, notes


def print_bib(ids):
    real = arxiv(ids)
    for i in ids:
        if i not in real:
            sys.exit("arXiv has no paper " + i)
        title, authors, year = real[i]
        key = plain(authors[0].split()[-1]).replace(" ", "") + year + plain(title).split()[0]
        print("@misc{%s,\n  title = {{%s}},\n  author = {%s},\n  year = {%s},\n  eprint = {%s},\n"
              "  archivePrefix = {arXiv},\n  howpublished = {\\href{https://arxiv.org/abs/%s}{arXiv:%s}}\n}\n"
              % (key, title, " and ".join(authors), year, i, i, i))


def main(argv):
    if len(argv) > 1 and argv[0] == "bib":
        print_bib(argv[1:])
        return 0
    if not argv:
        print(__doc__)
        return 2
    problems, notes = check(Path(argv[0]), "--offline" in argv)
    print("\n".join(["FAIL " + p for p in problems] + ["ok   " + n for n in notes]))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
