import React, { useState } from "react";
import { Link } from "react-router-dom";
import { ThumbsUp, Trash2 } from "lucide-react";
import { Empty, Field } from "./shared";

const COLUMNS = [
  { id: "well", label: "What went well", prompt: "Something to keep doing" },
  { id: "improve", label: "What to improve", prompt: "Something that slowed us down" },
  { id: "action", label: "Actions", prompt: "Something we will change" },
];

function Column({ column, sprint, ws, run }) {
  const [text, setText] = useState("");
  const notes = ws.retro.filter((n) => n.sprint_id === sprint.id && n.category === column.id);
  return (
    <section className="card retro-column">
      <h2>{column.label}</h2>
      <form
        className="quick-add"
        style={{ margin: "0 0 1rem" }}
        onSubmit={async (event) => {
          event.preventDefault();
          if (text.trim() && (await run("POST", "/retro", { sprint_id: sprint.id, category: column.id, text }))) setText("");
        }}
      >
        <input
          className="input"
          aria-label={`Add to ${column.label}`}
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder={column.prompt}
        />
        <button className="btn btn-secondary btn-sm">Add</button>
      </form>
      {notes.map((note) => {
        const item = ws.items.find((i) => i.id === note.item_id);
        return (
          <article key={note.id} className="retro-note">
            <p>{note.text}</p>
            <div className="agile-actions">
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                aria-label={`Vote for this note, ${note.votes} so far`}
                onClick={() => run("POST", `/retro/${note.id}/vote`)}
              >
                <ThumbsUp size={13} /> {note.votes}
              </button>
              {column.id === "action" &&
                (item ? (
                  <span className="badge badge-green">In backlog as {item.key}</span>
                ) : (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => run("POST", `/retro/${note.id}/to-backlog`)}
                  >
                    Add to backlog
                  </button>
                ))}
              <button
                type="button"
                className="btn btn-secondary btn-icon push"
                aria-label="Delete note"
                onClick={() => window.confirm("Delete this note?") && run("DELETE", `/retro/${note.id}`)}
              >
                <Trash2 size={13} />
              </button>
            </div>
          </article>
        );
      })}
    </section>
  );
}

export default function RetroView({ ws, run }) {
  const sprints = ws.sprints.filter((s) => s.status !== "planned");
  const [choice, setChoice] = useState(null);
  const sprint = sprints.find((s) => s.id === choice) || sprints.at(-1);
  if (!sprint) {
    return (
      <Empty title="No sprint to look back on" text="Once a sprint is running, collect notes here and turn actions into backlog items.">
        <Link to="/agile/backlog" className="btn btn-primary">Go to backlog</Link>
      </Empty>
    );
  }
  return (
    <>
      {sprints.length > 1 && (
        <div style={{ maxWidth: 260 }}>
          <Field label="Sprint">
            <select className="select" value={sprint.id} onChange={(event) => setChoice(Number(event.target.value))}>
              {sprints.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </Field>
        </div>
      )}
      <div className="retro-grid">
        {COLUMNS.map((column) => <Column key={column.id} column={column} sprint={sprint} ws={ws} run={run} />)}
      </div>
    </>
  );
}
