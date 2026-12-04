/* Split Focus Stage: pure data & geometry engine shared by desktop (app/index.html) and tests.
   Zero DOM dependencies: exports via window.BrainStage in browsers and module.exports in Node. */
(function () {
  const ISO = /^\d{4}-\d{2}-\d{2}/;
  const ASSESSMENT_RE = /\b(exam|quiz|midterm|final|test|assignment|homework|hw|lab|deliverable)\b/i;

  /** Escape HTML special characters for safe innerHTML interpolation. */
  function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, c => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
    ));
  }

  /** Return true if text mentions an exam, quiz, assignment, lab, or deliverable. */
  function isAssessmentText(s) {
    return ASSESSMENT_RE.test(String(s ?? ""));
  }

  function localYYYYMMDD(nowMs) {
    const d = new Date(nowMs ?? Date.now());
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  function resolveToday(S, opts) {
    return (opts && opts.today) || (S && S.today) || localYYYYMMDD(opts && opts.nowMs);
  }

  function noonMs(ymd) {
    return Date.parse(String(ymd).slice(0, 10) + "T12:00:00Z");
  }

  function addDays(ymd, offset) {
    return new Date(noonMs(ymd) + offset * 86400000).toISOString().slice(0, 10);
  }

  function dayDiff(aYmd, bYmd) {
    return Math.round((noonMs(aYmd) - noonMs(bYmd)) / 86400000);
  }

  function weekdayShort(ymd) {
    return new Date(noonMs(ymd)).toLocaleDateString("en-US", { weekday: "short", timeZone: "UTC" });
  }

  function dayNum(ymd) {
    return String(new Date(noonMs(ymd)).getUTCDate());
  }

  function matchesDay(ts, today) {
    if (ts == null) return false;
    if (typeof ts === "number" || ts instanceof Date) {
      const ms = ts instanceof Date ? ts.getTime() : ts;
      return Number.isFinite(ms) && localYYYYMMDD(ms) === today;
    }
    return String(ts).slice(0, 10) === today;
  }

  function padTime(h, m) {
    return `${String(Number(h)).padStart(2, "0")}:${m}`;
  }

  function parseEventTimes(item) {
    const rawTitle = String(item && (item.title ?? item.text) || "");
    const rawTime = String(item && item.time || "").trim();
    const rawStart = String(item && item.start || "").trim();
    const rawEnd = String(item && item.end || "").trim();

    let start = null;
    let end = null;
    let title = rawTitle;

    if (/^\d{1,2}:\d{2}$/.test(rawStart)) {
      const [, h, m] = rawStart.match(/^(\d{1,2}):(\d{2})$/);
      start = padTime(h, m);
    }
    if (/^\d{1,2}:\d{2}$/.test(rawEnd)) {
      const [, h, m] = rawEnd.match(/^(\d{1,2}):(\d{2})$/);
      end = padTime(h, m);
    }

    if (!start && rawTime) {
      const range = rawTime.match(/^(\d{1,2}):(\d{2})\s*[-–]\s*(\d{1,2}):(\d{2})/);
      if (range) {
        start = padTime(range[1], range[2]);
        end = end || padTime(range[3], range[4]);
      } else {
        const single = rawTime.match(/^(\d{1,2}):(\d{2})/);
        if (single) start = padTime(single[1], single[2]);
      }
    }

    if (!start) {
      const lead = rawTitle.match(/^(\d{1,2}):(\d{2})(?:\s*[-–]\s*(\d{1,2}):(\d{2}))?\b\s*/);
      if (lead) {
        start = padTime(lead[1], lead[2]);
        if (lead[3]) end = end || padTime(lead[3], lead[4]);
        const stripped = rawTitle.slice(lead[0].length).trim();
        if (stripped) title = stripped;
      }
    }

    return { start, end, title };
  }

  function toMinutes(hhmm) {
    const m = String(hhmm || "").match(/^(\d{1,2}):(\d{2})$/);
    return m ? Number(m[1]) * 60 + Number(m[2]) : null;
  }

  function fmtHHMM(mins) {
    const h = Math.floor(mins / 60);
    const m = mins % 60;
    return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
  }

  /** Compute 3 status rings (or 4 when an assessment/assignment is due today). */
  function orbitRings(S, opts) {
    S = S || {};
    opts = opts || {};
    const today = resolveToday(S, opts);
    const nowMs = opts.nowMs ?? Date.now();

    // 1. Daily Tasks
    const dailyTasks = S.daily && S.daily.date === today && Array.isArray(S.daily.tasks)
      ? S.daily.tasks.filter(Boolean)
      : [];
    const doneTasks = dailyTasks.filter(t => t.done).length;
    const remainingTasks = dailyTasks.length - doneTasks;
    const dailyRing = {
      id: "daily",
      label: "Daily Tasks",
      colorVar: "--accent",
      pct: dailyTasks.length ? Math.round((doneTasks / dailyTasks.length) * 100) : 0,
      sub: dailyTasks.length ? `${doneTasks}/${dailyTasks.length} done` : "0 tasks",
      detail: dailyTasks.length
        ? (remainingTasks ? `${remainingTasks} left today` : "All tasks done")
        : "Add a task for today",
      section: "daily",
    };

    // 2. Study Focus
    const study = S.study || {};
    const active = study.active || null;
    const sessions = Array.isArray(study.sessions) ? study.sessions : [];
    const todaySessions = sessions.filter(s => {
      if (!s) return false;
      if (active && ((active.id != null && s.id === active.id) || s === active)) return false;
      return matchesDay(s.started_at, today) || matchesDay(s.ended_at, today);
    });

    let totalSeconds = todaySessions.reduce((acc, s) => acc + Math.max(0, Number(s.duration_seconds) || 0), 0);
    const activeToday = Boolean(active && matchesDay(active.started_at, today));
    if (activeToday) {
      const startedMs = Date.parse(active.started_at);
      const elapsed = Number.isFinite(startedMs)
        ? Math.max(0, Math.floor((nowMs - startedMs) / 1000))
        : Math.max(0, Number(active.duration_seconds) || 0);
      totalSeconds += elapsed;
    }

    const goalMins = Number(opts.studyGoalMins) > 0 ? Number(opts.studyGoalMins) : 240;
    const mins = totalSeconds / 60;
    const sessionsTodayCount = todaySessions.length + (activeToday ? 1 : 0);
    const studyRing = {
      id: "study",
      label: "Study Focus",
      colorVar: "--good",
      pct: Math.min(100, Math.round((mins / goalMins) * 100)),
      sub: `${(mins / 60).toFixed(1)}h / ${(goalMins / 60).toFixed(0)}h`,
      detail: activeToday
        ? `Active: ${active.course || "Study"}`
        : `${sessionsTodayCount} session(s) today`,
      section: "study",
    };

    // 3. Routines
    const enabled = (S.routines && Array.isArray(S.routines.routines) ? S.routines.routines : [])
      .filter(r => r && r.enabled !== false);
    const okCount = enabled.filter(r => r.ok !== false).length;
    const failed = enabled.filter(r => r.ok === false);
    const streak = S.streak || 0;
    const routinesRing = {
      id: "routines",
      label: "Routines",
      colorVar: "--info",
      pct: enabled.length ? Math.round((okCount / enabled.length) * 100) : 100,
      sub: enabled.length ? `${okCount}/${enabled.length} · ${streak}d` : `${streak}d streak`,
      detail: failed.length ? `${failed[0].name} failed` : "All routines OK",
      section: "routines",
    };

    const rings = [dailyRing, studyRing, routinesRing];

    // 4. Conditional Test / Assignment Ring (only when matched for today)
    const matchedUpcoming = (S.now && Array.isArray(S.now.upcoming) ? S.now.upcoming : [])
      .filter(u => u && String(u.date || "").slice(0, 10) === today && (isAssessmentText(u.title) || isAssessmentText(u.detail)));
    const matchedNudges = (Array.isArray(S.nudges) ? S.nudges : [])
      .filter(n => n && n.status === "open" && String(n.due || "").slice(0, 10) === today && isAssessmentText(n.title));
    const matchedDaily = dailyTasks.filter(t => isAssessmentText(t.text));

    if (matchedUpcoming.length || matchedNudges.length || matchedDaily.length) {
      const doneMatched = matchedDaily.filter(t => t.done).length;
      const times = [
        ...matchedUpcoming.map(u => parseEventTimes(u).start),
        ...matchedNudges.map(n => parseEventTimes({ title: n.title }).start),
      ].filter(Boolean).sort((a, b) => toMinutes(a) - toMinutes(b));

      const firstDetail = (matchedUpcoming[0] && matchedUpcoming[0].title)
        || (matchedDaily[0] && matchedDaily[0].text)
        || (matchedNudges[0] && matchedNudges[0].title)
        || "";

      rings.push({
        id: "assessment",
        label: "Test / Assign",
        colorVar: "--extra",
        badge: "DUE TODAY",
        pct: matchedDaily.length ? Math.round((doneMatched / matchedDaily.length) * 100) : 0,
        sub: times[0] || "Due today",
        detail: String(firstDetail),
        section: matchedUpcoming.length ? "next" : matchedDaily.length ? "daily" : "nudges",
      });
    }

    return rings;
  }

  /** Compute largest daytime gap (>= 30m) between 09:00 and 21:00 for a day's events. */
  function computeDayGap(events) {
    const WIN_START = 9 * 60;
    const WIN_END = 21 * 60;
    const busy = [];

    for (const ev of events) {
      if (!ev.start) continue;
      const s = toMinutes(ev.start);
      if (s === null) continue;
      const rawEnd = ev.end ? toMinutes(ev.end) : null;
      const e = rawEnd !== null && rawEnd > s ? rawEnd : s + 60;
      const cs = Math.max(WIN_START, s);
      const ce = Math.min(WIN_END, e);
      if (ce > cs) busy.push([cs, ce]);
    }

    busy.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const merged = [];
    for (const iv of busy) {
      if (!merged.length || iv[0] > merged[merged.length - 1][1]) {
        merged.push([iv[0], iv[1]]);
      } else {
        merged[merged.length - 1][1] = Math.max(merged[merged.length - 1][1], iv[1]);
      }
    }

    let cursor = WIN_START;
    let best = null;
    for (const [bs, be] of merged) {
      if (bs > cursor) {
        const len = bs - cursor;
        if (!best || len > best.len) best = { start: cursor, end: bs, len };
      }
      cursor = Math.max(cursor, be);
    }
    if (WIN_END > cursor) {
      const len = WIN_END - cursor;
      if (!best || len > best.len) best = { start: cursor, end: WIN_END, len };
    }

    if (!best || best.len < 30) return null;
    const dur = best.len >= 60
      ? (Number.isInteger(best.len / 60) ? `${best.len / 60}h` : `${(best.len / 60).toFixed(1)}h`)
      : `${best.len}m`;

    return {
      start: fmtHHMM(best.start),
      end: fmtHHMM(best.end),
      label: `${dur} free`,
    };
  }

  /** Build 4 consecutive timeline days starting at today with sorted events and free gap. */
  function timelineDays(S, opts) {
    S = S || {};
    opts = opts || {};
    const today = resolveToday(S, opts);
    const upcoming = S.now && Array.isArray(S.now.upcoming) ? S.now.upcoming : [];
    const nudges = Array.isArray(S.nudges) ? S.nudges : [];

    const days = [];
    for (let offset = 0; offset < 4; offset++) {
      const date = addDays(today, offset);
      const label = weekdayShort(date);
      const events = [];

      upcoming.forEach((u, idx) => {
        if (!u || String(u.date || "").slice(0, 10) !== date) return;
        const parsed = parseEventTimes(u);
        const detail = String(u.detail || "");
        const isAssessment = isAssessmentText(parsed.title) || isAssessmentText(detail);
        events.push({
          id: u.id || `next-${date}-${idx}`,
          start: parsed.start,
          end: parsed.end,
          title: parsed.title,
          detail,
          kind: isAssessment ? "assessment" : "upcoming",
          isAssessment,
          openKey: "next",
        });
      });

      nudges.forEach((n, idx) => {
        if (!n || n.status !== "open" || String(n.due || "").slice(0, 10) !== date) return;
        const parsed = parseEventTimes({ title: n.title });
        const detail = String(n.detail || "");
        const isAssessment = isAssessmentText(parsed.title) || isAssessmentText(detail);
        events.push({
          id: n.id || `nudge-${date}-${idx}`,
          start: parsed.start,
          end: parsed.end,
          title: parsed.title,
          detail,
          kind: isAssessment ? "assessment" : "nudge",
          isAssessment,
          openKey: "nudges",
        });
      });

      events.sort((a, b) => {
        const am = a.start ? toMinutes(a.start) : null;
        const bm = b.start ? toMinutes(b.start) : null;
        if (am !== null && bm !== null) return am - bm || a.title.localeCompare(b.title);
        if (am !== null) return -1;
        if (bm !== null) return 1;
        return 0;
      });

      days.push({
        label,
        num: dayNum(date),
        date,
        tag: offset === 0 ? "Today" : offset === 1 ? "Tomorrow" : label,
        events,
        gap: computeDayGap(events),
      });
    }

    return days;
  }

  /** Build sorted priority list of actionable items across daily, nudges, people, internships, and agents. */
  function actionItems(S, opts) {
    S = S || {};
    opts = opts || {};
    const today = resolveToday(S, opts);
    const items = [];

    // 1. Daily tasks for today
    const dailyTasks = S.daily && S.daily.date === today && Array.isArray(S.daily.tasks)
      ? S.daily.tasks
      : [];
    dailyTasks.forEach((t, idx) => {
      if (!t) return;
      const text = String(t.text || "");
      const done = Boolean(t.done);
      const isAssessment = isAssessmentText(text);
      const rank = done ? 10 : isAssessment ? 2 : 4;
      items.push({
        _rank: rank,
        _sub: idx,
        item: {
          kind: "due",
          id: t.id ?? `daily-${idx}`,
          text,
          done,
          dailyId: t.id ?? null,
          meta: done ? "Done" : "Today",
          isAssessment,
          openKey: "daily",
        },
      });
    });

    // 2. Open nudges
    (Array.isArray(S.nudges) ? S.nudges : []).forEach((n, idx) => {
      if (!n || n.status !== "open") return;
      const title = String(n.title || "");
      const isAssessment = isAssessmentText(title);
      const dueStr = n.due && ISO.test(String(n.due)) ? String(n.due).slice(0, 10) : null;
      const diff = dueStr ? dayDiff(dueStr, today) : null;
      let meta = "Open";
      let rank = 6;
      let sub = diff === null ? 9999 : diff;

      if (diff !== null) {
        if (diff < 0) {
          meta = `${-diff}d overdue`;
          rank = isAssessment ? 0 : 1;
        } else if (diff === 0) {
          meta = "Today";
          rank = isAssessment ? 0 : 3;
        } else {
          meta = `Due ${dueStr}`;
          rank = 6;
        }
      }

      items.push({
        _rank: rank,
        _sub: sub,
        _idx: idx,
        item: {
          kind: "due",
          id: n.id ?? `nudge-${idx}`,
          text: title,
          done: false,
          meta,
          isAssessment,
          openKey: "nudges",
        },
      });
    });

    // 3. People with follow_up
    (Array.isArray(S.people) ? S.people : []).forEach((p, idx) => {
      if (!p || !p.meta || !p.meta.follow_up) return;
      items.push({
        _rank: 8,
        _sub: idx,
        item: {
          kind: "people",
          id: p.path || p.title || `person-${idx}`,
          text: String(p.title || ""),
          done: false,
          meta: String(p.meta.follow_up),
          isAssessment: false,
          openKey: "people",
          openPath: p.path || "",
        },
      });
    });

    // 4. Internships in apply or check
    (Array.isArray(S.internships) ? S.internships : []).forEach((r, idx) => {
      if (!r || (r.group !== "apply" && r.group !== "check")) return;
      const dl = r.deadline ? String(r.deadline) : "";
      const dlKey = ISO.test(dl) ? dl.slice(0, 10) : "9999-99-99";
      items.push({
        _rank: 7,
        _sub: r.group === "apply" ? 0 : 1,
        _dl: dlKey,
        _idx: idx,
        item: {
          kind: "due",
          id: r.id || `intern-${idx}-${r.company || ""}`,
          text: `${r.company || ""}${r.role ? " · " + r.role : ""}`,
          done: false,
          meta: `${r.group}${dl ? " · " + dl : ""}`,
          isAssessment: false,
          openKey: "intern",
        },
      });
    });

    // 5. Agents: queued/running, or latest done
    const agents = (Array.isArray(S.agents) ? S.agents : []).filter(Boolean);
    const activeAgents = agents.filter(a => a.status === "queued" || a.status === "running");
    if (activeAgents.length) {
      activeAgents.forEach((a, idx) => {
        items.push({
          _rank: 5,
          _sub: idx,
          item: {
            kind: "agent",
            id: a.id ?? `agent-${idx}`,
            text: String(a.text || a.file || ""),
            done: false,
            meta: String(a.status || ""),
            isAssessment: false,
            openKey: "agents",
          },
        });
      });
    } else {
      const doneAgents = agents
        .map((a, idx) => ({ a, idx, ts: String(a.finished || a.queued || "") }))
        .filter(x => x.a.status === "done");
      if (doneAgents.length) {
        doneAgents.sort((x, y) => y.ts.localeCompare(x.ts) || y.idx - x.idx);
        const latest = doneAgents[0].a;
        items.push({
          _rank: 9,
          _sub: 0,
          item: {
            kind: "agent",
            id: latest.id ?? "agent-latest",
            text: String(latest.text || latest.file || ""),
            done: true,
            meta: String(latest.status || "done"),
            isAssessment: false,
            openKey: "agents",
          },
        });
      }
    }

    items.sort((a, b) => {
      if (a._rank !== b._rank) return a._rank - b._rank;
      if (a._sub !== b._sub) return a._sub - b._sub;
      if (a._dl && b._dl && a._dl !== b._dl) return a._dl.localeCompare(b._dl);
      return (a._idx ?? 0) - (b._idx ?? 0);
    });

    return items.map(x => x.item);
  }

  const API = { esc, orbitRings, timelineDays, actionItems, isAssessmentText };
  if (typeof window !== "undefined") window.BrainStage = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})();
