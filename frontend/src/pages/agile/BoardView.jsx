import React from "react";
import { Link } from "react-router-dom";
import Kanban from "../../components/Kanban";
import { Avatar, daysBetween, Empty, plural, shortDate, STAGES, sumPoints, TYPES } from "./shared";

export default function BoardView({ ws, run, open }) {
  const sprint = ws.sprints.find((s) => s.status === "active");
  if (!sprint) {
    return (
      <Empty title="No sprint is running" text="Plan a sprint in the backlog, estimate its items, then start it. The board fills itself.">
        <Link to="/agile/backlog" className="btn btn-primary">Go to backlog</Link>
      </Empty>
    );
  }
  const items = ws.items.filter((i) => i.sprint_id === sprint.id);
  const total = sumPoints(items);
  const done = sumPoints(items.filter((i) => i.status === "done"));
  const left = daysBetween(ws.today, sprint.end_date);
  const time = left > 0 ? `${plural(left, "day")} left` : left === 0 ? "Ends today" : `${plural(-left, "day")} over`;

  return (
    <>
      <div className="card sprint-strip">
        <div>
          <h2>{sprint.name}</h2>
          <p>{sprint.goal || "No sprint goal set. Edit the sprint to add one."}</p>
        </div>
        <div className="agile-actions">
          <span className={`badge ${left < 0 ? "badge-red" : "badge-blue"}`}>{time}, {shortDate(sprint.end_date)}</span>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => open("sprint", sprint)}>Edit sprint</button>
          <button type="button" className="btn btn-primary btn-sm" onClick={() => open("complete", sprint)}>Complete sprint</button>
        </div>
        <div className="sprint-progress">
          <div
            className="meter-track"
            role="progressbar"
            aria-label="Points done"
            aria-valuenow={done}
            aria-valuemin={0}
            aria-valuemax={total}
          >
            <div className="meter-fill" style={{ width: `${total ? (done / total) * 100 : 0}%` }} />
          </div>
          {done} of {total} points done
        </div>
      </div>

      <Kanban
        columns={STAGES}
        cards={items.map((item) => ({ id: item.id, column: item.status, item }))}
        onMove={(id, status) =>
          run("PATCH", `/items/${id}`, { status }, {
            optimistic: (prev) => ({ ...prev, items: prev.items.map((i) => (i.id === id ? { ...i, status } : i)) }),
          })
        }
        onOpen={(id) => open("item", ws.items.find((i) => i.id === id))}
        labelFor={(card) => `${card.item.key} ${card.item.title}`}
        summarize={(cards) => `${plural(cards.length, "item")}, ${sumPoints(cards.map((c) => c.item))} pts`}
        renderCard={({ item }) => (
          <>
            <strong>{item.title}</strong>
            <span className="kanban-meta">
              <span>{item.key} {TYPES[item.type]}, {plural(item.points || 0, "pt")}</span>
              <Avatar member={ws.members.find((m) => m.id === item.assignee_id)} />
            </span>
          </>
        )}
      />
    </>
  );
}
