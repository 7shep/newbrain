import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import vm from "node:vm";

const Stage = createRequire(import.meta.url)("../app/stage.js");
const { esc, orbitRings, timelineDays, actionItems, isAssessmentText } = Stage;

const today = "2026-10-22"; // Thursday

test("loads cleanly in browser IIFE without DOM globals", () => {
  const ctx = { window: {} };
  vm.runInNewContext(readFileSync(new URL("../app/stage.js", import.meta.url), "utf8"), ctx);
  assert.equal(typeof ctx.window.BrainStage.orbitRings, "function");
  assert.equal(typeof ctx.window.BrainStage.timelineDays, "function");
  assert.equal(typeof ctx.window.BrainStage.actionItems, "function");
  assert.equal(typeof ctx.window.BrainStage.esc, "function");
  assert.equal(typeof ctx.window.BrainStage.isAssessmentText, "function");
});

test("esc escapes HTML special characters and handles nullish inputs", () => {
  assert.equal(esc(`<script>alert("x" & 'y')</script>`), "&lt;script&gt;alert(&quot;x&quot; &amp; &#39;y&#39;)&lt;/script&gt;");
  assert.equal(esc(null), "");
  assert.equal(esc(undefined), "");
  assert.equal(esc(42), "42");
});

test("isAssessmentText matches assessment keywords case-insensitively on word boundaries", () => {
  for (const text of ["Midterm Review", "CS Quiz 2", "Final Exam", "Lab 3", "HW 4", "Submit homework", "Assignment 1", "Project deliverable", "Unit test"]) {
    assert.equal(isAssessmentText(text), true, `expected match for "${text}"`);
  }
  for (const text of ["Club meeting", "Coffee chat", "Latest news", "Contest prep", ""]) {
    assert.equal(isAssessmentText(text), false, `expected no match for "${text}"`);
  }
});

test("orbitRings returns 3 rings when no assessment is today (even if exam is tomorrow)", () => {
  const S = {
    today,
    streak: 5,
    daily: {
      date: today,
      tasks: [
        { id: "d1", text: "Reply to email", done: true },
        { id: "d2", text: "Clean desk", done: false },
      ],
    },
    study: {
      sessions: [
        { id: "s1", course: "CS", topic: "Graphs", started_at: `${today}T10:00:00Z`, ended_at: `${today}T11:30:00Z`, duration_seconds: 5400 },
        { id: "s0", course: "CS", topic: "Old", started_at: "2026-10-21T10:00:00Z", ended_at: "2026-10-21T11:00:00Z", duration_seconds: 3600 },
      ],
      active: { id: "s2", course: "Math", topic: "Linear", started_at: `${today}T13:00:00Z`, duration_seconds: 0 },
    },
    routines: {
      routines: [
        { name: "Brief", enabled: true, ok: true },
        { name: "Sync", enabled: true, ok: false },
        { name: "Old", enabled: false, ok: false },
      ],
    },
    now: {
      upcoming: [
        { date: "2026-10-23", time: "09:00", title: "Biology Exam", detail: "Hall A" },
        { date: today, time: "12:00", title: "Lunch with Sam", detail: "Cafe" },
      ],
    },
    nudges: [
      { id: "n1", title: "Quiz prep", status: "open", due: "2026-10-23" },
      { id: "n2", title: "Midterm done", status: "done", due: today },
    ],
  };

  const nowMs = Date.parse(`${today}T13:30:00Z`); // +1800s active -> total 7200s = 120m = 2.0h / 4h = 50%
  const rings = orbitRings(S, { today, nowMs });

  assert.equal(rings.length, 3);
  assert.deepEqual(rings.map(r => r.id), ["daily", "study", "routines"]);

  assert.deepEqual(rings[0], {
    id: "daily",
    label: "Daily Tasks",
    colorVar: "--accent",
    pct: 50,
    sub: "1/2 done",
    detail: "1 left today",
    section: "daily",
  });

  assert.deepEqual(rings[1], {
    id: "study",
    label: "Study Focus",
    colorVar: "--good",
    pct: 50,
    sub: "2.0h / 4h",
    detail: "Active: Math",
    section: "study",
  });

  assert.deepEqual(rings[2], {
    id: "routines",
    label: "Routines",
    colorVar: "--info",
    pct: 50,
    sub: "1/2 · 5d",
    detail: "Sync failed",
    section: "routines",
  });
});

test("orbitRings does not double-count active session if also listed in sessions and clamps negative elapsed", () => {
  const active = { id: "a1", course: "Physics", topic: "Waves", started_at: `${today}T15:00:00Z`, duration_seconds: 999 };
  const S = {
    study: {
      sessions: [active],
      active,
    },
  };
  const rings = orbitRings(S, { today, nowMs: Date.parse(`${today}T14:50:00Z`), studyGoalMins: 120 });
  assert.equal(rings[1].pct, 0);
  assert.equal(rings[1].sub, "0.0h / 2h");
  assert.equal(rings[1].detail, "Active: Physics");
});

