import React from "react";

export const POINTS = [1, 2, 3, 5, 8, 13, 21];
export const TYPES = { story: "Story", task: "Task", bug: "Bug", spike: "Spike" };
export const ROLES = { product_owner: "Product owner", scrum_master: "Scrum master", developer: "Developer" };
export const PRIORITIES = {
  must: { label: "Must have", badge: "badge-red" },
  should: { label: "Should have", badge: "badge-amber" },
  could: { label: "Could have", badge: "badge-blue" },
  wont: { label: "Won't have now", badge: "badge-gray" },
};
export const STAGES = [
  { id: "todo", label: "To do" },
  { id: "in_progress", label: "In progress" },
  { id: "review", label: "In review" },
  { id: "done", label: "Done" },
];

export const sumPoints = (items) => items.reduce((total, item) => total + (item.points || 0), 0);
export const plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;

// Dates arrive as YYYY-MM-DD. Parsing them bare would mean UTC and could show the day before.
const asLocal = (iso) => new Date(`${iso}T00:00:00`);
export const shortDate = (iso) => asLocal(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" });
export const longDate = (iso) =>
  asLocal(iso).toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
export const daysBetween = (from, to) => Math.round((asLocal(to) - asLocal(from)) / 86400000);
export const addDays = (iso, days) => {
  const date = asLocal(iso);
  date.setDate(date.getDate() + days);
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
};

export function Avatar({ member }) {
  if (!member) return <span />;
  const parts = member.name.split(/\s+/);
  const initials = (parts[0][0] + (parts.length > 1 ? parts.at(-1)[0] : "")).toUpperCase();
  return (
    <span className="avatar" title={member.name} role="img" aria-label={member.name}>
      {initials}
    </span>
  );
}

export function Field({ label, children }) {
  return (
    <label className="form-group">
      <span className="form-label">{label}</span>
      {children}
    </label>
  );
}

export function Empty({ title, text, children }) {
  return (
    <div className="empty">
      <h2>{title}</h2>
      <p>{text}</p>
      <div className="agile-actions">{children}</div>
    </div>
  );
}
