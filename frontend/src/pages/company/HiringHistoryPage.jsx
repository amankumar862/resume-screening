import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, Users, CheckCircle2 } from "lucide-react";
import { api } from "../../api/client";

export default function HiringHistoryPage() {
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .getCompanyJobs()
      .then((res) => setJobs(res.jobs || []))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const historyJobs = jobs.filter((j) => j.status !== "open");

  return (
    <div className="container">
      <div className="page-header">
        <div>
          <h1 className="page-title">Hiring History</h1>
          <p className="page-subtitle">
            Evaluated and closed job postings with finalized candidate scores.
          </p>
        </div>
        <Link to="/company/jobs" className="btn btn-secondary">
          <ArrowLeft size={16} /> Active Hiring
        </Link>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <div className="card">Loading hiring history...</div>
      ) : historyJobs.length === 0 ? (
        <div className="card" style={{ textAlign: "center", padding: "2.5rem 1.5rem" }}>
          <p style={{ margin: "0 0 1rem", color: "var(--text-muted)" }}>
            No evaluated or closed roles yet. Once you run scoring on an active role, it appears here.
          </p>
          <Link to="/company/jobs" className="btn btn-primary btn-sm">
            Go to Active Hiring
          </Link>
        </div>
      ) : (
        <div className="grid grid-2">
          {historyJobs.map((job) => (
            <Link
              key={job.id}
              to={`/company/jobs/${job.id}`}
              style={{ textDecoration: "none", color: "inherit" }}
            >
              <div className="card card-interactive" style={{ height: "100%" }}>
                <div className="card-header" style={{ marginBottom: "0.75rem" }}>
                  <div>
                    <h3 style={{ margin: 0, fontSize: "1.08rem" }}>{job.role}</h3>
                    <div style={{ fontSize: "0.85rem", color: "var(--text-muted)", marginTop: "0.2rem" }}>
                      {job.location || "Remote"}
                      {job.ctc ? ` • ${job.ctc}` : ""}
                    </div>
                  </div>
                  <span
                    className={`badge ${job.status === "scored" ? "badge-green" : "badge-gray"}`}
                    style={{ textTransform: "capitalize" }}
                  >
                    {job.status === "scored" ? "Evaluated" : job.status}
                  </span>
                </div>

                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "1rem",
                    fontSize: "0.84rem",
                    color: "var(--text-muted)",
                    borderTop: "1px solid var(--border)",
                    paddingTop: "0.7rem",
                    flexWrap: "wrap",
                  }}
                >
                  <div style={{ display: "flex", gap: "1rem" }}>
                    <span style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
                      <Users size={14} /> {job.total_applicants} Applicants
                    </span>
                    <span style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
                      <CheckCircle2 size={14} /> {job.eligible_applicants} Eligible
                    </span>
                  </div>
                  <span>{new Date(job.created_on).toLocaleDateString()}</span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