test("orbitRings includes 4th assessment ring when matched in upcoming, nudges, or daily for today", () => {
  // 1. Matched in upcoming
  const r1 = orbitRings({
    now: { upcoming: [{ date: today, time: "14:30", title: "Algorithms Midterm", detail: "Room 204" }] },
  }, { today });
  assert.equal(r1.length, 4);
  assert.deepEqual(r1[3], {
    id: "assessment",
    label: "Test / Assign",
    colorVar: "--extra",
    badge: "DUE TODAY",
    pct: 0,
    sub: "14:30",
    detail: "Algorithms Midterm",
    section: "next",
  });

  // 2. Matched in daily tasks (with pct)
  const r2 = orbitRings({
    daily: {
      date: today,
      tasks: [
        { id: "1", text: "Finish Lab 4", done: true },
        { id: "2", text: "Submit Homework 5", done: false },
        { id: "3", text: "Buy groceries", done: false },
      ],
    },
  }, { today });
  assert.equal(r2.length, 4);
  assert.equal(r2[3].id, "assessment");
  assert.equal(r2[3].badge, "DUE TODAY");
  assert.equal(r2[3].pct, 50);
  assert.equal(r2[3].sub, "Due today");
  assert.equal(r2[3].detail, "Finish Lab 4");
  assert.equal(r2[3].section, "daily");

  // 3. Matched in open nudges
  const r3 = orbitRings({
    nudges: [{ id: "n1", title: "Turn in deliverable", status: "open", due: today }],
  }, { today });
  assert.equal(r3.length, 4);
  assert.equal(r3[3].id, "assessment");
  assert.equal(r3[3].badge, "DUE TODAY");
  assert.equal(r3[3].pct, 0);
  assert.equal(r3[3].detail, "Turn in deliverable");
  assert.equal(r3[3].section, "nudges");
});

test("orbitRings tolerates empty/missing S fields", () => {
  const rings = orbitRings(undefined, { today });
  assert.equal(rings.length, 3);
  assert.equal(rings[0].pct, 0);
  assert.equal(rings[0].sub, "0 tasks");
  assert.equal(rings[0].detail, "Add a task for today");
  assert.equal(rings[1].pct, 0);
  assert.equal(rings[1].detail, "0 session(s) today");
  assert.equal(rings[2].pct, 100);
  assert.equal(rings[2].detail, "All routines OK");
});

test("timelineDays returns 4 consecutive days, sorts timed before untimed, flags assessments, and finds largest gap", () => {
  const S = {
    now: {
      upcoming: [
        { date: today, title: "Untimed reading" },
        { date: today, time: "14:00-15:30", title: "Quiz 3", detail: "Online" },
        { date: today, title: "09:30 Coffee sync" },
        { date: "2026-10-23", time: "10:00", title: "Design review" },
        { date: "2026-10-25", time: "09:00-21:00", title: "All-day Hackathon" },
      ],
    },
    nudges: [
      { id: "n1", title: "Submit assignment", status: "open", due: today },
      { id: "n2", title: "Closed nudge", status: "done", due: today },
    ],
  };

  const days = timelineDays(S, { today });
  assert.equal(days.length, 4);
  assert.deepEqual(days.map(d => [d.label, d.num, d.date, d.tag]), [
    ["Thu", "22", "2026-10-22", "Today"],
    ["Fri", "23", "2026-10-23", "Tomorrow"],
    ["Sat", "24", "2026-10-24", "Sat"],
    ["Sun", "25", "2026-10-25", "Sun"],
  ]);

  // Day 0 events: 09:30 Coffee sync, 14:00-15:30 Quiz 3, then untimed events
  const ev0 = days[0].events;
  assert.equal(ev0.length, 4);
  assert.equal(ev0[0].start, "09:30");
  assert.equal(ev0[0].title, "Coffee sync");
  assert.equal(ev0[0].isAssessment, false);
  assert.equal(ev0[1].start, "14:00");
  assert.equal(ev0[1].end, "15:30");
  assert.equal(ev0[1].isAssessment, true);
  assert.equal(ev0[1].openKey, "next");
  assert.equal(ev0[2].start, null);
  assert.equal(ev0[3].start, null);
  assert.equal(ev0[3].isAssessment, true);
  assert.equal(ev0[3].openKey, "nudges");

  // Day 0 busy: 09:30-10:30 (default 1h) and 14:00-15:30 -> largest gap is 15:30-21:00 (5.5h)
  assert.deepEqual(days[0].gap, { start: "15:30", end: "21:00", label: "5.5h free" });
  // Day 2 empty -> full 09:00-21:00 (12h)
  assert.deepEqual(days[2].gap, { start: "09:00", end: "21:00", label: "12h free" });
  // Day 3 completely full 09:00-21:00 -> null
  assert.equal(days[3].gap, null);
});

