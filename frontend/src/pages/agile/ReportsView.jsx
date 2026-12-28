import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Empty, plural, shortDate } from "./shared";

const HEIGHT = 250;
const PAD = { top: 18, right: 34, bottom: 28, left: 34 };

function useWidth() {
  const ref = useRef(null);
  const [width, setWidth] = useState(520);
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(240, entry.contentRect.width)));
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return [ref, width];
}

function makeTicks(max) {
  const step = [1, 2, 5, 10, 20, 25, 50, 100, 200, 500].find((s) => max / s <= 5) || Math.ceil(max / 5);
  const top = Math.max(step, Math.ceil(max / step) * step);
  return Array.from({ length: top / step + 1 }, (_, i) => i * step);
}

function Frame({ width, ticks, y, children, label }) {
  return (
    <svg height={HEIGHT} viewBox={`0 0 ${width} ${HEIGHT}`} role="img" aria-label={label}>
      {ticks.map((tick) => (
        <g key={tick}>
          <line className="gridline" x1={PAD.left} x2={width - PAD.right} y1={y(tick)} y2={y(tick)} />
          <text x={PAD.left - 9} y={y(tick) + 4} textAnchor="end">{tick}</text>
        </g>
      ))}
      {children}
    </svg>
  );
}

const tipStyle = (x, width) => (x > width / 2 ? { right: width - x + 12 } : { left: x + 12 });

