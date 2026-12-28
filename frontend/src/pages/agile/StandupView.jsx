import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Avatar, Empty, Field, longDate } from "./shared";

function StandupForm({ ws, sprint, memberId, run }) {
  const existing = ws.standups.find(
    (s) => s.sprint_id === sprint.id && s.member_id === memberId && s.day === ws.today
  );
  const [form, setForm] = useState({
    yesterday: existing?.yesterday || "",
    today: existing?.today || "",
    blockers: existing?.blockers || "",
  });
  const set = (field) => (event) => setForm({ ...form, [field]: event.target.value });
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        run("PUT", "/standups", {
          member_id: memberId,
          today: form.today,
          yesterday: form.yesterday.trim() || null,
          blockers: form.blockers.trim() || null,
        });
      }}
    >
      <Field label="What did you finish yesterday?">
        <textarea className="textarea" value={form.yesterday} onChange={set("yesterday")} />
      </Field>
      <Field label="What will you do today?">
        <textarea className="textarea" required value={form.today} onChange={set("today")} />
      </Field>
      <Field label="Is anything blocking you?">
        <input className="input" value={form.blockers} onChange={set("blockers")} placeholder="Leave empty if not" />
      </Field>
      <button className="btn btn-primary">{existing ? "Update standup" : "Post standup"}</button>
    </form>
  );
}

export default function StandupView({ ws, run, open }) {
  const sprint = ws.sprints.find((s) => s.status === "active");
  const [memberId, setMemberId] = useState(ws.members[0]?.id);
  if (!sprint) {
    return (
      <Empty title="Standups run during a sprint" text="Start a sprint, then each member posts once a day here.">
        <Link to="/agile/backlog" className="btn btn-primary">Go to backlog</Link>
      </Empty>
    );
  }
  if (!ws.members.length) {
    return (
      <Empty title="Add your team first" text="Standup notes are posted by team member.">
        <button type="button" className="btn btn-primary" onClick={() => open("team")}>Add team members</button>
      </Empty>
    );
  }
  const current = ws.members.some((m) => m.id === memberId) ? memberId : ws.members[0].id;
  const notes = ws.standups.filter((s) => s.sprint_id === sprint.id);
  const days = [...new Set([ws.today, ...notes.map((n) => n.day)])].sort().reverse();
  const missing = ws.members.filter((m) => !notes.some((n) => n.day === ws.today && n.member_id === m.id));

  return (
    <div className="split">
      <section className="card">
        <Field label="Posting as">
          <select className="select" value={current} onChange={(event) => setMemberId(Number(event.target.value))}>
            {ws.members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
          </select>
        </Field>
        <StandupForm key={`${current}-${ws.today}`} ws={ws} sprint={sprint} memberId={current} run={run} />
      </section>
      <section className="card">
        {days.map((day) => (
          <div key={day} className="day-group">
            <h3>{day === ws.today ? "Today" : longDate(day)}</h3>
            {day === ws.today && missing.length > 0 && (
              <p style={{ color: "var(--text-muted)", marginTop: 0 }}>
                Still to post: {missing.map((m) => m.name).join(", ")}
              </p>
            )}
            {notes.filter((n) => n.day === day).map((note) => {
              const member = ws.members.find((m) => m.id === note.member_id);
              return (
                <article key={note.id} className="standup-note">
                  <Avatar member={member} />
                  <strong>{member?.name}</strong>
                  <dl>
                    {note.yesterday && <><dt>Yesterday</dt><dd>{note.yesterday}</dd></>}
                    <dt>Today</dt><dd>{note.today}</dd>
                    {note.blockers && <><dt>Blocked by</dt><dd className="is-blocked">{note.blockers}</dd></>}
                  </dl>
                </article>
              );
            })}
          </div>
        ))}
      </section>
    </div>
  );
}
