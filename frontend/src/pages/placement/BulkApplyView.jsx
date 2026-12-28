import React, { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowLeft, CheckSquare, Send, Square } from "lucide-react";
import { api } from "../../api/client";

const SEMESTER_OPTIONS = [
  { value: "all", label: "All Semesters" },
  { value: "1", label: "Semester 1" },
  { value: "2", label: "Semester 2" },
  { value: "3", label: "Semester 3" },
  { value: "4", label: "Semester 4" },
  { value: "5", label: "Semester 5" },
  { value: "6", label: "Semester 6" },
  { value: "7", label: "Semester 7" },
  { value: "8", label: "Semester 8" },
  { value: "0", label: "Unassigned Semester" },
];

export default function BulkApplyView({ portalRole = "faculty" }) {
  const isAdmin = portalRole === "admin";
  const rolePrefix = isAdmin ? "admin" : "faculty";
  const [searchParams] = useSearchParams();
  const initialJobId = searchParams.get("jobId") || "";

  const [jobs, setJobs] = useState([]);
  const [students, setStudents] = useState([]);
  const [selectedJobId, setSelectedJobId] = useState(initialJobId);
  const [semester, setSemester] = useState("all");
  const [search, setSearch] = useState("");
  const [skipIneligible, setSkipIneligible] = useState(false);
  const [selectedIds, setSelectedIds] = useState([]);

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");

  const loadInitial = async () => {
    setLoading(true);
    setError("");
    try {
      const [jobsRes, studentsRes] = await Promise.all([
        api.getPlacementJobs(rolePrefix, { status: "open" }),
        api.getPlacementStudents(rolePrefix),
      ]);
      const openJobs = (jobsRes.jobs || []).filter(
        (job) => !job.company_banned && (!job.valid_till || new Date(job.valid_till).getTime() > Date.now())
      );
      setJobs(openJobs);
      setStudents(studentsRes.students || []);
      if (!selectedJobId && openJobs.length > 0) {
        setSelectedJobId(String(openJobs[0].id));
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadInitial();
  }, [rolePrefix]);

  const selectedJob = useMemo(
    () => jobs.find((j) => String(j.id) === String(selectedJobId)) || null,
    [jobs, selectedJobId]
  );

  // Compute deterministic eligibility preview locally for UI display
  const checkEligiblePreview = (student, job) => {
    if (!job) return { ok: true, reason: null };
    const cgpa = Number(student.cgpa ?? 0);
    if (student.cgpa === null || student.cgpa === undefined) {
      return { ok: false, reason: "Missing CGPA" };
    }
    if (cgpa < Number(job.min_cgpa || 0)) {
      return { ok: false, reason: `CGPA ${cgpa} < ${job.min_cgpa}` };
    }
    if ((job.allowed_grad_years || []).length > 0) {
      if (!job.allowed_grad_years.includes(student.passout_year)) {
        return { ok: false, reason: `Batch ${student.passout_year ?? "?"} not in ${job.allowed_grad_years.join(", ")}` };
      }
    }
    if (Number(student.experience_years || 0) < Number(job.min_exp_years || 0)) {
      return { ok: false, reason: `Exp ${student.experience_years || 0} < ${job.min_exp_years}` };
    }
    return { ok: true, reason: null };
  };

  const semesterStudents = useMemo(() => {
    return students.filter((s) => {
      if (semester === "0" && s.semester !== null && s.semester !== undefined) return false;
      if (semester !== "all" && semester !== "0" && String(s.semester || "") !== semester) {
        return false;
      }
      if (search.trim()) {
        const q = search.toLowerCase();
        const hay = `${s.pii?.name || ""} ${s.email || ""} ${s.usn || ""} ${s.department || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [students, semester, search]);

  useEffect(() => {
    // Clear selection when switching semester or job so accidental cross-sem clicks don't linger
    setSelectedIds([]);
  }, [semester, selectedJobId]);

  const isRowSelectable = (student) => {
    if (student.is_banned || !student.is_active || student.job_apply_banned) return false;
    if (selectedJob && (student.applied_job_ids || []).includes(selectedJob.id)) return false;
    return true;
  };

  const toggleStudent = (studentId) => {
    setSelectedIds((prev) =>
      prev.includes(studentId) ? prev.filter((id) => id !== studentId) : [...prev, studentId]
    );
  };

  const selectAllReady = () => {
    const ids = semesterStudents.filter(isRowSelectable).map((s) => s.id);
    setSelectedIds(ids);
  };

  const selectAllEligible = () => {
    const ids = semesterStudents
      .filter((s) => isRowSelectable(s) && checkEligiblePreview(s, selectedJob).ok)
      .map((s) => s.id);
    setSelectedIds(ids);
  };

  const handleBulkApply = async () => {
    if (!selectedJob) {
      setError("Please select an open job first.");
      return;
    }
    if (selectedIds.length === 0) {
      setError("Select at least one student to bulk apply.");
      return;
    }
    setSubmitting(true);
    setError("");
    setReport(null);
    try {
      const payload = {
        student_ids: selectedIds,
        semester: semester !== "all" && semester !== "0" ? Number(semester) : null,
        skip_ineligible: skipIneligible,
      };
      const res = await api.bulkApplyJob(rolePrefix, selectedJob.id, payload);
      setReport(res);
      setSelectedIds([]);
      const refreshed = await api.getPlacementStudents(rolePrefix);
      setStudents(refreshed.students || []);
    } catch (err) {
      setError(err.message || "Bulk apply failed");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <div className="container"><div className="card">Loading bulk apply workspace...</div></div>;

  return (
    <div className="container">
      <div style={{ marginBottom: "1rem" }}>
        <Link to={`/${rolePrefix}/students`} className="btn btn-secondary btn-sm">
          <ArrowLeft size={14} /> Back to Students
        </Link>
      </div>

      <div className="page-header">
        <div>
          <h1 className="page-title">Semester-Wise Bulk Apply</h1>
          <p className="page-subtitle">
            Select an open job and a semester, then submit selected students&apos; profiles &amp; resumes at once.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {/* Step 1 & 2: Job + Semester Controls */}
      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <div className="grid grid-2">
          <div className="form-group">
            <label className="form-label">1. Target Open Job</label>
            <select
              className="select"
              value={selectedJobId}
              onChange={(e) => setSelectedJobId(e.target.value)}
            >
              {jobs.length === 0 ? (
                <option value="">No open jobs available</option>
              ) : (
                jobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.role} — {j.company_name} (Min CGPA {j.min_cgpa})
                  </option>
                ))
              )}
            </select>
          </div>

          <div className="form-group">
            <label className="form-label">2. Filter by Semester</label>
            <select className="select" value={semester} onChange={(e) => setSemester(e.target.value)}>
              {SEMESTER_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </select>
          </div>
        </div>

        {selectedJob && (
          <div
            style={{
              padding: "0.75rem 1rem",
              background: "var(--bg)",
              borderRadius: "10px",
              border: "1px solid var(--border)",
              fontSize: "0.86rem",
              display: "flex",
              justifyContent: "space-between",
              flexWrap: "wrap",
              gap: "0.75rem",
            }}
          >
            <div>
              <strong>{selectedJob.role}</strong> at <strong>{selectedJob.company_name}</strong> &bull;
              CGPA &ge; {selectedJob.min_cgpa} &bull; Exp &ge; {selectedJob.min_exp_years} yrs
              {selectedJob.allowed_grad_years?.length > 0 &&
                ` • Batches: ${selectedJob.allowed_grad_years.join(", ")}`}
            </div>
            <label style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem", cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={skipIneligible}
                onChange={(e) => setSkipIneligible(e.target.checked)}
              />
              <span>Skip ineligible students automatically</span>
            </label>
          </div>
        )}
      </div>

      {/* Bulk Apply Result Report */}
      {report && (
        <div className="card" style={{ marginBottom: "1.25rem", borderColor: "var(--success)" }}>
          <h3 style={{ marginTop: 0 }}>
            Bulk Apply Summary — {report.job_role} ({report.company_name})
          </h3>
          <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap", marginBottom: "0.9rem" }}>
            <span className="badge badge-blue">Targeted: {report.total_targeted}</span>
            <span className="badge badge-green">Applied: {report.applied_count}</span>
            <span className="badge badge-gray">Already Applied: {report.already_applied_count}</span>
            <span className="badge badge-amber">Skipped (Banned): {report.skipped_banned_count}</span>
            <span className="badge badge-red">Skipped (Ineligible): {report.skipped_ineligible_count}</span>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Student</th>
                  <th>USN / Sem</th>
                  <th>Outcome</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {(report.results || []).map((r) => (
                  <tr key={r.student_id}>
                    <td>{r.name}</td>
                    <td className="mono">{r.usn || "-"} (Sem {r.semester ?? "-"})</td>
                    <td>
                      <span
                        className={`badge ${
                          r.outcome === "applied"
                            ? "badge-green"
                            : r.outcome === "already_applied"
                            ? "badge-blue"
                            : "badge-amber"
                        }`}
                      >
                        {r.outcome}
                      </span>
                    </td>
                    <td style={{ fontSize: "0.84rem", color: "var(--text-muted)" }}>
                      {r.outcome === "applied"
                        ? r.eligible
                          ? "Eligible & submitted with resume"
                          : `Submitted (Flagged Ineligible: ${r.ineligible_reason})`
                        : r.reason || r.application_status || "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Selection Toolbar */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: "0.75rem",
          flexWrap: "wrap",
          marginBottom: "0.85rem",
        }}
      >
        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
          <input
            type="search"
            className="input"
            style={{ width: "240px" }}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search student, USN, dept..."
          />
          <button type="button" className="btn btn-secondary btn-sm" onClick={selectAllEligible}>
            <CheckSquare size={14} /> Select All Eligible
          </button>
          <button type="button" className="btn btn-secondary btn-sm" onClick={selectAllReady}>
            Select All Ready
          </button>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => setSelectedIds([])}>
            <Square size={14} /> Clear
          </button>
        </div>

        <button
          type="button"
          className="btn btn-primary"
          disabled={submitting || !selectedJob || selectedIds.length === 0}
          onClick={handleBulkApply}
        >
          <Send size={15} /> {submitting ? "Applying..." : `Bulk Apply (${selectedIds.length} Selected)`}
        </button>
      </div>

      {/* Students Table */}
      {semesterStudents.length === 0 ? (
        <div className="card">No students found in this semester.</div>
      ) : (
        <div className="card" style={{ padding: 0, overflow: "hidden" }}>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th style={{ width: "44px" }}>Pick</th>
                  <th>Student</th>
                  <th>USN / Sem / Dept</th>
                  <th>CGPA / Resume</th>
                  <th>Eligibility Preview</th>
                  <th>Availability</th>
                </tr>
              </thead>
              <tbody>
                {semesterStudents.map((s) => {
                  const selectable = isRowSelectable(s);
                  const alreadyApplied = selectedJob && (s.applied_job_ids || []).includes(selectedJob.id);
                  const elig = checkEligiblePreview(s, selectedJob);
                  const checked = selectedIds.includes(s.id);

                  return (
                    <tr
                      key={s.id}
                      style={{ opacity: selectable ? 1 : 0.65, cursor: selectable ? "pointer" : "default" }}
                      onClick={() => selectable && toggleStudent(s.id)}
                    >
                      <td onClick={(e) => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          disabled={!selectable}
                          checked={checked}
                          onChange={() => toggleStudent(s.id)}
                        />
                      </td>
                      <td>
                        <div style={{ fontWeight: 600 }}>{s.pii?.name || "Unnamed Student"}</div>
                        <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>{s.email}</div>
                      </td>
                      <td>
                        <span className="mono">{s.usn || "-"}</span> &bull; Sem {s.semester ?? "-"}
                        <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                          {s.department || s.college || "-"}
                        </div>
                      </td>
                      <td>
                        <strong>{s.cgpa ?? "-"}</strong> CGPA
                        <div>
                          {s.has_resume ? (
                            <span className="badge badge-green">Resume Ready</span>
                          ) : (
                            <span className="badge badge-amber">No Resume</span>
                          )}
                        </div>
                      </td>
                      <td>
                        {elig.ok ? (
                          <span className="badge badge-green">Eligible</span>
                        ) : (
                          <span className="badge badge-amber" title={elig.reason || ""}>
                            {elig.reason}
                          </span>
                        )}
                      </td>
                      <td>
                        {s.is_banned ? (
                          <span className="badge badge-red">Account Banned</span>
                        ) : !s.is_active ? (
                          <span className="badge badge-amber">Pending Activation</span>
                        ) : s.job_apply_banned ? (
                          <span className="badge badge-red">Job-Apply Banned</span>
                        ) : alreadyApplied ? (
                          <span className="badge badge-blue">Already Applied</span>
                        ) : (
                          <span className="badge badge-green">Ready</span>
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
    </div>
  );
}
