import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Edit3, Play, Save } from "lucide-react";
import { api } from "../../api/client";
import ApplicantDetailModal from "../../components/ApplicantDetailModal";
import Kanban from "../../components/Kanban";

const SELECTION_FILTERS = [
  { key: "all", label: "All" },
  { key: "eligible", label: "Eligible" },
  { key: "shortlisted", label: "Shortlisted" },
  { key: "interview", label: "Interview" },
  { key: "hired", label: "Hired" },
  { key: "rejected", label: "Rejected" },
  { key: "ineligible", label: "Ineligible" },
];

const HIRING_STAGES = [
  { id: "applied", label: "Applied" },
  { id: "shortlisted", label: "Shortlisted" },
  { id: "interview", label: "Interview" },
  { id: "hired", label: "Hired" },
  { id: "rejected", label: "Rejected" },
];

function formatScore(app) {
  if (!app.eligible) return { text: "Ineligible", badge: "badge-red" };
  if (app.score?.scored_at) {
    return {
      text: `${Math.round((Number(app.score.hybrid_score) || 0) * 100)}%`,
      badge: "badge-green",
    };
  }
  return { text: "Pending", badge: "badge-amber" };
}

export default function JobDetailPage() {
  const { jobId } = useParams();
  const [job, setJob] = useState(null);
  const [applicants, setApplicants] = useState([]);
  const [editing, setEditing] = useState(false);
  const [search, setSearch] = useState("");
  const [selectionFilter, setSelectionFilter] = useState("all");
  const [selectedApplicantId, setSelectedApplicantId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [layout, setLayout] = useState("list");
  const [scoring, setScoring] = useState(false);
  const [message, setMessage] = useState(null);

  const [editForm, setEditForm] = useState({
    role: "",
    requirement: "",
    target_skills: "",
    min_cgpa: "0",
    allowed_grad_years: "",
    min_exp_years: "0",
    status: "open",
  });

  const loadData = async () => {
    setLoading(true);
    try {
      const [jobRes, appRes] = await Promise.all([
        api.getCompanyJobDetail(jobId),
        api.getCompanyJobApplicants(jobId),
      ]);
      const j = jobRes.job;
      setJob(j);
      setApplicants(appRes.applicants || []);
      setEditForm({
        role: j.role || "",
        requirement: j.requirement || "",
        target_skills: (j.target_skills || []).join(", "),
        min_cgpa: String(j.min_cgpa ?? 0),
        allowed_grad_years: (j.allowed_grad_years || []).join(", "),
        min_exp_years: String(j.min_exp_years ?? 0),
        status: j.status || "open",
      });
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [jobId]);

  const handleSaveJob = async (e) => {
    e.preventDefault();
    setMessage(null);
    try {
      const payload = {
        role: editForm.role,
        requirement: editForm.requirement,
        target_skills: editForm.target_skills
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        min_cgpa: Number(editForm.min_cgpa || 0),
        allowed_grad_years: editForm.allowed_grad_years
          .split(",")
          .map((y) => Number(y.trim()))
          .filter((y) => !Number.isNaN(y) && y > 1990),
        min_exp_years: Number(editForm.min_exp_years || 0),
        status: editForm.status,
      };
      const res = await api.updateCompanyJob(jobId, payload);
      setEditing(false);
      setMessage({
        type: "success",
        text: res.job.reevaluation
          ? `Job updated (${res.job.reevaluation.changed_count} re-evaluated).`
          : "Job updated.",
      });
      await loadData();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    }
  };

  const handleRunScoring = async () => {
    setScoring(true);
    setMessage(null);
    try {
      const res = await api.scoreCompanyJob(jobId);
      setMessage({
        type: "success",
        text: `Evaluation complete: ${res.eligible_count} ranked, ${res.ineligible_count} ineligible. This role is now saved in Hiring History.`,
      });
      await loadData();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    } finally {
      setScoring(false);
    }
  };

  const handleStatusChange = async (appId, newStatus) => {
    const previous = applicants.find((a) => a.id === appId)?.status;
    const setStatus = (status) =>
      setApplicants((prev) => prev.map((a) => (a.id === appId ? { ...a, status } : a)));
    setStatus(newStatus);
    try {
      await api.updateApplicationStatus(appId, newStatus);
    } catch (err) {
      setStatus(previous);
      setMessage({ type: "error", text: err.message });
    }
  };

  if (loading) {
    return (
      <div className="container">
        <div className="card">Loading job details...</div>
      </div>
    );
  }
  if (!job) {
    return (
      <div className="container">
        <div className="card">Job not found.</div>
      </div>
    );
  }

  // Filter applicants by selection + name search
  const filteredApplicants = applicants.filter((app) => {
    if (selectionFilter === "eligible" && !app.eligible) return false;
    if (selectionFilter === "ineligible" && app.eligible) return false;
    if (
      ["shortlisted", "interview", "hired", "rejected"].includes(selectionFilter) &&
      app.status !== selectionFilter
    ) {
      return false;
    }
    if (search.trim()) {
      const name = (app.candidate?.pii?.name || `Candidate #${app.candidate?.id || ""}`).toLowerCase();
      if (!name.includes(search.trim().toLowerCase())) return false;
    }
    return true;
  });

  // Compute ranking dynamically based on current selection
  let rankCounter = 0;
  const rankedRows = filteredApplicants.map((app) => {
    let rankLabel = "—";
    if (app.eligible || ["shortlisted", "interview", "hired"].includes(selectionFilter)) {
      rankCounter += 1;
      rankLabel = `#${rankCounter}`;
    }
    return { app, rankLabel };
  });

  const selectedEntry = rankedRows.find((r) => r.app.id === selectedApplicantId) || null;
  const backPath = job.status === "open" ? "/company/jobs" : "/company/history";
  const backLabel = job.status === "open" ? "Active Hiring" : "Hiring History";

  return (
    <div className="container">
      <div style={{ marginBottom: "1rem" }}>
        <Link to={backPath} className="btn btn-secondary btn-sm">
          <ArrowLeft size={14} /> {backLabel}
        </Link>
      </div>

      <div className="page-header">
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: "0.65rem", flexWrap: "wrap" }}>
            <h1 className="page-title">{job.role}</h1>
            <span
              className={`badge ${
                job.status === "scored"
                  ? "badge-green"
                  : job.status === "open"
                  ? "badge-blue"
                  : "badge-gray"
              }`}
              style={{ textTransform: "capitalize" }}
            >
              {job.status === "scored" ? "Evaluated" : job.status}
            </span>
          </div>
          <p className="page-subtitle">
            {job.total_applicants} Applicants &bull; {job.eligible_applicants} Eligible &bull; Min CGPA {job.min_cgpa}
          </p>
        </div>

        <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
          <button type="button" className="btn btn-secondary" onClick={() => setEditing(!editing)}>
            <Edit3 size={15} /> {editing ? "Cancel" : "Edit Job"}
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={scoring}
            onClick={handleRunScoring}
          >
            <Play size={15} /> {scoring ? "Evaluating..." : "Evaluate Scores"}
          </button>
        </div>
      </div>

      {message && (
        <div className={`alert ${message.type === "error" ? "alert-error" : "alert-success"}`}>
          {message.text}
        </div>
      )}

      {editing ? (
        <form onSubmit={handleSaveJob} className="card" style={{ marginBottom: "1.5rem" }}>
          <h3 style={{ marginTop: 0 }}>Edit Job Posting</h3>
          <div className="form-group">
            <label className="form-label">Role</label>
            <input
              className="input"
              value={editForm.role}
              onChange={(e) => setEditForm({ ...editForm, role: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Requirement</label>
            <textarea
              className="textarea"
              value={editForm.requirement}
              onChange={(e) => setEditForm({ ...editForm, requirement: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Target Skills (comma-separated)</label>
            <input
              className="input"
              value={editForm.target_skills}
              onChange={(e) => setEditForm({ ...editForm, target_skills: e.target.value })}
            />
          </div>
          <div className="grid grid-4">
            <div className="form-group">
              <label className="form-label">Min CGPA</label>
              <input
                type="number"
                step="0.01"
                className="input"
                value={editForm.min_cgpa}
                onChange={(e) => setEditForm({ ...editForm, min_cgpa: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Allowed Grad Years</label>
              <input
                className="input"
                value={editForm.allowed_grad_years}
                onChange={(e) => setEditForm({ ...editForm, allowed_grad_years: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Min Experience</label>
              <input
                type="number"
                step="0.1"
                className="input"
                value={editForm.min_exp_years}
                onChange={(e) => setEditForm({ ...editForm, min_exp_years: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Status</label>
              <select
                className="select"
                value={editForm.status}
                onChange={(e) => setEditForm({ ...editForm, status: e.target.value })}
              >
                <option value="open">open</option>
                <option value="closed">closed</option>
                <option value="scored">scored</option>
              </select>
            </div>
          </div>
          <button type="submit" className="btn btn-primary">
            <Save size={15} /> Save Changes
          </button>
        </form>
      ) : (
        <div className="card" style={{ marginBottom: "1.5rem" }}>
          <p style={{ marginTop: 0, marginBottom: "0.75rem", color: "var(--text)", whiteSpace: "pre-line" }}>
            {job.requirement}
          </p>
          <div className="chips">
            {(job.target_skills || []).map((s) => (
              <span key={s} className="chip">
                {s}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Minimal Student Ranking Section */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: "1rem",
          flexWrap: "wrap",
          marginBottom: "0.75rem",
        }}
      >
        <h2 style={{ margin: 0, fontSize: "1.2rem" }}>
          Candidates ({rankedRows.length})
        </h2>
        <div className="segmented" role="group" aria-label="Candidate layout">
          {["list", "board"].map((mode) => (
            <button key={mode} type="button" aria-pressed={layout === mode} onClick={() => setLayout(mode)}>
              {mode === "list" ? "Ranked list" : "Hiring board"}
            </button>
          ))}
        </div>
        <input
          type="search"
          className="input"
          style={{ maxWidth: "260px" }}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search student name..."
        />
      </div>

      {/* Selection Filter Pills */}
      <div className="pill-tabs">
        {SELECTION_FILTERS.map((f) => (
          <button
            key={f.key}
            type="button"
            className={`pill-tab ${selectionFilter === f.key ? "active" : ""}`}
            onClick={() => setSelectionFilter(f.key)}
          >
            {f.label}
          </button>
        ))}
      </div>

      {rankedRows.length === 0 ? (
        <div className="card" style={{ color: "var(--text-muted)" }}>
          No students match this selection.
        </div>
      ) : layout === "board" ? (
        <Kanban
          columns={HIRING_STAGES}
          cards={rankedRows.map(({ app, rankLabel }) => ({ id: app.id, column: app.status, app, rankLabel }))}
          onMove={handleStatusChange}
          onOpen={setSelectedApplicantId}
          labelFor={(card) => card.app.candidate?.pii?.name || `Candidate #${card.app.candidate?.id}`}
          renderCard={({ app, rankLabel }) => {
            const score = formatScore(app);
            return (
              <>
                <strong>{app.candidate?.pii?.name || `Candidate #${app.candidate?.id}`}</strong>
                <span className="kanban-meta">
                  <span>{rankLabel === "—" ? "Unranked" : `Rank ${rankLabel}`}</span>
                  <span className={`badge ${score.badge}`}>{score.text}</span>
                </span>
              </>
            );
          }}
        />
      ) : (
        <div className="card" style={{ padding: 0, overflow: "hidden" }}>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th style={{ width: "110px" }}>Rank</th>
                  <th>Student Name</th>
                  <th style={{ width: "150px", textAlign: "right" }}>Score</th>
                </tr>
              </thead>
              <tbody>
                {rankedRows.map(({ app, rankLabel }) => {
                  const cand = app.candidate || {};
                  const pii = cand.pii || {};
                  const scoreDisplay = formatScore(app);
                  return (
                    <tr
                      key={app.id}
                      className="clickable-row"
                      onClick={() => setSelectedApplicantId(app.id)}
                    >
                      <td>
                        <span className={rankLabel === "—" ? "badge badge-gray" : "badge badge-blue"}>
                          {rankLabel}
                        </span>
                      </td>
                      <td style={{ fontWeight: 600 }}>
                        {pii.name || `Candidate #${cand.id}`}
                      </td>
                      <td style={{ textAlign: "right" }}>
                        <span className={`badge ${scoreDisplay.badge}`}>{scoreDisplay.text}</span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Full Student Details + Resume Viewer */}
      <ApplicantDetailModal
        applicant={selectedEntry?.app || null}
        rankLabel={selectedEntry?.rankLabel !== "—" ? `Rank ${selectedEntry?.rankLabel}` : null}
        onClose={() => setSelectedApplicantId(null)}
        onStatusChange={handleStatusChange}
      />
    </div>
  );
}
