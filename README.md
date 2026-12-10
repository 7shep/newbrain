# brain

[![tests](https://github.com/7shep/newbrain/actions/workflows/tests.yml/badge.svg)](https://github.com/7shep/newbrain/actions/workflows/tests.yml)

## About this fork

This is my fork of [zacfink/brain](https://github.com/zacfink/brain). Most of what makes Brain work comes from
upstream and is reused as-is:

- **The notes system:** the folder of plain markdown notes, its formats ([FORMATS.md](FORMATS.md)), the index
  `build.py` generates, session notes, capture, habits, notes to self, people and projects.
- **The phone app** (`mobile/`): the home-screen app backed by a private GitHub repo and its sync queue, with only small
  additions here (daily tasks, answering voice questions through `claude -p`).

What this fork changes is mostly the desktop app and what runs around it:

- **A new home screen, the Split Focus Stage.** The left side is generative: a 4-day timeline by default, and Claude's
  answer with its own widgets (a progress ring, a timed plan, a checklist) when you ask something. The right side is
  constant: rings for daily tasks, study focus and routines (plus a Test / Assign ring on days something is due) and
  Actions / Agents / Projects tabs. The full tile board is still one click away under All panels.
- **Ask your notes:** Claude builds a view around a question, saves the panels it composes and reuses them. Ask reads
  the notes read-only.
- **Voice:** [voice-controls](https://github.com/7shep/voice-controls) drives the page ("show me …", "pin that",
  "go back"), with a mic button to start and stop the listener.
- **Study sessions and daily tasks:** a study timer with session history, and a daily checklist generated from study
  and weekly routine preferences.
- **Background agents:** headless Claude Code agents started from the Agents tile, plus buttons for the weekly
  internship run, checking Gmail for internship replies, drafting LinkedIn posts, a morning dev log, and a clubkit tile
  with clubkit's MCP tools. Each run commits what it changed in the notes.
- **Routines and the morning brief:** cloud routines shown in a tile, and the morning brief on the daily list.
- **Session context:** Claude Code hooks that save session notes and start sessions with calendar context; Up next
  refreshes hourly.
- **Themes:** a Glass liquid-glass family, Alpine (crisp frosted glass over a soft sky, lavender and
  mint room), then Stained glass, the default (the board as a leaded window).
- **Also:** local LaTeX rendering, the `/wild` and `/apply-internships` skills, a background sync that pulls every minute,
  and Windows fixes throughout.

Treat the upstream biography and the fictional notes in `example/` as examples, not facts about Alex.

A personal "digital brain" for working with Claude Code: a folder of plain
markdown notes that Claude reads instead of re-deriving context every session, plus a small local app to browse and
act on them.

![Brain app running on the example notes](docs/screenshot.png)

- **Cover story:** Claude writes a magazine-style headline about your week after real work.
- **Study sessions:** Start/Stop controls, a live timer, timestamped history, interruption recovery, and a Tutor Genome with evidence and retraction. Windows attempts Discord DND using desktop accessibility controls. See [the study session guide](docs/study.md). Phone shows synced history read-only.
- **Daily tasks:** a small checklist for everyday tasks: add, check off, or remove items. Starts empty at local midnight; past lists stay in dated Markdown notes. Available on desktop and phone (phone changes use the existing sync queue). When the morning routine has written `daily/YYYY-MM-DD-briefing.md` for today, the tile shows its one-line summary and a link to the full brief.
- **Notes to self:** reminders Claude adds only when they help. You can mark them Done (with confetti), snooze them, or say "Not doing this", which retires them for good.
- **Projects:** hide the ones you're not working on; they wait under "Show hidden".
- **How Claude adapts to you:** habits Claude follows every session. Claude can *propose* a new one, and you switch each on or off. You can also brainstorm a habit in the app, and Claude talks it through with you next session. Past habits stay out of the way.
- **⌘K capture:** type a thought, idea, to-do or person. Claude files it into the right note next session.
- **Ideas board:** mark ideas done or dismiss them.
- **Edit in place:** every note, person and project page opens in a side panel with a live markdown preview. ⌘S saves the file.
- **Reopen anything:** copy the command to resume a past Claude chat, open a project in VS Code, or open its live site.
- **Map of everything:** if you've run graphify on your notes (`graphify-out/graph.json`), a Map tile draws the knowledge graph in the app's colours. Hover a dot to see its links, click to open its note, use the legend to focus one cluster, or search it: type a few letters and it suggests matching ideas and clusters, then flies to the one you pick.
- **Themes:** nine families, each with its own modes: Alpine (Light, Dark or Auto, crisp icy frosted glass over a soft sky, lavender and mint room), Classic and Brain (Light, Soft light, Dark, Soft dark, or Auto to follow your system), Glass (Light, Dark or Auto, frosted "liquid glass" tiles, bars and panels floating over a soft, warm room), Mac glass (Light, Dark or Auto: see-through in the Mac app, where the desktop shows through), plus four unique ones, Phosphor, Riso, Swiss and Stained glass (the default: Day, Night or Auto; the board becomes a leaded window, each tile a pane of tinted glass, set in Anthropic Sans where it is installed and Alegreya Sans otherwise). Pick one in **Settings** on either device (`LOCK` at the top of `app/theme.js` can pin the picker to one family); with **Sync theme** on (the default, a switch on each) the other follows (shared through `claude/theme.json`), and off each keeps its own.
- **Everything we've done:** one self-contained note per session, in a full-width timeline.
- **People & me:** your profile and contacts, in the People tile on the board.
- **On your phone:** a home-screen app with the cover, Up next, Notes to self, projects, ideas, habits and capture. It works with your laptop off, using a private GitHub repo as the backend. [Set it up →](#on-your-phone)
- **Background agents:** start a headless Claude Code agent on any task from the Agents tile, or let anything you capture start one that files it or does it. [More →](#background-agents-optional)
- **Stats:** prompts sent, sessions, subagents, tool calls, tokens and storage, with 30-day charts, read straight from Claude Code's transcripts (`~/.claude/projects`).
- **How well Claude knows you:** Claude logs each bet it makes about what you'll want (a recommended option, a guess, a draft), and Brain scores its calibration.
- **Routines:** your Claude Code routines (scheduled cloud agents) with their schedule and last run; run, pause or resume one from the Mac, see which look unnecessary, and pick from suggested new ones in Capture (Routine). The phone shows them read-only.

Everything is plain markdown on your machine. The app is a few small Python files plus one HTML file, uses only the
standard library, has no build step, and runs on macOS, Windows and Linux.

![A person page open in the side panel](docs/page.png)

## Upstream usage example (Zac, not Alex)

I've run every Claude Code session through this since May 2026: 49 sessions across 13 projects, with 15 habits Claude
follows on every session. A few things it has shipped:

- **[qweb.dev](https://qweb.dev)**, the 2026 site for Queen's Web Development Club, which I co-chair: rebuilt in
  React + Supabase and shipped through PRs.
- **[zacfinkelstein.ca](https://zacfinkelstein.ca)**, my portfolio.
- The weekly admin of a full course load: syllabi into my calendar, lab prep, reminders.

The habits are the part I'd copy. Each one exists because something went wrong once. For example, I brought Claude a
popular "LLM council" skill (11 subagents per question). It argued me out of it: same model, fake independence, and
10–20× the tokens for an answer I can get by asking. That argument became a habit: **when I pitch a project, Claude
argues against it first.**

### My setup

**The 16 habits Claude follows every session** (from `claude/habits.md`; each started as something that went wrong once):

| How we talk | How Claude works | What Claude never does |
|---|---|---|
| Lead with the answer, keep it short | Read the brain first, write it back after | Invent facts about my club; real content only |
| Pitch one practical thing, then move far | Check my notes before trawling email and calendar | Relitigate a decision I've already made |
| Argue against a new project idea before building it | Open a task list when work has 3+ steps | Reach me through the terminal (it's the calendar; my laptop stays home) |
| Let me pick more than one answer | Check both calendars before proposing times | Trust a branch other than `main` on the club site |
| Interested, not eager, in outreach | Open finished files for me, and commit + push notes after updating them | Treat an iCloud-synced Desktop like a normal folder |

**Skills I wrote:**
- [`/wild`](.claude/skills/wild/SKILL.md): the one exception to "argue first". When I say "go wild", Claude generates 40+ ideas across 8
  forced angles (absurd scale, wrong medium, flip the user, collide my projects, cog sci, startup-in-10-days,
  anti-idea, pure bit), pushes the 5 strangest further, then lands on exactly two: one doable this month and one pure
  fun. Tested against a no-skill baseline: 12 sensible ideas became 45 across every angle, 7 of them physical.
  **Make your own:** paste this into Claude Code and it builds a `/wild` around your projects, your field and your
  constraints, then test-runs it on one of your projects:

  ```text
  Make me a personal /wild skill for Claude Code: a mode I trigger by saying "go wild" that floods me with over-the-top ideas, then lands on the two worth doing.

  Use https://github.com/zacfink/brain/blob/main/skills/wild/SKILL.md as the template. Keep its shape exactly: the flood (40+ one-line ideas under forced lenses, at least 4 per lens), mutate (push the 5 strangest one level further), land it (exactly two picks: "wild but doable this month" with a first step, and "pure fun"), then stop. Keep its common-mistakes table.

  Personalize it to me:
  1. First look for context about me: a CLAUDE.md, a notes folder (like ~/Notes/INDEX.md), my repos. Then ask me at most 3 short questions to fill gaps: my projects, what I study or work on, and my real constraints (time, money, gear, where I usually am).
  2. Rewrite the "Collide projects" lens with my actual projects, and the "Cog sci mode" lens as the deep field I care about (swap it for mine, e.g. economics, biology, music).
  3. Replace one lens with one invented for me. For a designer that might be "make it ugly on purpose"; for a founder, "sell it to your harshest customer".
  4. Rewrite the Grounding section to point at wherever my context actually lives.
  5. Update the description's trigger phrases to include how I'd naturally ask.

  Save it to ~/.claude/skills/wild/SKILL.md. Then test it: run it once on one of my real projects and show me the result, so I can see it works before I rely on it.
  ```

The tailored skill in this fork lives in `.claude/skills/wild/SKILL.md`, a real directory tracked in Git so Windows does not need symlink support. Open Claude Code in this repository and run `/wild` or say "go wild". Start a fresh Claude Code session after pulling if it is missing from the skill list. The home-directory installation in the prompt above is optional for use outside this repository and must be installed separately on each computer.

**What I build on:** [Superpowers](https://github.com/obra/superpowers) (brainstorm, then spec, then plan, then
test-first for anything real), [graphify](https://github.com/safishamsi/graphify) (the Map), and the impeccable
design plugin for UI work. Brain is the glue: it's where the habits, the specs and every session's outcome live.

## Start from scratch (one prompt)

**Pick the one that fits you:**
- **Starting fresh** (no notes yet, or you'd rather begin clean): use the prompt right below. Claude interviews you.
- **Already keep notes somewhere** (an Obsidian vault, a Notion or Apple Notes export, a folder of markdown): skip to
  [From the notes you already have](#from-the-notes-you-already-have). Claude reads them instead of interviewing you.

New to Brain? Paste this into [Claude Code](https://claude.com/claude-code) and answer its questions. It does every
step below for you and ends by giving you a link to open on your phone.

```text
Set up Brain (https://github.com/7shep/newbrain) for me from scratch. Work through it step by step, tell me what
each step is for in one line, and ask me before anything that touches my accounts.

1. Clone https://github.com/7shep/newbrain.git into ~/Notes/.brain (keep anything already in ~/Notes), link
   ~/Notes/.brain/bin/brain into ~/.local/bin (create it, and add it to my shell profile's PATH if it isn't
   there), and read ~/Notes/.brain/README.md and FORMATS.md before going on.
2. Interview me briefly: my name, what I do, my active projects, people I work with, anything due in the next two
   weeks. Then write my first notes in the FORMATS.md shapes: me.md, now.md, one page per project, people pages,
   nudges.md, ideas.md, inbox.md and claude/habits.md (two or three habits from what I told you, status "proposed").
   If you can see my projects folder, calendar or email, use them to fill gaps, and say what you took from where.
3. Connect yourself: follow Connect Claude Code below, merging into ~/.claude/settings.json and my CLAUDE.md
   (don't overwrite existing hooks or instructions). Then run python3 ~/Notes/.brain/build.py.
4. Start the app with `brain` and check it opens at http://127.0.0.1:4747. On a Mac, ask me whether I want it as
   an app; if yes, run ~/Notes/.brain/mac/build.sh (needs Xcode's command line tools) to make ~/Applications/Brain.app.
5. Phone (ask me first): add ".brain/" to ~/Notes/.gitignore, create a PRIVATE GitHub repo "notes" with gh,
   add docs/notes-workflow.yml as .github/workflows/brain.yml plus phone/queue/.gitkeep, commit and push, and wait
   for the Action's first run to write phone/state.json.
6. Walk me through making the phone key (README → On your phone, step 3); I paste it to you. Then give me my
   one-tap install link: https://7shep.github.io/newbrain/mobile/#c= followed by base64 of
   {"repo":"<me>/notes","token":"<key>"}. Tell me to open it in Safari, tap Share → Add to Home Screen, and treat
   the link like a password. Don't save the key anywhere.
7. Finish with a short list: what's set up, what I should try first, and anything that didn't work.
```

### From the notes you already have

**For you if** you already keep notes in an Obsidian vault, a Notion or Apple Notes export, or any folder of
markdown or text, and want Brain built from them. Claude only reads that folder: it never moves, edits or deletes
anything in it, and your Brain notes go in their own `~/Notes` folder. Starting with nothing? Use the prompt above.

```text
Set up Brain (https://github.com/zacfink/brain) for me from the notes I already have. Work through it step by step,
tell me what each step is for in one line, and ask me before anything that touches my accounts.

1. Ask me where my existing notes are (an Obsidian vault, a Notion or Apple Notes export, or any folder of markdown
   or text). Treat that folder as read-only: never move, rename, edit or delete anything in it. If it is ~/Notes
   itself, stop and ask me where Brain's notes should go instead.
2. Clone https://github.com/zacfink/brain.git into ~/Notes/.brain (keep anything already in ~/Notes), link
   ~/Notes/.brain/bin/brain into ~/.local/bin (create it, and add it to my shell profile's PATH if it isn't
   there), and read ~/Notes/.brain/README.md and FORMATS.md before going on.
3. Skim my existing notes and tell me in a few lines what you found: active projects, people, anything due soon,
   recurring themes. Ask me at most 3 short questions to fill gaps.
4. Draft my Brain notes in the FORMATS.md shapes from what you found: me.md, now.md, one page per active project,
   people pages, nudges.md, ideas.md, inbox.md and claude/habits.md (two or three habits, status "proposed").
   After each fact, note which original file it came from. Leave out anything that looks private (passwords,
   health, money) unless I say to include it. Show me the list of pages before writing them.
5. Connect yourself: add the SessionStart hook from the README to ~/.claude/settings.json (merge, don't overwrite),
   and add the README's standing instructions to my CLAUDE.md. Then run python3 ~/Notes/.brain/build.py.
6. Start the app with `brain` and check it opens at http://127.0.0.1:4747. On a Mac, ask me whether I want it as
   an app; if yes, run ~/Notes/.brain/mac/build.sh (needs Xcode's command line tools) to make ~/Applications/Brain.app.
7. Phone (ask me first): add ".brain/" to ~/Notes/.gitignore, create a PRIVATE GitHub repo "notes" with gh,
   add docs/notes-workflow.yml as .github/workflows/brain.yml plus phone/queue/.gitkeep, commit and push, and wait
   for the Action's first run to write phone/state.json. Then walk me through the phone key (README → On your
   phone, step 3) and give me my one-tap install link, as in the from-scratch setup. Don't save the key anywhere.
8. Finish with a short list: what's set up, what came from which of my old notes, what I should try first, and
   anything that didn't work.
```

## Try it (30 seconds)

```bash
git clone https://github.com/zacfink/brain.git
cd brain
python3 app/server.py --notes example      # opens http://127.0.0.1:4747  (Windows: py app\server.py --notes example)
```

`example/` is a fictional student's notes. Requires Python 3.9+ and nothing else.

## Use it for real

The brain folder lives *inside* your notes folder as `.brain/`, so the app finds your notes as its parent:

```bash
mkdir -p ~/Notes && git clone https://github.com/zacfink/brain.git ~/Notes/.brain
ln -s ~/Notes/.brain/bin/brain ~/.local/bin/brain    # any folder on your PATH
brain                                                # start + open;  brain stop / restart / log
```

**Windows:** clone into `%USERPROFILE%\Notes\.brain` and run `%USERPROFILE%\Notes\.brain\bin\brain.cmd` (or add
`bin` to your PATH and run `brain`). It opens your browser; close the window to stop it.

Start your notes from the shapes in [`FORMATS.md`](FORMATS.md). You can also copy `example/` and edit it, or just ask
Claude Code to draft them from your projects, calendar and email. `BRAIN_NOTES=/some/folder brain` points the app
somewhere else. A checkout with a `personal-notes/` folder inside it uses that folder instead of its parent.

### Connect Claude Code

1. **Hooks** in `~/.claude/settings.json` (merge with what's there). Use your Brain checkout's real path:
   ```json
   "hooks": {
     "SessionStart": [{ "matcher": "startup|resume", "hooks": [{ "type": "command", "command": "python3 /path/to/newbrain/brain_session_hook.py", "timeout": 30 }] }],
     "Stop": [{ "hooks": [{ "type": "command", "command": "python3 /path/to/newbrain/brain_save_session.py", "timeout": 10 }] }],
     "SessionEnd": [{ "hooks": [{ "type": "command", "command": "python3 /path/to/newbrain/brain_save_session.py", "timeout": 3 }] }]
   },
   "permissions": { "additionalDirectories": ["/path/to/newbrain/personal-notes"] }
   ```
   The start hook refreshes `now.md` from your calendar feeds when configured, rebuilds `INDEX.md`, and gives Claude
   your active habits, the inbox and the morning-update reminder. It makes no model call. The save hooks write or
   update a transcript-based note in `sessions/` after each completed turn and again when the session ends. That note
   records requests and final responses; it can't infer every decision or file change, so authored session notes
   remain useful for significant work. `additionalDirectories` lets sessions started in other project folders file
   captures and update notes. The hooks use `personal-notes/` inside the checkout, or `$BRAIN_NOTES` when set.
2. **Instructions** in your `~/.claude/CLAUDE.md`, for example:
   > My notes folder is my brain. Before project work, read its `INDEX.md` and the project page. File any inbox
   > captures into the right note. Follow `on` habits in `claude/habits.md`, and propose (never enable) new ones.
   > Add nudges to `nudges.md` only when they clearly help me, and never re-add one marked `no`. After real work,
   > update the session note (`session-template.md`), the project page and `now.md`, then run `build.py`.

**Personal Windows daily setup:** keep private notes in `personal-notes/` (ignored by Git) and run
`powershell -ExecutionPolicy Bypass -File bin/install-daily.ps1` from this repo. It adds the hooks and the notes
directory above to `%USERPROFILE%\.claude\settings.json` (using `py`) and a Windows Startup shortcut. At sign-in,
Brain opens in the browser alongside an interactive Claude Code terminal. Run `bin/brain-daily.ps1` to start the
same pair immediately.

For calendar updates, put `{"urls":["<secret iCal address>"]}` in `personal-notes/calendar_sources.json`. Use the
**Secret address in iCal format** from Google Calendar settings. This file stays local and is not tracked by Git.
The importer reads upcoming events only; it never changes your calendar. Add a second secret address to include a
second calendar. Google Calendar remains the source of truth. While the app runs it refreshes `now.md` from these
feeds every hour, so Up next stays current without a Claude Code session; the phone workflow does the same when its
`BRAIN_CALENDAR_SOURCES` secret holds this JSON.

**Background agents:** install Claude Code and log in once (`claude`), since a background agent can't answer a
login prompt. Create `personal-notes/agents/` to opt in. See [Background agents](#background-agents-optional).

**Voice controls (optional):** clone [voice-controls](https://github.com/7shep/voice-controls) into
`voice-controls/` here (ignored by Git, like `personal-notes/`). Say "Hey Claude, …" to run a headless Claude Code
agent, or "Hey Claude, note …" to add an inbox capture. It works without Brain; to connect it, set `"inbox"` to your
notes' `inbox.md` and `"claude_cwd"` to this checkout in its `config.json` (see its README).

## How it fits together

```
~/Notes/                      your notes (keep private)
├── INDEX.md                  generated table of contents — Claude reads this first
├── me.md  now.md  nudges.md  ideas.md  inbox.md
├── claude/habits.md
├── projects/<slug>.md        current truth per project
├── people/<slug>.md
├── sessions/YYYY-MM-DD-*.md  one note per Claude Code session (history)
├── agents/                   optional: turns on background agents; one log file per run
├── phone/                    optional: turns on the phone app (queue/ + state.json)
└── .brain/                   this repo
    ├── app/server.py         stdlib HTTP server: reads/writes the notes, serves the app
    ├── app/index.html        the whole UI (vanilla JS, no build)
    ├── app/theme.css         colours and light/dark themes, shared with the phone app
    ├── app/agents.py         background agent runner (queue, one at a time, status files)
    ├── app/sync.py           git pull/commit/push for the phone app
    ├── app/phone.py          applies phone actions on GitHub, writes phone/state.json
    ├── mobile/               the phone app (served from GitHub Pages)
    ├── build.py              regenerates INDEX.md
    ├── session_start.py      the Brain context every session starts with
    ├── brain_session_hook.py Claude Code SessionStart hook: calendar, INDEX.md, then that context
    ├── brain_save_session.py Claude Code Stop/SessionEnd hook: writes the session note
    ├── bin/brain, brain.cmd  launchers (macOS/Linux, Windows)
    ├── FORMATS.md            file shapes the app parses
    ├── example/              fictional notes to try it with
    └── tests/                unit tests, run on every push by GitHub Actions
```

**Why markdown files instead of a database?** Claude reads and edits them with the tools it already has. Opening
a file costs nothing until it's needed, and you stay in control of your own data.

## Background agents (optional)

Create an `agents/` folder in your notes and anything you capture in the app (a note, idea, todo, person or habit
proposal) also starts a headless Claude Code agent (`claude -p`). It files the thought where it belongs, or does the
task, writes a short report and exits. Runs go one at a time with a 20-minute limit, and a small "agents" chip in the
top bar turns amber while one is working. Click it for the reports.

You can also start an agent on any task yourself, with or without that folder: open **Claude's agents** and type it
into the box, or press ⌘K / Ctrl+K and pick **Agent**. On the phone, pick **Agent task** in Capture; it starts on the
Mac within about a minute while Brain is running (or when Brain next starts). If `agents/` doesn't exist, the first
one creates it with an `agents/.spawn-only` marker, so your captures still don't start agents on their own; delete
the marker to turn that on too.

If your notes have `internships/tracker.md`, the Agents tile also has a **Run internships** button. It runs the
`apply-internships` skill headless on Sonnet 5.5 in your Chrome (`claude -p --chrome`), with up to an hour and a narrower
allowlist: Chrome, reading the notes, and writing only under `internships/`. Like the interactive skill, it fills
applications and leaves each tab ready, and never submits. It only starts from that button on the computer: there's no
schedule, and the phone can't start it, so you're around while it uses your browser.

Once the tracker has applications, a **Check replies** button sits next to it. It runs a headless agent on Sonnet 5.5
that reads the inbox named on the `Email:` line of `internships/profile.md` through the claude.ai Gmail connector (no
browser), and sets each applied row's **Heard back?** cell to `Rejected · <date>`, `Replied w/ <what> · <date>` (an
interview invite, online assessment, recruiter call…) or `Pending`, then logs the check under `## Reply checks`. Its
allowlist is Gmail search and read, reading the notes, and writing only under `internships/`: it can't send, draft,
label or delete mail. The connector must be signed in to that inbox; if it isn't, the agent changes nothing and says so.

**Prep LinkedIn** (always in the Agents tile) keeps a LinkedIn profile active without living on LinkedIn. It runs
headless on Sonnet 5.5 in your Chrome, reads your profile, feed and a search or two, and writes `linkedin/<date>.md`:
one or two post drafts about the week's real work (it gets every active project's commits from the last 7 days as
its facts), five posts worth commenting on with a draft comment each and a link to each post (its permalink when
the page shows one, otherwise an exact-phrase search the agent has checked brings the post up first), and suggested
profile edits. It reads
`linkedin/voice.md` first, so put an approved post and your style rules there. It can't act on LinkedIn: its Chrome
tools open and read pages (`navigate`, `get_page_text`, `read_page`, `find`, tabs) but can't click, type or run
scripts, so it can't like, comment, post or connect. You edit the drafts and post them yourself; a finished run
has an **Open drafts** button. Like Run internships, it only starts from the button on the computer.

**Dev log** turns your GitHub profile README into a little blog. Add `devlog/profile.md` to the notes with a
`Repo: <you>/<you>` line, and put `<!-- devlog-posts:start -->` and `<!-- devlog-posts:end -->` in that repo's
README. Each morning after 7:00, while Brain is running, it reads your own commits in your **public** repos since the
last post, has Claude (Sonnet 5.5, no tools) write two to four sentences about them, saves the post as
`devlog/<date>.md` and puts the three newest posts between the markers through the GitHub API, using `gh auth token`
or `$GITHUB_TOKEN`. A day with no public commits, or only chores, gets no post. The **Write dev log** button in the
Agents tile runs it early. It runs at most once a day, and never from the phone.

The agent's permissions are an allowlist, not a denylist. It runs with `--setting-sources project --permission-mode
dontAsk`, so your own Claude settings can't widen it and anything off the list is refused. It can read, edit notes and
project files, search the web, create Gmail drafts and add calendar events. It can't send email or texts, commit,
push or run arbitrary shell commands. Outward actions come back as drafts for you to send. A Routine capture sets up a
Claude Code routine, created paused, with RemoteTrigger as its only tool.

Each run writes `agents/<time>-<slug>.md` (queued, running, then done or failed), so the state survives a restart. The
runner's tests use a fake `claude`, so they're free: `python3 -m unittest discover -s tests`.

## As a Mac app (optional)

`mac/build.sh` builds `~/Applications/Brain.app`: Brain in its own window, starting the server if it isn't running. With the **Mac glass** theme the window is see-through macOS blur, so your desktop shows behind frosted tiles. Needs Xcode's command line tools.

## On your phone

<img src="docs/phone.png" width="300" align="right" alt="Brain's phone app on the example notes: cover story, Up next and Notes to self">

A home-screen app for the parts you use on the go: the cover story, Up next, Notes to self (Done / Tomorrow / Next
week / Drop), projects (tap to read), ideas, Claude's habits and **Capture**. It works with your laptop closed.

**How:** your notes live in a private GitHub repo, and that repo is the backend. The phone never edits a note
itself. Each tap drops a tiny file into `phone/queue/`, and a GitHub Action applies it with the same Python code the
desktop app uses (so the two can't disagree), then rebuilds `phone/state.json`, the summary the phone reads. That
takes about 30 seconds, and the phone shows your change straight away in the meantime. A capture from your phone
gets its background agent the next time your laptop pulls.

On your laptop, Brain pulls from GitHub when it starts, every minute while it's running (even with no Brain tab open),
when you reload the page and when a Claude session starts.
It commits and pushes only the notes it changed itself, and what each background agent changed: when a run finishes, the notes files it created or edited and its report in `agents/` are committed as `agent: <task>`. Edits you hadn't saved to git before the run stay yours to commit. If the phone and laptop ever change the same note in a way
git can't combine, it stops and says "Sync paused" instead of guessing. A note both sides created with the same
contents (like today's daily tasks) isn't a conflict: the laptop's uncommitted copy gives way to GitHub's. Commits
a failed push left behind go out with the next clean pull.

**Set it up (about 10 minutes):**

1. **Put your notes in a private GitHub repo** (`~/Notes` with `.brain/` in its `.gitignore`) and push it.
2. **Add the Action:** copy [`docs/notes-workflow.yml`](docs/notes-workflow.yml) to `.github/workflows/brain.yml`
   in the notes repo, create `phone/queue/.gitkeep`, then commit and push. Its first run creates `phone/state.json`.
3. **Make a key for your phone:** github.com → your avatar → **Settings → Developer settings → Personal access
   tokens → Fine-grained tokens → Generate new token**.
   - **Repository access:** *Only select repositories* → your notes repo.
   - **Permissions:** the page lists every permission a key could have, which is normal. Under **Repository
     permissions**, set **Contents** to **Read and write**. Leave everything else at *No access*. GitHub sets
     *Metadata* to read-only on its own. (Newer GitHub shows an **Add permissions** button instead: add *Contents*,
     then choose *Read and write*.)
   - The summary should read "Read access to metadata" and "Read and Write access to code". Generate it and copy
     the `github_pat_…` key.
4. **Install the app:** on your phone, open the `mobile/` URL from your fork's GitHub Pages deployment in Safari (or Chrome on
   Android) → Share → **Add to Home Screen**. Open it, tap **Connect**, enter `your-name/notes` and paste the key.

The key stays on your phone only. The app's code is public and holds no notes. You can revoke the key on GitHub
anytime.
<br clear="right">

### Phone voice questions

Hold the mic, speak, and release to ask your notes a question; supported browsers read the answer aloud.
The queue still goes through the private notes repo. `INDEX.md`, `now.md`, the nudges, ideas, internship tracker and
project pages are supplied as question context; the model can look up any other note with read-only Read, Grep and
Glob, confined to the notes folder (no edits, commands or network; `.env*`, `calendar_sources.json`, `.git`, `.brain`
and the raw history exports are hidden).

Each question goes to the lightest model that can handle it. A quick Haiku call sorts the queued questions first:

| Tier | Model | For |
|---|---|---|
| everyday | Claude Haiku 5.5 | looking things up in your notes, reminders, "remember…", schedules, quick advice |
| coding | Claude Sonnet 5.5 | straightforward programming questions |
| intense | Claude Opus 5.5 | multi-step planning, hard reasoning, difficult code |

Questions in the same tier share one call, and a question the sorter misses goes to Sonnet. The tiers and their
models live in `TIERS` at the top of `app/phone.py`.

Answers run on your Claude plan, not an API key: each call is a headless `claude -p` with read-only note tools, so it counts
toward your plan's usage like any Claude Code session. To enable them while your laptop is off, run
`claude setup-token` once, then add the token it prints as a `CLAUDE_CODE_OAUTH_TOKEN` repository secret in the
private notes repo and copy the updated [workflow template](docs/notes-workflow.yml) there. The workflow checks out
`7shep/newbrain`, prepares the questions, installs Claude Code and answers them in a step that is the only one to see
the secret, then applies answers and ordinary phone actions through Python. With no secret or an invalid answer, the
question fails visibly while other queued actions continue. Normal captures and reminders need no secret. A local
queue run (`python3 app/phone.py personal-notes`) uses your existing Claude Code login.

When an answer is a list, schedule or comparison, it also comes back as a tile on the board (see below).

### Today and Ask your notes (generative views)

The desktop opens on **Today**, a split focus stage. The left side has a four-day timeline of events and nudges (assessments
get an EXAM / DUE badge, and the largest free gap of the day shows as a dashed row; **Lock focus block** on today's gap adds
a daily task for it), and a focus button that shows the active study session. The right side has progress
rings for Daily tasks, Study focus and Routines, plus a fourth "Test / Assign" ring only when an exam, quiz, assignment or
lab is due today, and **Actions / Agents / Projects** tabs (each lists the first few, with **View all** when there are more). The grid button in the top bar shows **all panels** (and
becomes a home button back to Today). The ask bar stays hidden until you press `/` or click the search button; Esc closes
it, and Esc again returns to Today. The left side is generative and the right side is constant: an answer takes over the left side of the stage with its own widgets (a progress ring when the notes give real numbers, a timed plan, and a checklist you can tick in that view), and **← Today** goes back. Ask views also show 2-4 stat widgets (a label, a short value such as 5d or Tue, and a detail) above the panels. They can also show progress rings and per-item bars, countdowns to deadlines (the remaining time ticks down while the view is open), related notes you can open, reminders you can add to today with one click, and a background tint that matches the question. Settings → Ask view switches the layout between Bento (default: a header strip with the answer, countdowns and ring over a bento grid of widgets and panels), Spread (widgets in a left column, panels across the width, the Today side folded to icons) and Hub (panels around the answer). `.claude/skills/generative-ui/SKILL.md` is loaded into every ask, from the search bar or voice, so edit it to change how views are composed. Clicking a panel Claude generated opens it as a clean page like the built-in ones (a hand-written
tile still opens its note). New
browsers default to the **Stained glass** theme family; an existing theme pick is kept.

With [voice-controls](https://github.com/7shep/voice-controls) running, the open page also takes spoken commands:
"Hey Claude, show me …" (or "pull up …") asks, "pin that" pins the saved panels to the board, and "go back" / "all panels" switch
views. voice-controls drops each request in `~/.config/brain/voice.json` (override with `BRAIN_VOICE_QUEUE`); the page
polls `GET /api/voice`, which returns the last minute of requests to every open tab (each acts on a request once). Keep the Brain tab visible
(another monitor is fine): background tabs are throttled and may miss a request. With `"default_route": "brain"` in
voice-controls' config, every request goes to the page ("agent …" still starts an agent, whose result pops up as a notice), and `"speak": false` keeps it silent.

When voice-controls is set up in `voice-controls/` next to `app/` (or at `BRAIN_VOICE_CONTROLS`), a **mic button** in
the top bar starts and stops its listener. The listener stays off until you click it; opening the page never starts it.

**Ask your notes** rebuilds the page around your question: Claude (Haiku, a few seconds, longer when it looks things up) writes a short answer and
picks up to eight panels, reusing existing ones or composing new ones. Each composed panel is saved as `tiles/view-*.md`
and reused by later questions; when a question reuses a saved panel, it is refreshed from today's notes. Saved panels
show only in Ask views (never Today, All panels or the phone), and the newest 40 are kept. **Pin to board** moves a saved
panel to `tiles/pin-*.md`, which shows on Today under the timeline (and in All panels) and is never pruned; its **Unpin** button turns it back into a saved panel. Settings → Saved panels lists the saved panels,
with Pin to board and Delete. Ask and voice questions can read any note in the notes folder (read-only: Read, Grep and Glob,
confined to that folder, with no edits, commands or network). All of these count toward your Claude plan.

Generated tiles are ordinary `tiles/*.md` files, so they show on the phone too (in tiles layout), along with today's
scores from `claude/board.json` when one exists. The newest three phone ask
tiles are kept; delete a tile's `generated:` line to keep it. Your saved tile order and hidden tiles always win over
Claude's scores. Model output is written only as plain-text tile fields: never as HTML, never a `refresh:` command,
and never outside `tiles/`. See [FORMATS.md](FORMATS.md) for the tile format.

### Internships and morning context

Rows in `internships/tracker.md` appear in the desktop Internships tile, grouped by status, each applied one with
its reply from the **Heard back?** column: Rejected, Replied w/ …, or Pending (the phone shows the same). The three
themes work on desktop and phone. Up next reads only the `## Upcoming` section of `now.md`, sorted by
date and time. Session context reminds Claude when today's `## Today · YYYY-MM-DD` section is missing,
using the configured notes folder and available calendar data without delaying your current request.

### clubkit

If a project note's `paths:` points at a clubkit checkout (a folder whose
`package.json` is named `clubkit`), the desktop board gets a **clubkit** tile. Open it for the repo's branch and last
commit, every eval run in `evals/results/` (clubkit vs baseline pass counts, the gap in points, and cost), the latest
noop/reference sanity checks, the modules from `catalog.json`, and the open items in `TODOS.md`. Brain only reads the
repo. The eval results are gitignored in clubkit, so the tile is desktop-only.

Task and capture agents also get clubkit's own MCP server (`list_modules`, `get_module`, `verify_module`,
`list_skills`, `read_skill`), started with `--mcp-config` so it works from the notes folder. The tile has an **Ask**
box for questions about clubkit; the agent answers through those tools and can't edit the repo. This needs the repo's
`node_modules` installed (`pnpm install`); without them the tile still shows, without the Ask box. The internship
presets and routine agents never get these tools. See `docs/specs/2026-10-25-clubkit.md`.

## Security

The server binds to `127.0.0.1` only. Every API call needs a random per-run token embedded in the page, and requests
whose `Host` isn't local are rejected, which blocks DNS rebinding. Reads and writes are limited to `.md` files inside
the notes folder, never dot-folders. Saves detect edits made on disk since you opened a file, so you won't
overwrite Claude's changes.

Your notes folder will likely hold contacts and personal details. Keep it out of public repos, and keep the notes
repo private if you use the phone app. The phone's key can reach only that one repo.

A custom tile's `refresh:` command runs only if that exact command is a line in `~/.config/brain/refresh-allow` on
your Mac. That file is never synced: tiles arrive by git pull, so anyone who could push to your notes repo (the
phone's key can) could otherwise run commands on your computer. Any other tile shows "Not refreshing".

## Notes

The tests run on macOS, Windows and Linux on every push. The app is used daily on macOS with Chrome and Safari. Fonts load from Google Fonts, with system fallbacks when offline. Resume
buttons read session ids from `~/.claude/projects` and copy a `claude --resume` command.

## License

[MIT](LICENSE)

### Math in notes

Notes and editor previews typeset LaTeX using bundled KaTeX 0.16.22, including local fonts. Use `$x^2$` or `\(x^2\)` for inline math, and `$$...$$` or `\[...\]` for display equations. Display expressions can span multiple lines and include environments such as `aligned`, `pmatrix`, and `cases`. Code spans and fenced code blocks show their source literally. Unsupported TeX appears in red without interrupting the note.

Run the math regression checks with `node tests/test_math.cjs`; run the Python suite with `py -m unittest discover -s tests`.

### Routines

Brain can't call the routines API itself: it needs the login only Claude Code holds. So it runs headless `claude`
with nothing allowed but the RemoteTrigger tool, asks for compact JSON, and caches the answer in
`claude/routines.json` (when the app opens and the copy is over 10 minutes old). The desktop tile can run, pause and
resume a routine; the phone reads the same snapshot. Suggestions for new routines come from a once-a-day pass over
your notes. See `app/routines.py`.

### Automatic daily checklists

Add `claude/day-planner.md` to your private notes to enable the planner described in
[FORMATS.md](FORMATS.md). A fresh daily list contains schoolwork based on upcoming
tests and deadlines, weekly gym visits, and laundry, without assigning time slots.
Change the note's course overrides when a class needs more or less preparation.
Existing daily lists stay intact; new rules apply to the next fresh list.

The private notes workflow already runs daily at 09:00 UTC (4am Toronto in winter,
5am in summer), even with the laptop off. It generates the daily checklist and phone
state. Desktop also generates a missing list when opened. GitHub may delay scheduled
runs. No AI subscription or background-agent permission change is needed.

For unattended deadline refresh, add a **private notes repository Actions secret**
called `BRAIN_CALENDAR_SOURCES`, containing `{"urls":["<Google secret iCal URL>"]}`.
Include every calendar whose deadlines should inform the plan. The updated workflow
refreshes `now.md` before generating the list; no calendar events are changed.
Local refresh still supports the ignored `calendar_sources.json` file. With neither
source configured, the planner uses saved upcoming dates and visibly flags a calendar
that has not refreshed today. Never commit the source URLs. A same-day checklist is
not rebuilt automatically after calendar or preference changes, preserving your edits.
