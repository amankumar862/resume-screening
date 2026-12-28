import React, { useCallback, useEffect, useState } from "react";
import { Navigate, NavLink, useParams } from "react-router-dom";
import { Plus, Users } from "lucide-react";
import { api } from "../../api/client";
import BacklogView from "./BacklogView";
import BoardView from "./BoardView";
import { CompleteDialog, ItemDialog, SprintDialog, TeamDialog } from "./dialogs";
import ReportsView from "./ReportsView";
import RetroView from "./RetroView";
import StandupView from "./StandupView";

const VIEWS = {
  board: ["Sprint board", BoardView],
  backlog: ["Backlog", BacklogView],
  reports: ["Reports", ReportsView],
  standup: ["Standup", StandupView],
  retro: ["Retrospective", RetroView],
};

export default function AgilePage() {
  const { view } = useParams();
  const [ws, setWs] = useState(null);
  const [error, setError] = useState("");
  const [dialog, setDialog] = useState(null);

  const load = useCallback(
    () => api.agile("GET", "/workspace").then(setWs).catch((err) => setError(err.message)),
    []
  );
  useEffect(() => {
    load();
    // Pick up teammates' changes when returning to this tab.
    window.addEventListener("focus", load);
    return () => window.removeEventListener("focus", load);
  }, [load]);

  const run = async (method, path, body, { optimistic, rethrow } = {}) => {
    setError("");
    if (optimistic) setWs(optimistic);
    try {
      setWs(await api.agile(method, path, body));
      return true;
    } catch (err) {
      if (optimistic) await load();
      if (rethrow) throw err;
      setError(err.message);
      return false;
    }
  };
  const open = (kind, entity = null) => setDialog({ kind, entity });
  const close = () => setDialog(null);

  if (!VIEWS[view]) return <Navigate to="/agile/board" replace />;
  const View = VIEWS[view][1];

  return (
    <div className="container">
      <div className="page-header">
        <h1 className="page-title">Agile workspace</h1>
        {ws && (
          <div className="agile-actions">
            <button type="button" className="btn btn-secondary" onClick={() => open("team")}>
              <Users size={16} /> Team ({ws.members.length})
            </button>
            <button type="button" className="btn btn-primary" onClick={() => open("item")}>
              <Plus size={16} /> New item
            </button>
          </div>
        )}
      </div>
      <div className="agile-bar">
        <nav className="segmented" aria-label="Agile views">
          {Object.entries(VIEWS).map(([id, [label]]) => (
            <NavLink key={id} to={`/agile/${id}`}>{label}</NavLink>
          ))}
        </nav>
      </div>

      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {ws ? <View ws={ws} run={run} open={open} /> : !error && <p>Loading workspace</p>}

      {dialog?.kind === "item" && <ItemDialog ws={ws} item={dialog.entity} run={run} onClose={close} />}
      {dialog?.kind === "sprint" && <SprintDialog ws={ws} sprint={dialog.entity} run={run} onClose={close} />}
      {dialog?.kind === "complete" && <CompleteDialog ws={ws} sprint={dialog.entity} run={run} onClose={close} />}
      {dialog?.kind === "team" && <TeamDialog ws={ws} run={run} onClose={close} />}
    </div>
  );
}
