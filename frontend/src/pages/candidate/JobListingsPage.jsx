import React, { useEffect, useState } from "react";
import { Briefcase, CheckCircle2, AlertTriangle, Send, Ban } from "lucide-react";
import { api } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import FilterBar from "../../components/FilterBar";

export default function JobListingsPage() {
  const { user } = useAuth();
  const [jobs, setJobs] = useState([]);
  const [search, setSearch] = useState("");
  const [eligFilter, setEligFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState(null);
  const [applyingId, setApplyingId] = useState(null);

  const loadJobs = async () => {
    setLoading(true);
    try {
      const data = await api.getJobs({ search });
      setJobs(data.jobs || []);
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadJobs();
  }, []);

  const handleApply = async (jobId) => {
    setApplyingId(jobId);
    setMessage(null);
    try {
      const res = await api.applyToJob(jobId);
      const app = res.application;
      setMessage({
        type: app.eligible ? "success" : "info",
        text: app.eligible
          ? "Application submitted and passed deterministic SQL eligibility gates!"
          : `Application recorded, but flagged ineligible: ${app.ineligible_reason}`,
      });
      await loadJobs();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    } finally {
      setApplyingId(null);
    }
  };

  const filteredJobs = jobs.filter((j) => {
    if (eligFilter === "eligible" && !j.candidate_eligible_preview) return false;
    if (eligFilter === "ineligible" && j.candidate_eligible_preview) return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      const hay = `${j.role} ${j.company_name || ""} ${(j.target_skills || []).join(" ")} ${j.requirement || ""}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const isJobBanned = Boolean(user?.job_apply_banned || jobs[0]?.job_apply_banned);
  const jobBanReason = user?.job_ban_reason || jobs[0]?.job_ban_reason || "";

  return (
    <div className="container">
      <div className="page-header">
        <div>
          <h1 className="page-title">Open Jobs</h1>
          <p className="page-subtitle">Browse active roles with live eligibility checks.</p>
        </div>
      </div>

      {isJobBanned && (
        <div className="alert alert-error" style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <Ban size={16} />
          <span>
            <strong>Job Applications Restricted:</strong>{" "}
            {jobBanReason || "You have been banned from applying for jobs by faculty or admin."}
          </span>
        </div>
      )}

      <FilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search role, company, or skills..."
        selectValue={eligFilter}
        onSelectChange={setEligFilter}
        selectLabel="All Eligibility"
        selectOptions={[
          { value: "eligible", label: "Eligible Only" },
          { value: "ineligible", label: "Not Eligible" },
        ]}
      />

      {message && (
        <div className={`alert ${message.type === "error" ? "alert-error" : message.type === "success" ? "alert-success" : "alert-info"}`}>
          {message.text}
        </div>
      )}

      {loading ? (
        <div className="card">Loading open jobs...</div>
      ) : filteredJobs.length === 0 ? (
        <div className="card">No open job listings match your filter.</div>
      ) : (
        <div className="grid grid-2">
          {filteredJobs.map((job) => (
            <div key={job.id} className="card" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
              <div>
                <div className="card-header">
                  <div>
                    <h3 style={{ margin: 0, fontSize: "1.12rem" }}>{job.role}</h3>
                    <div style={{ fontSize: "0.9rem", color: "var(--text-muted)", marginTop: "0.2rem" }}>
                      <Briefcase size={14} style={{ verticalAlign: "middle", marginRight: "0.3rem" }} />
                      {job.company_name} {job.location ? `• ${job.location}` : ""} {job.ctc ? `• ${job.ctc}` : ""}
                    </div>
                    <span className={`badge ${job.company_verified ? "badge-green" : "badge-amber"}`} style={{ marginTop: "0.35rem" }}>
                      {job.company_verified ? "Company Verified" : "Company Unverified"}
                    </span>
                  </div>
                  {job.candidate_eligible_preview ? (
                    <span className="badge badge-green">
                      <CheckCircle2 size={13} /> Eligible
                    </span>
                  ) : (
                    <span className="badge badge-amber" title={job.candidate_ineligible_reason || ""}>
                      <AlertTriangle size={13} /> Cutoff Alert
                    </span>
                  )}
                </div>

                <p
                  style={{
                    fontSize: "0.88rem",
                    color: "var(--text-muted)",
                    marginTop: 0,
                    display: "-webkit-box",
                    WebkitLineClamp: 3,
                    WebkitBoxOrient: "vertical",
                    overflow: "hidden",
                  }}
                >
                  {job.requirement}
                </p>

                <div className="chips" style={{ marginBottom: "0.75rem" }}>
                  {(job.target_skills || []).slice(0, 5).map((skill) => (
                    <span key={skill} className="chip">{skill}</span>
                  ))}
                  {(job.target_skills || []).length > 5 && (
                    <span className="chip">+{job.target_skills.length - 5}</span>
                  )}
                </div>

                <div style={{ fontSize: "0.82rem", color: "var(--text-muted)", marginBottom: "0.75rem" }}>
                  CGPA &ge; {job.min_cgpa || 0} &bull; Exp &ge; {job.min_exp_years || 0} yrs
                  {job.allowed_grad_years?.length > 0 && ` • Batch ${job.allowed_grad_years.join(", ")}`}
                </div>

                {!job.candidate_eligible_preview && job.candidate_ineligible_reason && (
                  <div style={{ fontSize: "0.82rem", color: "var(--warning)", marginBottom: "0.75rem" }}>
                    {job.candidate_ineligible_reason}
                  </div>
                )}
              </div>

              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingTop: "0.65rem", borderTop: "1px solid var(--border)" }}>
                <span style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                  {job.valid_till ? `Deadline: ${new Date(job.valid_till).toLocaleDateString()}` : "Rolling deadline"}
                </span>

                {job.already_applied ? (
                  <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap", alignItems: "center" }}>
                    <span className="badge badge-blue">Applied ({job.application_status})</span>
                    {job.applied_by_role && job.applied_by_role !== "candidate" && (
                      <span className="badge badge-pink" style={{ textTransform: "capitalize" }}>
                        By {job.applied_by_role}
                      </span>
                    )}
                  </div>
                ) : (
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    disabled={applyingId === job.id || isJobBanned}
                    title={isJobBanned ? "You are banned from applying for jobs" : "Apply"}
                    onClick={() => handleApply(job.id)}
                  >
                    <Send size={14} /> {applyingId === job.id ? "Applying..." : isJobBanned ? "Banned" : "One-Click Apply"}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