function Burndown({ sprint }) {
  const [ref, width] = useWidth();
  const [hover, setHover] = useState(null);
  const data = sprint.burndown;
  const ticks = makeTicks(Math.max(...data.map((p) => Math.max(p.remaining || 0, p.ideal))));
  const inner = width - PAD.left - PAD.right;
  const x = (i) => PAD.left + (i / (data.length - 1)) * inner;
  const y = (v) => HEIGHT - PAD.bottom - (v / ticks.at(-1)) * (HEIGHT - PAD.top - PAD.bottom);
  const path = (key) =>
    data.filter((p) => p[key] !== null).map((p, i) => `${i ? "L" : "M"}${x(i)},${y(p[key])}`).join("");
  const last = data.findLastIndex((p) => p.remaining !== null);
  const every = Math.ceil(data.length / Math.max(2, Math.floor(inner / 62)));
  const name = (p) => (p.day ? shortDate(p.day) : "Start");
  const point = hover === null ? null : data[hover];

  const onMove = (event) => {
    const box = event.currentTarget.getBoundingClientRect();
    const i = Math.round(((event.clientX - box.left - PAD.left) / inner) * (data.length - 1));
    setHover(Math.min(data.length - 1, Math.max(0, i)));
  };

  return (
    <>
      <div className="legend">
        <span><i className="line" /> Points left</span>
        <span><i className="dash" /> Even pace</span>
      </div>
      <div ref={ref} className="plot" onPointerMove={onMove} onPointerLeave={() => setHover(null)}>
        <Frame
          width={width}
          ticks={ticks}
          y={y}
          label={`Burndown for ${sprint.name}: ${data[last].remaining} of ${sprint.committed_points} committed points left`}
        >
          {data.map((p, i) =>
            i % every === 0 ? <text key={i} x={x(i)} y={HEIGHT - 6} textAnchor="middle">{name(p)}</text> : null
          )}
          {point && <line x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={HEIGHT - PAD.bottom} stroke="var(--border-strong)" />}
          <path d={path("ideal")} fill="none" stroke="var(--text-muted)" strokeWidth="1.5" strokeDasharray="6 4" />
          <path
            d={path("remaining")}
            fill="none"
            stroke="var(--series-1)"
            strokeWidth="2"
            strokeLinejoin="round"
            strokeLinecap="round"
          />
          <circle cx={x(last)} cy={y(data[last].remaining)} r="5" fill="var(--series-1)" stroke="var(--solid)" strokeWidth="2" />
          <text className="value" x={x(last) + 10} y={y(data[last].remaining) - 8}>{data[last].remaining}</text>
        </Frame>
        {point && (
          <div className="plot-tip" style={tipStyle(x(hover), width)}>
            <strong>{name(point)}</strong>
            {point.remaining !== null && <div>{plural(point.remaining, "point")} left</div>}
            <div>Even pace: {Math.round(point.ideal * 10) / 10}</div>
          </div>
        )}
      </div>
      <details>
        <summary>Show as table</summary>
        <table>
          <thead><tr><th>Day</th><th>Points left</th><th>Even pace</th></tr></thead>
          <tbody>
            {data.map((p, i) => (
              <tr key={i}><td>{name(p)}</td><td>{p.remaining ?? "Not yet"}</td><td>{Math.round(p.ideal * 10) / 10}</td></tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  );
}

function Velocity({ sprints }) {
  const [ref, width] = useWidth();
  const [hover, setHover] = useState(null);
  const ticks = makeTicks(Math.max(...sprints.map((s) => Math.max(s.committed_points, s.completed_points))));
  const band = (width - PAD.left - PAD.right) / sprints.length;
  const bar = Math.min(24, band / 3);
  const y = (v) => HEIGHT - PAD.bottom - (v / ticks.at(-1)) * (HEIGHT - PAD.top - PAD.bottom);
  const column = (left, value, color) => {
    const top = y(value);
    const base = y(0);
    const r = Math.min(4, base - top);
    if (!value) return null;
    return (
      <path
        d={`M${left},${base}V${top + r}q0,${-r} ${r},${-r}h${bar - 2 * r}q${r},0 ${r},${r}V${base}Z`}
        fill={color}
      />
    );
  };
  return (
    <>
      <div className="legend">
        <span><i style={{ background: "var(--series-2)" }} /> Committed</span>
        <span><i style={{ background: "var(--series-1)" }} /> Completed</span>
      </div>
      <div ref={ref} className="plot" onPointerLeave={() => setHover(null)}>
        <Frame width={width} ticks={ticks} y={y} label="Points committed and completed in each finished sprint">
          {sprints.map((s, i) => {
            const mid = PAD.left + band * (i + 0.5);
            return (
              <g key={s.id} onPointerEnter={() => setHover(i)}>
                <rect x={mid - band / 2} y={PAD.top} width={band} height={HEIGHT - PAD.top} fill="transparent" />
                {column(mid - bar - 1, s.committed_points, "var(--series-2)")}
                {column(mid + 1, s.completed_points, "var(--series-1)")}
                <text className="value" x={mid + 1 + bar / 2} y={y(s.completed_points) - 6} textAnchor="middle">
                  {s.completed_points}
                </text>
                <text x={mid} y={HEIGHT - 6} textAnchor="middle">
                  {s.name.length * 7 > band ? `${s.name.slice(0, Math.max(3, Math.floor(band / 7) - 1))}…` : s.name}
                </text>
              </g>
            );
          })}
        </Frame>
        {hover !== null && sprints[hover] && (
          <div className="plot-tip" style={tipStyle(PAD.left + band * (hover + 0.5) + bar, width)}>
            <strong>{sprints[hover].name}</strong>
            <div>Committed {sprints[hover].committed_points}</div>
            <div>Completed {sprints[hover].completed_points}</div>
          </div>
        )}
      </div>
      <details>
        <summary>Show as table</summary>
        <table>
          <thead><tr><th>Sprint</th><th>Committed</th><th>Completed</th></tr></thead>
          <tbody>
            {sprints.map((s) => (
              <tr key={s.id}><td>{s.name}</td><td>{s.committed_points}</td><td>{s.completed_points}</td></tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  );
}

export default function ReportsView({ ws }) {
  const started = ws.sprints.filter((s) => s.burndown?.length);
  const finished = ws.sprints.filter((s) => s.status === "completed");
  const [choice, setChoice] = useState(null);
  const sprint = started.find((s) => s.id === choice) || started.find((s) => s.status === "active") || started.at(-1);

  if (!sprint) {
    return (
      <Empty title="Nothing to report yet" text="The burndown begins the day you start a sprint. Velocity appears when you complete one.">
        <Link to="/agile/backlog" className="btn btn-primary">Go to backlog</Link>
      </Empty>
    );
  }
  const average = finished.length
    ? Math.round(finished.reduce((sum, s) => sum + s.completed_points, 0) / finished.length)
    : 0;

  return (
    <div className="chart-grid">
      <section className="card chart-card">
        <div className="section-head" style={{ marginBottom: 0 }}>
          <h2>Burndown</h2>
          {started.length > 1 && (
            <select
              className="select"
              style={{ width: "auto" }}
              aria-label="Sprint"
              value={sprint.id}
              onChange={(event) => setChoice(Number(event.target.value))}
            >
              {started.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          )}
        </div>
        <p>{sprint.name} committed to {plural(sprint.committed_points, "point")}.</p>
        <Burndown key={sprint.id} sprint={sprint} />
      </section>
      <section className="card chart-card">
        <h2>Velocity</h2>
        {finished.length ? (
          <>
            <p>The team completes {plural(average, "point")} a sprint on average.</p>
            <Velocity sprints={finished.slice(-8)} />
          </>
        ) : (
          <p>Complete your first sprint to see how much the team really finishes.</p>
        )}
      </section>
    </div>
  );
}
