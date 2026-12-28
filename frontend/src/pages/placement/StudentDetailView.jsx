import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Ban,
  CheckCircle2,
  Download,
  FileText,
  Github,
  Linkedin,
  Mail,
  Phone,
  ShieldAlert,
  Trash2,
  UserCheck,
} from "lucide-react";
import { api } from "../../api/client";
import ResumePreviewModal from "../../components/ResumePreviewModal";
import ScoreBreakdownCard from "../../components/ScoreBreakdownCard";

const BUCKET_META = {
  hired: { label: "Hired", badge: "badge-green" },
  in_progress: { label: "In Progress", badge: "badge-blue" },
  rejected: { label: "Rejected", badge: "badge-red" },
  not_applied: { label: "Not Applied", badge: "badge-gray" },
};

export default function StudentDetailView({ portalRole = "faculty" }) {
  const isAdmin = portalRole === "admin";
  const rolePrefix = isAdmin ? "admin" : "faculty";
  const { studentId } = useParams();
  const navigate = useNavigate();

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState(null);
  const [activeTab, setActiveTab] = useState("applied"); // applied | all_jobs
  const [jobBucketFilter, setJobBucketFilter] = useState("all");
  const [previewDoc, setPreviewDoc] = useState(null);

  const loadData = () => {
    setLoading(true);
    api
      .getPlacementStudentDetail(rolePrefix, studentId)
      .then(setData)
      .catch((err) => setMessage({ type: "error", text: err.message }))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadData();
  }, [rolePrefix, studentId]);

  const handleToggleJobBan = async () => {
    const student = data?.student;
    if (!student) return;
    const nextBanned = !student.job_apply_banned;
    let reason = null;
    if (nextBanned) {
      const input = window.prompt(
        `Reason for banning ${student.pii?.name || student.email} from applying to jobs:`,
        "Placement policy restriction"
      );
      if (input === null) return;
      reason = input;
    }
    try {
      await api.toggleStudentJobBan(rolePrefix, student.id, nextBanned, reason);
      setMessage({
        type: "success",
        text: nextBanned
          ? "Student banned from applying for jobs."
          : "Student job-apply ban removed.",
      });
      loadData();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    }
  };

  const handleSemesterChange = async (semVal) => {
    const student = data?.student;
    if (!student || !semVal) return;
    try {
      await api.updateStudentSemester(rolePrefix, student.id, { semester: Number(semVal) });
      loadData();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    }
  };

  const handleToggleAccountBan = async () => {
    const student = data?.student;
    if (!student) return;
    const nextBanned = !student.is_banned;
    let reason = null;
    if (nextBanned) {
      const input = window.prompt(`Reason for banning account ${student.email}:`, "Suspended by administrator");
      if (input === null) return;
      reason = input;
    }
    try {
      await api.banUserAdmin(student.user_id, nextBanned, reason);
      setMessage({
        type: "success",
        text: nextBanned ? "Student account banned." : "Student account unbanned.",
      });
      loadData();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    }
  };

  const handleDeleteAccount = async () => {
    const student = data?.student;
    if (!student) return;
    if (!window.confirm(`Permanently delete student account ${student.email}?`)) return;
    try {
      await api.deleteUserAdmin(student.user_id);
      navigate("/admin/students");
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

  const handleDownloadResume = async (doc) => {
    try {
      const { blob } = await api.getStudentResumeBlob(rolePrefix, data.student.id, doc.id, true);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = doc.file_name || "resume.pdf";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    }
  };

  if (loading) return <div className="container"><div className="card">Loading student profile...</div></div>;
  if (!data) return <div className="container"><div className="alert alert-error">{message?.text || "Not found"}</div></div>;

  const { student, applications = [], all_jobs_status: allJobsStatus = [], summary = {} } = data;
  const pii = student.pii || {};
  const docs = student.documents || [];
  const backPath = `/${rolePrefix}/students`;

  const filteredAllJobs = allJobsStatus.filter((row) => {
    if (jobBucketFilter === "all") return true;
    return row.status_bucket === jobBucketFilter;
  });

  return (
    <div className="container">
      <div style={{ marginBottom: "1rem" }}>
        <Link to={backPath} className="btn btn-secondary btn-sm">
          <ArrowLeft size={14} /> Back to Students
        </Link>
      </div>

      {message && (
        <div className={`alert ${message.type === "error" ? "alert-error" : "alert-success"}`}>
          {message.text}
        </div>
      )}

      {/* Profile Header Card */}
      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <div className="card-header" style={{ marginBottom: "0.75rem" }}>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
              <h1 className="page-title">{pii.name || student.email}</h1>
              <span className={`badge ${student.is_active ? "badge-green" : "badge-amber"}`}>
                {student.is_active ? "Active Account" : "Pending Invite"}
              </span>
              {student.is_banned && <span className="badge badge-red">Account Banned</span>}
              {student.job_apply_banned && <span className="badge badge-amber">Banned from Jobs</span>}
            </div>
            <p className="page-subtitle">
              USN: <span className="mono">{student.usn || "-"}</span> &bull;{" "}
              {student.department || "Dept N/A"} &bull; {student.college || "College N/A"} &bull; CGPA:{" "}
              <strong>{student.cgpa ?? "N/A"}</strong> &bull; Batch:{" "}
              <strong>{student.passout_year ?? "N/A"}</strong> &bull; Exp:{" "}
              <strong>{student.experience_years ?? 0} yrs</strong>
            </p>
          </div>

          <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
            <select
              className="select"
              style={{ width: "auto" }}
              value={student.semester || ""}
              onChange={(e) => handleSemesterChange(e.target.value)}
            >
              <option value="">Set Semester</option>
              {[1, 2, 3, 4, 5, 6, 7, 8].map((sem) => (
                <option key={sem} value={sem}>Semester {sem}</option>
              ))}
            </select>

            <button type="button" className="btn btn-secondary btn-sm" onClick={handleToggleJobBan}>
              {student.job_apply_banned ? <CheckCircle2 size={14} /> : <Ban size={14} />}
              {student.job_apply_banned ? "Unban from Jobs" : "Ban from Jobs"}
            </button>

            {isAdmin && (
              <>
                <button type="button" className="btn btn-secondary btn-sm" onClick={handleToggleAccountBan}>
                  {student.is_banned ? <UserCheck size={14} /> : <ShieldAlert size={14} />}
                  {student.is_banned ? "Unban Account" : "Ban Account"}
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  style={{ color: "var(--danger)" }}
                  onClick={handleDeleteAccount}
                >
                  <Trash2 size={14} /> Delete Account
                </button>
              </>
            )}
          </div>
        </div>

        {student.job_apply_banned && (
          <div className="alert alert-error" style={{ marginBottom: "0.85rem" }}>
            <strong>Job Application Ban Active:</strong> {student.job_ban_reason || "Restricted"}
          </div>
        )}

        {/* Contact & Links */}
        <div
          style={{
            display: "flex",
            gap: "1rem",
            flexWrap: "wrap",
            fontSize: "0.86rem",
            color: "var(--text-muted)",
            marginBottom: "0.9rem",
          }}
        >
          {student.email && (
            <span style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
              <Mail size={14} /> {student.email}
            </span>
          )}
          {pii.phone && (
            <span style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
              <Phone size={14} /> {pii.phone}
            </span>
          )}
          {pii.github_url && (
            <a href={pii.github_url} target="_blank" rel="noreferrer" style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
              <Github size={14} /> GitHub
            </a>
          )}
          {pii.linkedin_url && (
            <a href={pii.linkedin_url} target="_blank" rel="noreferrer" style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
              <Linkedin size={14} /> LinkedIn
            </a>
          )}
        </div>

        <div className="chips">
          {(student.programming_languages || []).map((l) => (
            <span key={`lang-${l}`} className="badge badge-blue">{l}</span>
          ))}
          {(student.skills || []).map((s) => (
            <span key={`sk-${s}`} className="chip">{s}</span>
          ))}
        </div>

        {(student.achievements || []).length > 0 && (
          <div style={{ marginTop: "0.9rem", fontSize: "0.88rem" }}>
            <strong>Achievements:</strong>
            <ul style={{ margin: "0.3rem 0 0", paddingLeft: "1.2rem" }}>
              {student.achievements.map((a, i) => (
                <li key={i}>{a}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Resumes Section */}
      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <div className="card-header" style={{ marginBottom: "0.65rem" }}>
          <h3 style={{ margin: 0 }}>Uploaded Resumes ({docs.length})</h3>
          {docs.length === 0 && student.resume_summary && (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setPreviewDoc({ id: null, file_name: "Profile Summary", has_file: false })}
            >
              <FileText size={14} /> View Profile Summary
            </button>
          )}
        </div>
        {docs.length === 0 ? (
          <p style={{ margin: 0, color: "var(--text-muted)", fontSize: "0.9rem" }}>
            No resume files uploaded by this student yet.
          </p>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: "0.55rem" }}>
            {docs.map((doc) => (
              <div
                key={doc.id}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  gap: "1rem",
                  padding: "0.65rem 0.85rem",
                  border: "1px solid var(--border)",
                  borderRadius: "10px",
                  flexWrap: "wrap",
                }}
              >
                <div>
                  <div style={{ fontWeight: 600, display: "flex", alignItems: "center", gap: "0.45rem" }}>
                    <FileText size={15} /> {doc.file_name}
                    {student.default_resume_id === doc.id && (
                      <span className="badge badge-blue">Default</span>
                    )}
                  </div>
                  <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                    Uploaded {doc.created_at ? new Date(doc.created_at).toLocaleString() : "-"}
                  </div>
                </div>
                <div style={{ display: "flex", gap: "0.45rem" }}>
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => setPreviewDoc(doc)}
                  >
                    <FileText size={13} /> View Resume
                  </button>
                  {doc.has_file && (
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => handleDownloadResume(doc)}
                    >
                      <Download size={13} /> Download
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Placement Status Summary Cards */}
      <div className="grid grid-4" style={{ marginBottom: "1.25rem" }}>
        <div className="card">
          <div className="detail-item-label">Total Applied</div>
          <div style={{ fontSize: "1.5rem", fontWeight: 700 }}>{summary.applied_count ?? applications.length}</div>
        </div>
        <div className="card">
          <div className="detail-item-label">Hired</div>
          <div style={{ fontSize: "1.5rem", fontWeight: 700, color: "var(--success)" }}>
            {summary.hired_count ?? 0}
          </div>
        </div>
        <div className="card">
          <div className="detail-item-label">In Progress</div>
          <div style={{ fontSize: "1.5rem", fontWeight: 700, color: "var(--primary)" }}>
            {summary.in_progress_count ?? 0}
          </div>
        </div>
        <div className="card">
          <div className="detail-item-label">Rejected / Not Applied</div>
          <div style={{ fontSize: "1.5rem", fontWeight: 700 }}>
            <span style={{ color: "var(--danger)" }}>{summary.rejected_count ?? 0}</span>
            <span style={{ fontSize: "0.95rem", color: "var(--text-muted)", fontWeight: 500 }}>
              {" "} / {summary.not_applied_count ?? 0} open-left
            </span>
          </div>
        </div>
      </div>

      {/* Tabs: Applied Jobs vs All Jobs Status */}
      <div className="tabs">
        <button
          type="button"
          className={`tab-btn ${activeTab === "applied" ? "active" : ""}`}
          onClick={() => setActiveTab("applied")}
        >
          Applied Jobs ({applications.length})
        </button>
        <button
          type="button"
          className={`tab-btn ${activeTab === "all_jobs" ? "active" : ""}`}
          onClick={() => setActiveTab("all_jobs")}
        >
          All Jobs Status ({allJobsStatus.length})
        </button>
      </div>

      {activeTab === "applied" ? (
        applications.length === 0 ? (
          <div className="card">This student has not applied to any jobs yet.</div>
        ) : (
          <div className="grid" style={{ gap: "1rem" }}>
            {applications.map((app) => {
              const bucket = BUCKET_META[app.status_bucket] || BUCKET_META.in_progress;
              return (
                <div key={app.id} className="card">
                  <div className="card-header" style={{ marginBottom: "0.4rem" }}>
                    <div>
                      <h3 style={{ margin: 0 }}>{app.job?.role || `Job #${app.job_id}`}</h3>
                      <div style={{ fontSize: "0.86rem", color: "var(--text-muted)" }}>
                        {app.job?.company_name} &bull; Applied {new Date(app.applied_on).toLocaleDateString()}
                      </div>
                    </div>
                    <div style={{ display: "flex", gap: "0.4rem", alignItems: "center", flexWrap: "wrap" }}>
                      {app.applied_by_role && app.applied_by_role !== "candidate" && (
                        <span className="badge badge-pink" style={{ textTransform: "capitalize" }}>
                          By {app.applied_by_role}
                        </span>
                      )}
                      <span className={`badge ${bucket.badge}`}>
                        {bucket.label} ({app.status})
                      </span>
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
                  </div>
                  <ScoreBreakdownCard
                    score={app.score}
                    eligible={app.eligible}
                    ineligibleReason={app.ineligible_reason}
                  />
                </div>
              );
            })}
          </div>
        )
      ) : (
        <>
          <div className="pill-tabs">
            {[
              { key: "all", label: "All Jobs" },
              { key: "hired", label: "Hired" },
              { key: "in_progress", label: "In Progress" },
              { key: "rejected", label: "Rejected" },
              { key: "not_applied", label: "Not Applied" },
            ].map((b) => (
              <button
                key={b.key}
                type="button"
                className={`pill-tab ${jobBucketFilter === b.key ? "active" : ""}`}
                onClick={() => setJobBucketFilter(b.key)}
              >
                {b.label}
              </button>
            ))}
          </div>

          {filteredAllJobs.length === 0 ? (
            <div className="card">No jobs match this status filter.</div>
          ) : (
            <div className="card" style={{ padding: 0, overflow: "hidden" }}>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Role &amp; Company</th>
                      <th>Job Status</th>
                      <th>Student Status</th>
                      <th>Eligibility / Score</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredAllJobs.map((row) => {
                      const bucket = BUCKET_META[row.status_bucket] || BUCKET_META.not_applied;
                      return (
                        <tr key={row.job_id}>
                          <td>
                            <div style={{ fontWeight: 600 }}>{row.role}</div>
                            <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
                              {row.company_name || "-"}
                            </div>
                          </td>
                          <td>
                            <span className="badge badge-gray" style={{ textTransform: "capitalize" }}>
                              {row.job_status}
                            </span>
                          </td>
                          <td>
                            <span className={`badge ${bucket.badge}`}>
                              {bucket.label}
                              {row.status_bucket !== "not_applied" ? ` (${row.application_status})` : ""}
                            </span>
                            {row.applied_by_role && row.applied_by_role !== "candidate" && (
                              <span className="badge badge-pink" style={{ marginLeft: "0.35rem", textTransform: "capitalize" }}>
                                By {row.applied_by_role}
                              </span>
                            )}
                          </td>
                          <td>
                            {row.eligible ? (
                              row.score?.scored_at ? (
                                <span className="badge badge-green">
                                  {Math.round((Number(row.score.hybrid_score) || 0) * 100)}% Match
                                </span>
                              ) : (
                                <span className="badge badge-blue">Eligible</span>
                              )
                            ) : (
                              <span className="badge badge-amber" title={row.ineligible_reason || ""}>
                                {row.ineligible_reason || "Ineligible"}
                              </span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}

      {previewDoc && (
        <ResumePreviewModal
          rolePrefix={rolePrefix}
          studentId={student.id}
          studentName={pii.name || student.email}
          documentItem={previewDoc}
          fallbackSummary={student.resume_summary || ""}
          onClose={() => setPreviewDoc(null)}
        />
      )}
    </div>
  );
}
