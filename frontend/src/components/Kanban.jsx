import React, { useState } from "react";
import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  MouseSensor,
  TouchSensor,
  pointerWithin,
  rectIntersection,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
} from "@dnd-kit/core";

const collide = (args) => {
  const hits = pointerWithin(args);
  return hits.length ? hits : rectIntersection(args);
};

// Arrow keys jump a whole column, so keyboard users don't nudge a card pixel by pixel.
const jumpColumn = (event, { currentCoordinates, context }) => {
  const step = { ArrowRight: 1, ArrowLeft: -1 }[event.code];
  if (!step) return undefined;
  event.preventDefault();
  const lefts = [...context.droppableRects.values()].map((rect) => rect.left).sort((a, b) => a - b);
  const width = lefts.length > 1 ? lefts[1] - lefts[0] : 280;
  return { ...currentCoordinates, x: currentCoordinates.x + step * width };
};

function Card({ card, disabled, onOpen, children }) {
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({ id: card.id, disabled });
  return (
    <div
      ref={setNodeRef}
      {...attributes}
      {...listeners}
      aria-disabled={undefined}
      className={`kanban-card${isDragging ? " is-dragging" : ""}`}
      onClick={() => onOpen(card.id)}
      onKeyDown={(event) => {
        if (event.key === "Enter") onOpen(card.id);
        else listeners?.onKeyDown?.(event);
      }}
    >
      {children}
    </div>
  );
}

function Column({ column, cards, summary, children }) {
  const { setNodeRef, isOver } = useDroppable({ id: column.id });
  return (
    <section ref={setNodeRef} className={`kanban-column${isOver ? " is-over" : ""}`} aria-label={column.label}>
      <header>
        <h3>{column.label}</h3>
        <span>{summary ?? cards.length}</span>
      </header>
      <div className="kanban-stack">{children}</div>
    </section>
  );
}

export default function Kanban({ columns, cards, onMove, onOpen, renderCard, labelFor, summarize, disabled = false }) {
  const [activeId, setActiveId] = useState(null);
  const sensors = useSensors(
    useSensor(MouseSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 180, tolerance: 8 } }),
    useSensor(KeyboardSensor, {
      coordinateGetter: jumpColumn,
      keyboardCodes: { start: ["Space"], cancel: ["Escape"], end: ["Space"] },
    })
  );
  const active = cards.find((card) => card.id === activeId);
  const name = (id) => {
    const card = cards.find((entry) => entry.id === id);
    return card ? labelFor(card) : "Card";
  };
  const columnName = (id) => columns.find((column) => column.id === id)?.label;

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={collide}
      accessibility={{
        screenReaderInstructions: {
          draggable: "Press Enter to open. Press Space to pick up, arrow keys to change column, Space to drop.",
        },
        announcements: {
          onDragStart: ({ active: a }) => `Picked up ${name(a.id)}.`,
          onDragOver: ({ active: a, over }) => (over ? `${name(a.id)} is over ${columnName(over.id)}.` : undefined),
          onDragEnd: ({ active: a, over }) =>
            over ? `${name(a.id)} dropped in ${columnName(over.id)}.` : `${name(a.id)} returned.`,
          onDragCancel: ({ active: a }) => `${name(a.id)} returned.`,
        },
      }}
      onDragStart={({ active: a }) => setActiveId(a.id)}
      onDragCancel={() => setActiveId(null)}
      onDragEnd={({ active: a, over }) => {
        setActiveId(null);
        const card = cards.find((entry) => entry.id === a.id);
        if (over && card && over.id !== card.column) onMove(card.id, over.id);
      }}
    >
      <div className="kanban" style={{ "--columns": columns.length }}>
        {columns.map((column) => {
          const own = cards.filter((card) => card.column === column.id);
          return (
            <Column key={column.id} column={column} cards={own} summary={summarize?.(own)}>
              {own.map((card) => (
                <Card key={card.id} card={card} disabled={disabled} onOpen={onOpen}>
                  {renderCard(card)}
                </Card>
              ))}
            </Column>
          );
        })}
      </div>
      <DragOverlay dropAnimation={{ duration: 260, easing: "cubic-bezier(.32,.72,0,1)" }}>
        {active ? <div className="kanban-card is-lifted">{renderCard(active)}</div> : null}
      </DragOverlay>
    </DndContext>
  );
}