test("timelineDays handles month/year rollover cleanly with UTC noon math", () => {
  const days = timelineDays({}, { today: "2026-12-30" });
  assert.deepEqual(days.map(d => d.date), ["2026-12-30", "2026-12-31", "2027-01-01", "2027-01-02"]);
  assert.deepEqual(days.map(d => d.num), ["30", "31", "1", "2"]);
});

test("actionItems merges daily, nudges, people, internships, and agents and tolerates empty S", () => {
  assert.deepEqual(actionItems({}, { today }), []);

  const S = {
    daily: {
      date: today,
      tasks: [
        { id: "d1", text: "Already finished", done: true },
        { id: "d2", text: "Study for exam", done: false },
      ],
    },
    nudges: [
      { id: "n1", title: "Pay rent", status: "open", due: "2026-10-20" },
      { id: "n2", title: "Done nudge", status: "done", due: today },
      { id: "n3", title: "Send quiz slides", status: "open", due: today },
    ],
    people: [
      { title: "Alex", path: "people/alex.md", meta: { follow_up: "Call Friday", last_contact: "2026-10-15" } },
      { title: "No Followup", path: "people/other.md", meta: {} },
    ],
    internships: [
      { company: "Acme", role: "SWE", deadline: "2026-10-30", group: "apply" },
      { company: "Beta", role: "", deadline: "", group: "check" },
      { company: "Gamma", role: "ML", deadline: "2026-09-01", group: "applied" },
    ],
    agents: [
      { id: "a1", text: "Old job", status: "done", queued: "2026-10-20T10:00:00Z", finished: "2026-10-20T10:05:00Z" },
      { id: "a2", text: "Summarize notes", status: "running", queued: "2026-10-22T09:00:00Z" },
    ],
  };

  const items = actionItems(S, { today });
  assert.equal(items.length, 7);

  const byText = Object.fromEntries(items.map(x => [x.text, x]));
  assert.equal(byText["Send quiz slides"].isAssessment, true);
  assert.equal(byText["Send quiz slides"].meta, "Today");
  assert.equal(byText["Send quiz slides"].openKey, "nudges");

  assert.equal(byText["Pay rent"].meta, "2d overdue");
  assert.equal(byText["Study for exam"].dailyId, "d2");
  assert.equal(byText["Study for exam"].isAssessment, true);
  assert.equal(byText["Already finished"].done, true);
  assert.equal(byText["Already finished"].meta, "Done");

  assert.deepEqual(byText["Alex"], {
    kind: "people",
    id: "people/alex.md",
    text: "Alex",
    done: false,
    meta: "Call Friday",
    isAssessment: false,
    openKey: "people",
    openPath: "people/alex.md",
  });

  assert.equal(byText["Acme · SWE"].meta, "apply · 2026-10-30");
  assert.equal(byText["Acme · SWE"].openKey, "intern");
  assert.equal(byText["Beta"], undefined); // "check" internships stay out of Actions
  assert.equal(byText["Gamma · ML"], undefined);

  assert.equal(byText["Summarize notes"].kind, "agent");
  assert.equal(byText["Summarize notes"].meta, "running");
  assert.equal(byText["Old job"], undefined); // active running agent takes precedence over done

  // Priority ordering: overdue/assessment nudges and unfinished daily tasks precede people and done tasks
  const idxQuiz = items.findIndex(x => x.text === "Send quiz slides");
  const idxRent = items.findIndex(x => x.text === "Pay rent");
  const idxAlex = items.findIndex(x => x.text === "Alex");
  const idxDone = items.findIndex(x => x.text === "Already finished");
  assert.ok(idxQuiz < idxAlex && idxRent < idxAlex);
  assert.ok(idxAlex < idxDone);

  // When no agents are queued/running, latest done agent is included
  const doneOnly = actionItems({
    agents: [
      { id: "a1", text: "Earlier done", status: "done", finished: "2026-10-20T10:00:00Z" },
      { id: "a2", text: "Latest done", status: "done", finished: "2026-10-21T12:00:00Z" },
    ],
  }, { today });
  assert.equal(doneOnly.length, 1);
  assert.equal(doneOnly[0].text, "Latest done");
  assert.equal(doneOnly[0].kind, "agent");
  assert.equal(doneOnly[0].meta, "done");
});
