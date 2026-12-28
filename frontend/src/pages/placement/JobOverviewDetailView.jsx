import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Ban, CheckCircle2, FileText, Play, Send, Trash2 } from "lucide-react";
import { api } from "../../api/client";
import ResumePreviewModal from "../../components/ResumePreviewModal";

const BUCKET_FILTERS = [
  { key: "all", label: "All Applicants" },
  { key: "hired", label: "Hired" },
  { key: "in_progress", label: "In Progress" },
  { key: "rejected", label: "Rejected" },
  { key: "eligible", label: "Eligible" },
  { key: "ineligible", label: "Ineligible" },
];

export default function JobOverviewDetailView({ portalRole = "faculty" }) {
  const isAdmin = portalRole === "admin";
  const rolePrefix = isAdmin ? "admin" : "faculty";
  const { jobId } = useParams();
  const navigate = useNavigate();

  const [data, setData] = useState(null);
  const [filter, setFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [scoring, setScoring] = useState(false);
  const [message, setMessage] = useState(null);
  const [previewTarget, setPreviewTarget] = useState(null);

  const loadData = () => {
    setLoading(true);
    api
      .getPlacementJobDetail(rolePrefix, jobId)
      .then(setData)
      .catch((err) => setMessage({ type: "error", text: err.message }))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadData();
  }, [rolePrefix, jobId]);

  const handleScore = async () => {
    setScoring(true);
    setMessage(null);
    try {
      const res = await api.scoreJobAdmin(jobId);
      setMessage({ type: "success", text: `Scored: ${res.eligible_count} eligible candidate(s) ranked.` });
      loadData();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    } finally {
      setScoring(false);
    }
  };

  const handleToggleBanJob = async () => {
    const job = data?.job;
    if (!job) return;
    const nextStatus = job.status === "banned" ? "open" : "banned";
    try {
      await api.updateAdminJobStatus(job.id, nextStatus);
      loadData();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    }
  };

  const handleDeleteJob = async () => {
    if (!window.confirm("Permanently delete this job posting and all applications?")) return;
    try {
      await api.deleteAdminJob(jobId);
      navigate(`/${rolePrefix}/jobs`);
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    }
  };

  const handleDeleteApplication = async (appId) => {
    if (!window.confirm("Delete this application permanently?")) return;
    try {
      await api.deleteApplicationAdmin(appId);
      setMessage({ type: "success", text: "Application deleted." });
      loadData();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    }
  };

  const isExpired = data?.job?.valid_till && new Date(data.job.valid_till).getTime() <= Date.now();

  if (loading) return <div className="container"><div className="card">Loading job details...</div></div>;
  if (!data) return <div className="container"><div className="alert alert-error">{message?.text || "Not found"}</div></div>;

  const { job, applicants = [] } = data;
  const filtered = applicants.filter((app) => {
    if (filter === "eligible" && !app.eligible) return false;
    if (filter === "ineligible" && app.eligible) return false;
    if (["hired", "in_progress", "rejected"].includes(filter) && app.status_bucket !== filter) {
      return false;
    }
    if (search.trim()) {
      const q = search.toLowerCase();
      const cand = app.candidate || {};
      const hay = `${cand.pii?.name || ""} ${cand.usn || ""} ${cand.department || ""}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  return (
    <div className="container">
      <div style={{ marginBottom: "1rem" }}>
        <Link to={`/${rolePrefix}/jobs`} className="btn btn-secondary btn-sm">
          <ArrowLeft size={14} /> Back to All Jobs
        </Link>
      </div>

      <div className="page-header">
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", flexWrap: "wrap" }}>
            <h1 className="page-title">{job.role}</h1>
            <span className="badge badge-blue" style={{ textTransform: "capitalize" }}>{job.status}</span>
          </div>
          <p className="page-subtitle">
            {job.company_name} &bull; {job.total_applicants} Applicants &bull; {job.eligible_applicants} Eligible
            &bull; Min CGPA {job.min_cgpa}
          </p>
          <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
            <span className={`badge ${job.company_verified ? "badge-green" : "badge-amber"}`}>
              {job.company_verified ? "Verified company" : "Unverified company"}
            </span>
            {job.company_banned && <span className="badge badge-red">Company account banned</span>}
            {isExpired && job.status === "open" && <span className="badge badge-amber">Expired</span>}
          </div>
        </div>

        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
          {job.status === "open" && !isExpired && !job.company_banned && (
            <Link to={`/${rolePrefix}/bulk-apply?jobId=${job.id}`} className="btn btn-primary btn-sm">
              <Send size={14} /> Bulk Apply Students
            </Link>
          )}
          {isAdmin && (
            <>
              <button type="button" className="btn btn-secondary btn-sm" disabled={scoring} onClick={handleScore}>
                <Play size={14} /> {scoring ? "Scoring..." : "Run Scoring"}
              </button>
              <button type="button" className="btn btn-secondary btn-sm" onClick={handleToggleBanJob}>
                {job.status === "banned" ? <CheckCircle2 size={14} /> : <Ban size={14} />}
                {job.status === "banned" ? "Reopen Job" : "Ban Job"}
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                style={{ color: "var(--danger)" }}
                onClick={handleDeleteJob}
              >
                <Trash2 size={14} /> Delete Job
              </button>
            </>
          )}
        </div>
      </div>

      {message && (
        <div className={`alert ${message.type === "error" ? "alert-error" : "alert-success"}`}>
          {message.text}
        </div>
      )}

      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <p style={{ marginTop: 0, whiteSpace: "pre-line" }}>{job.requirement}</p>
        <div className="chips">
          {(job.target_skills || []).map((s) => (
            <span key={s} className="chip">{s}</span>
          ))}
        </div>
      </div>

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.75rem", flexWrap: "wrap", marginBottom: "0.75rem" }}>
        <h2 style={{ margin: 0, fontSize: "1.15rem" }}>Applicants ({filtered.length})</h2>
        <input
          type="search"
          className="input"
          style={{ maxWidth: "260px" }}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search student or USN..."
        />
      </div>

      <div className="pill-tabs">
        {BUCKET_FILTERS.map((f) => (
          <button
            key={f.key}
            type="button"
            className={`pill-tab ${filter === f.key ? "active" : ""}`}
            onClick={() => setFilter(f.key)}
          >
            {f.label}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <div className="card">No applicants match this filter.</div>
      ) : (
        <div className="card" style={{ padding: 0, overflow: "hidden" }}>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Student</th>
                  <th>USN / Sem</th>
                  <th>Status</th>
                  <th>Score / Eligibility</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((app) => {
                  const cand = app.candidate || {};
                  const pii = cand.pii || {};
                  const studentDetailUrl = isAdmin
                    ? `/admin/students/${cand.id}/applications`
                    : `/faculty/students/${cand.id}`;
                  return (
                    <tr key={app.id}>
                      <td>
                        <div style={{ fontWeight: 600 }}>{pii.name || `Candidate #${cand.id}`}</div>
                        <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                          CGPA {cand.cgpa ?? "-"} &bull; {app.applied_by_role !== "candidate" ? `Bulk Applied by ${app.applied_by_role}` : "Self Applied"}
                        </div>
                      </td>
                      <td>
                        <span className="mono">{cand.usn || "-"}</span> &bull; Sem {cand.semester ?? "-"}
                      </td>
                      <td>
                        <span
                          className={`badge ${
                            app.status_bucket === "hired"
                              ? "badge-green"
                              : app.status_bucket === "rejected"
                              ? "badge-red"
                              : "badge-blue"
                          }`}
                          style={{ textTransform: "capitalize" }}
                        >
                          {app.status_bucket.replace("_", " ")} ({app.status})
                        </span>
                      </td>
                      <td>
                        {!app.eligible ? (
                          <span className="badge badge-red" title={app.ineligible_reason || ""}>Ineligible</span>
                        ) : app.score?.scored_at ? (
                          <span className="badge badge-green">
                            {Math.round((Number(app.score.hybrid_score) || 0) * 100)}%
                          </span>
                        ) : (
                          <span className="badge badge-amber">Pending Score</span>
                        )}
                      </td>
                      <td>
                        <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
                          <Link to={studentDetailUrl} className="btn btn-secondary btn-sm">
                            Profile
                          </Link>
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            onClick={() =>
                              setPreviewTarget({
                                studentId: cand.id,
                                studentName: pii.name || `Candidate #${cand.id}`,
                                documentItem: app.resume_summary || null,
                                fallbackSummary: cand.resume_summary || "",
                              })
                            }
                            disabled={!app.resume_summary && !cand.resume_summary}
                          >
                            <FileText size={13} /> Resume
                          </button>
                          {isAdmin && (
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              style={{ color: "var(--danger)" }}
                              onClick={() => handleDeleteApplication(app.id)}
                            >
                              <Trash2 size={13} /> Delete
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {previewTarget && (
        <ResumePreviewModal
          rolePrefix={rolePrefix}
          studentId={previewTarget.studentId}
          studentName={previewTarget.studentName}
          documentItem={previewTarget.documentItem}
          fallbackSummary={previewTarget.fallbackSummary}
          onClose={() => setPreviewTarget(null)}
        />
      )}
    </div>
  );
}
