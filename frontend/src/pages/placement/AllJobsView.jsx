import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Ban, Briefcase, Play, Send, Trash2, CheckCircle2 } from "lucide-react";
import { api } from "../../api/client";
import FilterBar from "../../components/FilterBar";

export default function AllJobsView({ portalRole = "faculty" }) {
  const isAdmin = portalRole === "admin";
  const rolePrefix = isAdmin ? "admin" : "faculty";
  const navigate = useNavigate();

  const [jobs, setJobs] = useState([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState(null);
  const [busyId, setBusyId] = useState(null);

  const loadJobs = () => {
    setLoading(true);
    api
      .getPlacementJobs(rolePrefix)
      .then((res) => setJobs(res.jobs || []))
      .catch((err) => setMessage({ type: "error", text: err.message }))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadJobs();
  }, [rolePrefix]);

  const filtered = jobs.filter((j) => {
    if (statusFilter && j.status !== statusFilter) return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      const hay = `${j.role} ${j.company_name || ""} ${j.location || ""} ${(j.target_skills || []).join(" ")}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const handleScore = async (e, jobId) => {
    e.stopPropagation();
    setBusyId(jobId);
    setMessage(null);
    try {
      const res = await api.scoreJobAdmin(jobId);
      setMessage({ type: "success", text: `Scored Job #${jobId}: ${res.eligible_count} eligible ranked.` });
      loadJobs();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    } finally {
      setBusyId(null);
    }
  };

  const handleToggleBanJob = async (e, job) => {
    e.stopPropagation();
    const nextStatus = job.status === "banned" ? "open" : "banned";
    try {
      await api.updateAdminJobStatus(job.id, nextStatus);
      setMessage({
        type: "success",
        text: nextStatus === "banned" ? `Job "${job.role}" banned.` : `Job "${job.role}" reopened.`,
      });
      loadJobs();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    }
  };

  const handleDeleteJob = async (e, job) => {
    e.stopPropagation();
    if (!window.confirm(`Permanently delete job "${job.role}" and all its applications?`)) return;
    try {
      await api.deleteAdminJob(job.id);
      setMessage({ type: "success", text: `Deleted job "${job.role}".` });
      loadJobs();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    }
  };

  const isExpired = (job) => job.valid_till && new Date(job.valid_till).getTime() <= Date.now();

  return (
    <div className="container">
      <div className="page-header">
        <div>
          <h1 className="page-title">All Job Postings</h1>
          <p className="page-subtitle">Browse all company jobs, applicant progress, and trigger semester bulk apply.</p>
        </div>
        <Link to={`/${rolePrefix}/bulk-apply`} className="btn btn-primary">
          <Send size={15} /> Bulk Apply by Semester
        </Link>
      </div>

      <FilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search role, company, location, or skill..."
        selectValue={statusFilter}
        onSelectChange={setStatusFilter}
        selectLabel="All Statuses"
        selectOptions={[
          { value: "open", label: "Open" },
          { value: "scored", label: "Scored" },
          { value: "closed", label: "Closed" },
          { value: "banned", label: "Banned" },
        ]}
      />

      {message && (
        <div className={`alert ${message.type === "error" ? "alert-error" : "alert-success"}`}>
          {message.text}
        </div>
      )}

      {loading ? (
        <div className="card">Loading jobs...</div>
      ) : filtered.length === 0 ? (
        <div className="card">No job postings match your filter.</div>
      ) : (
        <div className="grid grid-2">
          {filtered.map((job) => (
            <div
              key={job.id}
              className="card card-interactive"
              style={{ cursor: "pointer", display: "flex", flexDirection: "column", justifyContent: "space-between" }}
              onClick={() => navigate(`/${rolePrefix}/jobs/${job.id}`)}
            >
              <div>
                <div className="card-header" style={{ marginBottom: "0.5rem" }}>
                  <div>
                    <h3 style={{ margin: 0 }}>{job.role}</h3>
                    <div style={{ fontSize: "0.86rem", color: "var(--text-muted)" }}>
                      <Briefcase size={13} style={{ verticalAlign: "middle", marginRight: "0.3rem" }} />
                      {job.company_name} {job.location ? `• ${job.location}` : ""} {job.ctc ? `• ${job.ctc}` : ""}
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: "0.35rem" }}>
                    {job.company_banned && <span className="badge badge-red">Company Banned</span>}
                    <span className={`badge ${job.company_verified ? "badge-green" : "badge-amber"}`}>
                      {job.company_verified ? "Verified" : "Unverified"}
                    </span>
                    {job.status === "open" && isExpired(job) && <span className="badge badge-amber">Expired</span>}
                    <span
                      className={`badge ${
                        job.status === "open"
                          ? "badge-blue"
                          : job.status === "scored"
                          ? "badge-green"
                          : job.status === "banned"
                          ? "badge-red"
                          : "badge-gray"
                      }`}
                      style={{ textTransform: "capitalize" }}
                    >
                      {job.status}
                    </span>
                  </div>
                </div>

                <div style={{ fontSize: "0.83rem", color: "var(--text-muted)", marginBottom: "0.6rem" }}>
                  CGPA &ge; {job.min_cgpa} &bull; Exp &ge; {job.min_exp_years} yrs
                  {job.allowed_grad_years?.length > 0 && ` • Batch: ${job.allowed_grad_years.join(", ")}`}
                </div>

                <div className="chips" style={{ marginBottom: "0.85rem" }}>
                  {(job.target_skills || []).slice(0, 6).map((s) => (
                    <span key={s} className="chip">{s}</span>
                  ))}
                </div>

                <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", marginBottom: "0.85rem" }}>
                  <span className="badge badge-blue">{job.total_applicants} Applied</span>
                  <span className="badge badge-green">{job.hired_count} Hired</span>
                  <span className="badge badge-amber">{job.in_progress_count} In Progress</span>
                  <span className="badge badge-red">{job.rejected_count} Rejected</span>
                </div>
              </div>

              <div
                style={{
                  display: "flex",
                  gap: "0.45rem",
                  flexWrap: "wrap",
                  borderTop: "1px solid var(--border)",
                  paddingTop: "0.7rem",
                }}
                onClick={(e) => e.stopPropagation()}
              >
                <Link to={`/${rolePrefix}/jobs/${job.id}`} className="btn btn-secondary btn-sm">
                  View Applicants
                </Link>
                {job.status === "open" && !isExpired(job) && !job.company_banned && (
                  <Link to={`/${rolePrefix}/bulk-apply?jobId=${job.id}`} className="btn btn-primary btn-sm">
                    <Send size={13} /> Bulk Apply
                  </Link>
                )}
                {isAdmin && (
                  <>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={busyId === job.id}
                      onClick={(e) => handleScore(e, job.id)}
                    >
                      <Play size={13} /> Score
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={(e) => handleToggleBanJob(e, job)}
                    >
                      {job.status === "banned" ? <CheckCircle2 size={13} /> : <Ban size={13} />}
                      {job.status === "banned" ? "Reopen" : "Ban Job"}
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      style={{ color: "var(--danger)" }}
                      onClick={(e) => handleDeleteJob(e, job)}
                    >
                      <Trash2 size={13} /> Delete
                    </button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
