import React, { useEffect, useState } from "react";
import { api } from "../../api/client";
import ScoreBreakdownCard from "../../components/ScoreBreakdownCard";

const STATUS_BADGE = {
  applied: "badge-blue",
  shortlisted: "badge-green",
  interview: "badge-amber",
  hired: "badge-green",
  rejected: "badge-red",
};

export default function AppliedHistoryPage() {
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .getCandidateApplications()
      .then((res) => setApplications(res.applications || []))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="container">
      <div className="page-header">
        <div>
          <h1 className="page-title">Applied History</h1>
          <p className="page-subtitle">Track application status and score breakdowns.</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <div className="card">Loading application history...</div>
      ) : applications.length === 0 ? (
        <div className="card">You have not applied to any jobs yet.</div>
      ) : (
        <div className="grid" style={{ gap: "1rem" }}>
          {applications.map((app) => (
            <div key={app.id} className="card">
              <div className="card-header" style={{ marginBottom: "0.4rem" }}>
                <div>
                  <h3 style={{ margin: 0 }}>{app.job?.role || `Job #${app.job_id}`}</h3>
                  <div style={{ fontSize: "0.88rem", color: "var(--text-muted)" }}>
                    {app.job?.company_name} &bull; Applied on {new Date(app.applied_on).toLocaleDateString()}
                  </div>
                </div>
                <div style={{ display: "flex", gap: "0.4rem", alignItems: "center", flexWrap: "wrap" }}>
                  {app.applied_by_role && app.applied_by_role !== "candidate" && (
                    <span className="badge badge-pink" style={{ textTransform: "capitalize" }}>
                      Bulk Applied by {app.applied_by_role}
                    </span>
                  )}
                  <span className={`badge ${STATUS_BADGE[app.status] || "badge-gray"}`} style={{ textTransform: "capitalize" }}>
                    {app.status}
                  </span>
                </div>
              </div>

              <ScoreBreakdownCard
                score={app.score}
                eligible={app.eligible}
                ineligibleReason={app.ineligible_reason}
              />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
