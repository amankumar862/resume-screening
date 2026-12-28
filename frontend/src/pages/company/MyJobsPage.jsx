import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Users, CheckCircle2, History } from "lucide-react";
import { api } from "../../api/client";

export default function MyJobsPage() {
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

  const activeJobs = jobs.filter((j) => j.status === "open");
  const historyCount = jobs.length - activeJobs.length;

  return (
    <div className="container">
      <div className="page-header">
        <div>
          <h1 className="page-title">Active Hiring</h1>
          <p className="page-subtitle">
            Open roles accepting applications. Evaluated roles move to Hiring History.
          </p>
        </div>
        <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
          <Link to="/company/history" className="btn btn-secondary">
            <History size={16} /> History ({historyCount})
          </Link>
          <Link to="/company/jobs/new" className="btn btn-primary">
            <Plus size={16} /> Post New Job
          </Link>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <div className="card">Loading active roles...</div>
      ) : activeJobs.length === 0 ? (
        <div className="card" style={{ textAlign: "center", padding: "2.5rem 1.5rem" }}>
          <p style={{ margin: "0 0 1rem", color: "var(--text-muted)" }}>
            No active job postings right now.
          </p>
          <div style={{ display: "flex", justifyContent: "center", gap: "0.75rem", flexWrap: "wrap" }}>
            <Link to="/company/jobs/new" className="btn btn-primary btn-sm">
              <Plus size={14} /> Post New Job
            </Link>
            {historyCount > 0 && (
              <Link to="/company/history" className="btn btn-secondary btn-sm">
                <History size={14} /> View Hiring History ({historyCount})
              </Link>
            )}
          </div>
        </div>
      ) : (
        <div className="grid grid-2">
          {activeJobs.map((job) => (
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
                  <span className="badge badge-blue">Active</span>
                </div>

                <div
                  style={{
                    display: "flex",
                    gap: "1.1rem",
                    fontSize: "0.84rem",
                    color: "var(--text-muted)",
                    borderTop: "1px solid var(--border)",
                    paddingTop: "0.7rem",
                  }}
                >
                  <span style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
                    <Users size={14} /> {job.total_applicants} Applicants
                  </span>
                  <span style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
                    <CheckCircle2 size={14} /> {job.eligible_applicants} Eligible
                  </span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
