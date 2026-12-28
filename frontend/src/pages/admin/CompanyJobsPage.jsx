import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Play } from "lucide-react";
import { api } from "../../api/client";

export default function CompanyJobsPage() {
  const { companyId } = useParams();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [scoringId, setScoringId] = useState(null);
  const [message, setMessage] = useState(null);

  const loadJobs = () => {
    setLoading(true);
    api
      .getAdminCompanyJobs(companyId)
      .then(setData)
      .catch((err) => setMessage({ type: "error", text: err.message }))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadJobs();
  }, [companyId]);

  const handleScoreJob = async (jobId) => {
    setScoringId(jobId);
    setMessage(null);
    try {
      const res = await api.scoreJobAdmin(jobId);
      setMessage({
        type: "success",
        text: `Scored Job #${jobId}: ${res.eligible_count} eligible candidate(s) ranked.`,
      });
      loadJobs();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    } finally {
      setScoringId(null);
    }
  };

  if (loading) return <div className="container"><div className="card">Loading company jobs...</div></div>;
  if (!data) return null;

  const { company, jobs } = data;

  return (
    <div className="container">
      <div style={{ marginBottom: "1rem" }}>
        <Link to="/admin/companies" className="btn btn-secondary btn-sm">
          <ArrowLeft size={14} /> Back to Companies
        </Link>
      </div>

      <div className="page-header">
        <div>
          <h1 className="page-title">{company.company_name} — Job Postings</h1>
          <p className="page-subtitle">
            {company.location || "Location N/A"} &bull; {jobs.length} total job posting(s)
            {" "}&bull; <span className={`badge ${company.verified ? "badge-green" : "badge-amber"}`}>
              {company.verified ? "Verified company" : "Unverified company"}
            </span>
            {company.is_banned && <> &bull; <span className="badge badge-red">Company account banned</span></>}
          </p>
        </div>
      </div>

      {message && (
        <div className={`alert ${message.type === "error" ? "alert-error" : "alert-success"}`}>
          {message.text}
        </div>
      )}

      {jobs.length === 0 ? (
        <div className="card">This company has not posted any jobs yet.</div>
      ) : (
        <div className="grid grid-2">
          {jobs.map((job) => (
            <div key={job.id} className="card">
              <div className="card-header" style={{ marginBottom: "0.5rem" }}>
                <div>
                  <h3 style={{ margin: 0 }}>{job.role}</h3>
                  <div style={{ fontSize: "0.84rem", color: "var(--text-muted)" }}>
                    <span className={`badge ${job.company_verified ? "badge-green" : "badge-amber"}`}>
                      {job.company_verified ? "Verified company" : "Unverified company"}
                    </span>{" "}
                    CGPA &ge; {job.min_cgpa} &bull; Exp &ge; {job.min_exp_years} yrs
                    {job.allowed_grad_years?.length > 0 && ` • Batch: ${job.allowed_grad_years.join(", ")}`}
                  </div>
                </div>
                <span className={`badge ${job.status === "scored" ? "badge-green" : "badge-blue"}`} style={{ textTransform: "capitalize" }}>
                  {job.status}
                </span>
              </div>

              <p style={{ fontSize: "0.88rem", color: "var(--text-muted)", marginTop: 0 }}>
                {job.requirement}
              </p>

              <div className="chips" style={{ marginBottom: "0.75rem" }}>
                {(job.target_skills || []).map((s) => (
                  <span key={s} className="chip">{s}</span>
                ))}
              </div>

              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", borderTop: "1px solid var(--border)", paddingTop: "0.65rem" }}>
                <span style={{ fontSize: "0.84rem", color: "var(--text-muted)" }}>
                  {job.total_applicants} Total &bull; {job.eligible_applicants} Eligible
                </span>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  disabled={scoringId === job.id}
                  onClick={() => handleScoreJob(job.id)}
                >
                  <Play size={13} /> {scoringId === job.id ? "Scoring..." : "Run Batch Scoring"}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
