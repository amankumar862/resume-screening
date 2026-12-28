import React, { useState } from "react";
import { closestCenter, DndContext, KeyboardSensor, PointerSensor, useSensor, useSensors } from "@dnd-kit/core";
import {
  arrayMove,
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { GripVertical, Play, Plus, Trash2 } from "lucide-react";
import { Avatar, Empty, plural, PRIORITIES, shortDate, sumPoints, TYPES } from "./shared";

function Row({ item, ws, run, open }) {
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, transform, transition, isDragging } = useSortable({
    id: item.id,
  });
  const targets = ws.sprints.filter((s) => s.status !== "completed");
  return (
    <li
      ref={setNodeRef}
      className={`backlog-row${isDragging ? " is-dragging" : ""}`}
      style={{ transform: CSS.Translate.toString(transform), transition }}
    >
      <button
        type="button"
        ref={setActivatorNodeRef}
        className="drag-handle"
        {...attributes}
        {...listeners}
        aria-label={`Reorder ${item.key}`}
      >
        <GripVertical size={16} />
      </button>
      <span className="backlog-key">{item.key}</span>
      <button type="button" className="backlog-title" onClick={() => open("item", item)}>
        {item.title}
        <small>{[TYPES[item.type], item.epic].filter(Boolean).join(", ")}</small>
      </button>
      <span className={`badge ${PRIORITIES[item.priority].badge}`}>{PRIORITIES[item.priority].label}</span>
      <span className="points">{item.points ? plural(item.points, "pt") : "No est."}</span>
      <Avatar member={ws.members.find((m) => m.id === item.assignee_id)} />
      <select
        className="select backlog-move"
        value={item.sprint_id ?? ""}
        aria-label={`Move ${item.key}`}
        onChange={(event) =>
          run("PATCH", `/items/${item.id}`, { sprint_id: event.target.value ? Number(event.target.value) : null })
        }
      >
        <option value="">Backlog</option>
        {targets.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
      </select>
    </li>
  );
}

function SortableList({ items, ws, run, open }) {
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 4 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates })
  );
  const ids = items.map((i) => i.id);
  const onDragEnd = ({ active, over }) => {
    if (!over || active.id === over.id) return;
    const ordered = arrayMove(ids, ids.indexOf(active.id), ids.indexOf(over.id));
    run("PUT", "/items/order", { ordered_ids: ordered }, {
      optimistic: (prev) => {
        const queue = ordered.map((id) => prev.items.find((i) => i.id === id));
        return { ...prev, items: prev.items.map((i) => (ordered.includes(i.id) ? queue.shift() : i)) };
      },
    });
  };
  return (
    <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}>
      <SortableContext items={ids} strategy={verticalListSortingStrategy}>
        <ul className="backlog-list">
          {items.map((item) => <Row key={item.id} item={item} ws={ws} run={run} open={open} />)}
        </ul>
      </SortableContext>
    </DndContext>
  );
}

export default function BacklogView({ ws, run, open }) {
  const [title, setTitle] = useState("");
  const backlog = ws.items.filter((i) => !i.sprint_id);
  const sprints = ws.sprints.filter((s) => s.status !== "completed");
  const active = sprints.find((s) => s.status === "active");
  const finished = ws.sprints.filter((s) => s.status === "completed").slice(-3);
  const velocity = finished.length
    ? Math.round(finished.reduce((sum, s) => sum + s.completed_points, 0) / finished.length)
    : null;

  if (!ws.items.length && !ws.sprints.length) {
    return (
      <Empty
        title="Start the product backlog"
        text="Load the open work already written down in this project's plan, or begin with your own first item. Imported items have no estimates, so your team sizes them."
      >
        <button type="button" className="btn btn-primary" onClick={() => run("POST", "/items/import-project-backlog")}>
          Load project plan
        </button>
        <button type="button" className="btn btn-secondary" onClick={() => open("item")}>Add an item</button>
      </Empty>
    );
  }

  return (
    <>
      {sprints.map((sprint) => {
        const items = ws.items.filter((i) => i.sprint_id === sprint.id);
        const unestimated = items.filter((i) => !i.points).length;
        return (
          <section key={sprint.id} className="agile-section">
            <div className="section-head">
              <div>
                <h2>{sprint.name}</h2>
                <p>
                  {shortDate(sprint.start_date)} to {shortDate(sprint.end_date)}. {plural(sumPoints(items), "point")} planned
                  {unestimated > 0 && `, ${unestimated} not estimated`}
                  {velocity !== null && sprint.status === "planned" && `. Recent velocity is ${velocity}`}.
                </p>
              </div>
              <div className="agile-actions">
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => open("sprint", sprint)}>
                  Edit
                </button>
                {sprint.status === "active" ? (
                  <span className="badge badge-green">Running</span>
                ) : (
                  <>
                    <button
                      type="button"
                      className="btn btn-secondary btn-icon"
                      aria-label={`Delete ${sprint.name}`}
                      onClick={() =>
                        window.confirm(`Delete ${sprint.name}? Its items return to the backlog.`) &&
                        run("DELETE", `/sprints/${sprint.id}`)
                      }
                    >
                      <Trash2 size={14} />
                    </button>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      disabled={Boolean(active)}
                      title={active ? `Complete ${active.name} first` : undefined}
                      onClick={() => run("POST", `/sprints/${sprint.id}/start`)}
                    >
                      <Play size={13} /> Start sprint
                    </button>
                  </>
                )}
              </div>
            </div>
            {items.length ? (
              <SortableList items={items} ws={ws} run={run} open={open} />
            ) : (
              <div className="empty">Choose {sprint.name} in the last column of a backlog item to pull it in.</div>
            )}
          </section>
        );
      })}

      <section className="agile-section">
        <div className="section-head">
          <div>
            <h2>Product backlog</h2>
            <p>{plural(backlog.length, "item")}, most important first. Drag to reorder.</p>
          </div>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => open("sprint")}>Plan a sprint</button>
        </div>
        {backlog.length > 0 && <SortableList items={backlog} ws={ws} run={run} open={open} />}
        <form
          className="quick-add"
          onSubmit={async (event) => {
            event.preventDefault();
            if (title.trim() && (await run("POST", "/items", { title }))) setTitle("");
          }}
        >
          <input
            className="input"
            aria-label="New item title"
            maxLength={255}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="Add an item by title"
          />
          <button className="btn btn-secondary"><Plus size={15} /> Add</button>
        </form>
      </section>
    </>
  );
}
