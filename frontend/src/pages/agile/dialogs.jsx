import React, { useState } from "react";
import { Trash2 } from "lucide-react";
import Modal from "../../components/Modal";
import { addDays, Avatar, Field, plural, POINTS, PRIORITIES, ROLES, STAGES, sumPoints, TYPES } from "./shared";

function useSubmit(run, onClose) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (method, path, body, close = true) => {
    setBusy(true);
    setError("");
    try {
      await run(method, path, body, { rethrow: true });
      if (close) onClose();
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    } finally {
      setBusy(false);
    }
  };
  return { error, busy, submit };
}

export function ItemDialog({ ws, item, run, onClose }) {
  const { error, busy, submit } = useSubmit(run, onClose);
  const [form, setForm] = useState({
    title: item?.title || "",
    description: item?.description || "",
    acceptance_criteria: item?.acceptance_criteria || "",
    type: item?.type || "story",
    priority: item?.priority || "should",
    epic: item?.epic || "",
    points: item?.points ?? null,
    status: item?.status || "todo",
    sprint_id: item?.sprint_id ?? null,
    assignee_id: item?.assignee_id ?? null,
  });
  const set = (field) => (event) => setForm({ ...form, [field]: event.target.value });
  const setId = (field) => (event) =>
    setForm({ ...form, [field]: event.target.value ? Number(event.target.value) : null });
  const sprint = ws.sprints.find((s) => s.id === form.sprint_id);
  const locked = ws.sprints.find((s) => s.id === item?.sprint_id)?.status === "completed";
  const running = sprint?.status === "active" && item?.sprint_id === sprint.id;
  const epics = [...new Set(ws.items.map((i) => i.epic).filter(Boolean))];

  const save = (event) => {
    event.preventDefault();
    const text = (value) => value.trim() || null;
    const body = {
      ...form,
      description: text(form.description),
      acceptance_criteria: text(form.acceptance_criteria),
      epic: text(form.epic),
    };
    if (!running) delete body.status;
    if (locked) {
      delete body.points;
      delete body.sprint_id;
    }
    submit(item ? "PATCH" : "POST", item ? `/items/${item.id}` : "/items", body);
  };

  return (
    <Modal title={item ? `Edit ${item.key}` : "New backlog item"} onClose={onClose} wide>
      <form onSubmit={save}>
        {error && <div className="alert alert-error" role="alert">{error}</div>}
        <Field label="Title">
          <input
            className="input"
            required
            maxLength={255}
            value={form.title}
            onChange={set("title")}
            placeholder="As a recruiter, I can compare two candidates"
          />
        </Field>
        <Field label="Description">
          <textarea className="textarea" value={form.description} onChange={set("description")} />
        </Field>
        <Field label="Acceptance criteria, one per line">
          <textarea className="textarea" value={form.acceptance_criteria} onChange={set("acceptance_criteria")} />
        </Field>
        <fieldset className="point-picker" disabled={locked}>
          <legend className="form-label">Story points</legend>
          {[null, ...POINTS].map((value) => (
            <label key={value ?? "none"}>
              <input
                type="radio"
                name="points"
                checked={form.points === value}
                onChange={() => setForm({ ...form, points: value })}
              />
              <span>{value ?? "Not estimated"}</span>
            </label>
          ))}
        </fieldset>
        <div className="form-row">
          <Field label="Type">
            <select className="select" value={form.type} onChange={set("type")}>
              {Object.entries(TYPES).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
            </select>
          </Field>
          <Field label="Priority">
            <select className="select" value={form.priority} onChange={set("priority")}>
              {Object.entries(PRIORITIES).map(([id, p]) => <option key={id} value={id}>{p.label}</option>)}
            </select>
          </Field>
          <Field label="Epic">
            <input className="input" list="epics" maxLength={80} value={form.epic} onChange={set("epic")} />
            <datalist id="epics">{epics.map((epic) => <option key={epic} value={epic} />)}</datalist>
          </Field>
          <Field label="Assignee">
            <select className="select" value={form.assignee_id ?? ""} onChange={setId("assignee_id")}>
              <option value="">Nobody yet</option>
              {ws.members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
            </select>
          </Field>
          <Field label="Sprint">
            <select className="select" disabled={locked} value={form.sprint_id ?? ""} onChange={setId("sprint_id")}>
              <option value="">Product backlog</option>
              {ws.sprints
                .filter((s) => s.status !== "completed" || s.id === form.sprint_id)
                .map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </Field>
          {running && (
            <Field label="Status">
              <select className="select" value={form.status} onChange={set("status")}>
                {STAGES.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
              </select>
            </Field>
          )}
        </div>
        <div className="form-actions">
          <button className="btn btn-primary" disabled={busy}>{item ? "Save changes" : "Add item"}</button>
          <button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button>
          {item && !locked && (
            <button
              type="button"
              className="btn btn-secondary push"
              disabled={busy}
              onClick={() => window.confirm(`Delete ${item.key}? This can't be undone.`) && submit("DELETE", `/items/${item.id}`)}
            >
              <Trash2 size={15} /> Delete
            </button>
          )}
        </div>
      </form>
    </Modal>
  );
}

export function SprintDialog({ ws, sprint, run, onClose }) {
  const { error, busy, submit } = useSubmit(run, onClose);
  const [form, setForm] = useState({
    name: sprint?.name || `Sprint ${ws.sprints.length + 1}`,
    goal: sprint?.goal || "",
    start_date: sprint?.start_date || ws.today,
    end_date: sprint?.end_date || addDays(ws.today, 13),
  });
  const set = (field) => (event) => setForm({ ...form, [field]: event.target.value });
  return (
    <Modal title={sprint ? `Edit ${sprint.name}` : "Plan a sprint"} onClose={onClose}>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          submit(sprint ? "PUT" : "POST", sprint ? `/sprints/${sprint.id}` : "/sprints", form);
        }}
      >
        {error && <div className="alert alert-error" role="alert">{error}</div>}
        <Field label="Name">
          <input className="input" required maxLength={120} value={form.name} onChange={set("name")} />
        </Field>
        <Field label="Sprint goal">
          <textarea
            className="textarea"
            value={form.goal}
            onChange={set("goal")}
            placeholder="What will be true at the review that isn't true today?"
          />
        </Field>
        <div className="form-row">
          <Field label="Starts">
            <input
              type="date"
              className="input"
              required
              disabled={sprint?.status === "active"}
              value={form.start_date}
              onChange={set("start_date")}
            />
          </Field>
          <Field label="Ends">
            <input
              type="date"
              className="input"
              required
              min={form.start_date && addDays(form.start_date, 1)}
              value={form.end_date}
              onChange={set("end_date")}
            />
          </Field>
        </div>
        <div className="form-actions">
          <button className="btn btn-primary" disabled={busy}>{sprint ? "Save changes" : "Plan sprint"}</button>
          <button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button>
        </div>
      </form>
    </Modal>
  );
}

export function CompleteDialog({ ws, sprint, run, onClose }) {
  const { error, busy, submit } = useSubmit(run, onClose);
  const [target, setTarget] = useState("");
  const items = ws.items.filter((i) => i.sprint_id === sprint.id);
  const done = items.filter((i) => i.status === "done");
  const open = items.length - done.length;
  return (
    <Modal title={`Complete ${sprint.name}`} onClose={onClose}>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      <p style={{ marginTop: 0 }}>
        {plural(done.length, "item")} done, worth {plural(sumPoints(done), "point")}. {plural(open, "item")} unfinished.
      </p>
      {open > 0 && (
        <Field label="Move unfinished items to">
          <select className="select" value={target} onChange={(event) => setTarget(event.target.value)}>
            <option value="">Product backlog</option>
            {ws.sprints.filter((s) => s.status === "planned").map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </Field>
      )}
      <div className="form-actions">
        <button
          type="button"
          className="btn btn-primary"
          disabled={busy}
          onClick={() => submit("POST", `/sprints/${sprint.id}/complete`, { move_unfinished_to: target ? Number(target) : null })}
        >
          Complete sprint
        </button>
        <button type="button" className="btn btn-secondary" onClick={onClose}>Keep it running</button>
      </div>
    </Modal>
  );
}

export function TeamDialog({ ws, run, onClose }) {
  const { error, busy, submit } = useSubmit(run, onClose);
  const [name, setName] = useState("");
  const [role, setRole] = useState("developer");
  const remove = (member) => {
    if (window.confirm(`Remove ${member.name}? Their standup notes are deleted and their items become unassigned.`)) {
      submit("DELETE", `/members/${member.id}`, undefined, false);
    }
  };
  return (
    <Modal title="Team" onClose={onClose}>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {ws.members.length > 0 ? (
        <ul className="team-list">
          {ws.members.map((member) => (
            <li key={member.id}>
              <Avatar member={member} />
              <div>
                {member.name}
                <small>{ROLES[member.role]}</small>
              </div>
              <button
                type="button"
                className="btn btn-secondary btn-icon push"
                disabled={busy}
                onClick={() => remove(member)}
                aria-label={`Remove ${member.name}`}
              >
                <Trash2 size={14} />
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p style={{ marginTop: 0 }}>Add everyone who takes work or posts at standup. They don&rsquo;t need a login.</p>
      )}
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          if (await submit("POST", "/members", { name, role }, false)) setName("");
        }}
      >
        <div className="form-row">
          <Field label="Name">
            <input className="input" required maxLength={120} value={name} onChange={(event) => setName(event.target.value)} />
          </Field>
          <Field label="Role">
            <select className="select" value={role} onChange={(event) => setRole(event.target.value)}>
              {Object.entries(ROLES).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
            </select>
          </Field>
        </div>
        <button className="btn btn-primary" disabled={busy}>Add member</button>
      </form>
    </Modal>
  );
}
