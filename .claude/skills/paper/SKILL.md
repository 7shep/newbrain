---
name: paper
description: Use when Alex invokes /paper, or asks to turn a project's results into a research paper, technical report or write-up for GitHub. Recomputes the numbers from raw data, finds and verifies related work, drafts a LaTeX paper, checks every number and citation, reviews it harshly, and builds a PDF.
---

# Paper

Turn results that already exist into a short, honest paper on GitHub. Adapted from the stages in [PaperOrchestra](https://github.com/google-research/paper-orchestra) (Apache 2.0), with its "never explicitly state a limitation" rule reversed.

Runs on Claude Code. No other model API key is needed. Don't spawn subagents unless Alex asks.

## Before starting

- Find the experiment: a repo with **raw results** (logs, JSONL, CSV). A summary someone wrote is not raw data.
- No raw results? Stop and say so. Offer to design the experiment instead. Never write up results that don't exist.
- Work on a branch, in `paper/` inside the project's own repo.
- Default target is Alex's GitHub. If a venue is named, read its page length and AI-use rules first; some ban AI-written papers.

## Stages

**1. Evidence.** Write `paper/facts.py` (standard library), which recomputes every number from the raw data into `paper/experimental_log.md`. Then:
- Compare against any existing report. Where they differ, find out why before going on.
- Read raw transcripts for the failures and the surprising successes, not only the totals.
- Put facts that aren't computed (versions, settings) in `paper/setup.md`, each with the file it came from.

**2. Related work.** Search arXiv and the web for work that already answers the question. Read the full text of the closest two or three papers, including limitations and appendices. In `paper/sources.md`, record for each source what it says, with a short quote and where it is.
- Make BibTeX with `check.py bib <arXiv id>...`. Never type an arXiv entry from memory.
- If someone has already answered it, tell Alex before drafting.

**3. Claims.** Write `paper/claims.md`: 3-5 claims, each with its evidence, and what the evidence can't show. Mark analyses chosen after seeing the data as **exploratory**. If two things changed at once, the claim is about both together.

**4. Draft.** `paper/main.tex` from [template.tex](template.tex). Order: problem, what was done, results, what went wrong, related work, limitations, conclusion.
- Plain words and short sentences. The title and abstract claim no more than `claims.md` does.
- Use the sample size next to every percentage. Report failures and costs next to gains.
- Don't say a result beats or refutes a paper that wasn't tested under the same conditions.
- Draw figures in pgfplots from logged numbers.
- Required sections: **Limitations** and **AI use** (what AI did, plainly).

**5. Check.** `python3 <skill dir>/check.py paper/`. Fix the cause of each failure. Never add a number to the evidence files just to make it pass. The checker only proves a number exists in the evidence, not that the sentence uses it correctly, so also read each number in context against the log.

**6. Review.** Reread the PDF as a tough reviewer who wants to reject it. List the three strongest objections in `paper/review.md`. Fix what writing can fix; put the rest in Limitations. If an objection needs a new experiment, say so to Alex rather than hiding it.

**7. Build.** `tectonic paper/main.tex`, then look at every page as an image for overflow, broken references and unreadable figures.

## Hand over

Give Alex, in plain words:
- the main finding and the weakest point;
- anything that contradicts earlier notes or the project's README;
- five questions an interviewer would ask, with where in the paper each answer is. Alex should be able to explain all of it.

Commit locally. **Ask before pushing or publishing a paper**: it goes out under Alex's name, so Alex reads it first.
