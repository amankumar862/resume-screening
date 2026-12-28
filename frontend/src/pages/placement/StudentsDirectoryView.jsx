import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Ban, CheckCircle2, FileText, Send, ShieldAlert, Trash2, Upload, UserCheck } from "lucide-react";
import { api } from "../../api/client";
import FilterBar from "../../components/FilterBar";

const SEMESTER_TABS = [
  { key: "all", label: "All Semesters" },
  { key: "1", label: "Sem 1" },
  { key: "2", label: "Sem 2" },
  { key: "3", label: "Sem 3" },
  { key: "4", label: "Sem 4" },
  { key: "5", label: "Sem 5" },
  { key: "6", label: "Sem 6" },
  { key: "7", label: "Sem 7" },
  { key: "8", label: "Sem 8" },
  { key: "0", label: "Unassigned" },
];

export default function StudentsDirectoryView({ portalRole = "faculty" }) {
  const isAdmin = portalRole === "admin";
  const rolePrefix = isAdmin ? "admin" : "faculty";
  const navigate = useNavigate();

  const [students, setStudents] = useState([]);
  const [search, setSearch] = useState("");
  const [semesterFilter, setSemesterFilter] = useState("all");
  const [yearFilter, setYearFilter] = useState("");
  const [banFilter, setBanFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState(null);

  const loadStudents = () => {
    setLoading(true);
    api
      .getPlacementStudents(rolePrefix)
      .then((res) => setStudents(res.students || []))
      .catch((err) => setMessage({ type: "error", text: err.message }))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadStudents();
  }, [rolePrefix]);

  const years = Array.from(new Set(students.map((s) => s.passout_year).filter(Boolean)))
    .sort()
    .map((y) => ({ value: String(y), label: `Batch ${y}` }));

  const filtered = students.filter((s) => {
    if (semesterFilter === "0" && s.semester !== null && s.semester !== undefined) return false;
    if (semesterFilter !== "all" && semesterFilter !== "0" && String(s.semester || "") !== semesterFilter) {
      return false;
    }
    if (yearFilter && String(s.passout_year) !== yearFilter) return false;
    if (banFilter === "job_banned" && !s.job_apply_banned) return false;
    if (banFilter === "account_banned" && !s.is_banned) return false;
    if (banFilter === "allowed" && (s.job_apply_banned || s.is_banned)) return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      const hay = `${s.pii?.name || ""} ${s.email || ""} ${s.usn || ""} ${s.college || ""} ${s.department || ""} ${(s.skills || []).join(" ")}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const getDetailPath = (studentId) =>
    isAdmin ? `/admin/students/${studentId}/applications` : `/faculty/students/${studentId}`;

  const handleToggleJobBan = async (e, student) => {
    e.stopPropagation();
    const nextBanned = !student.job_apply_banned;
    let reason = null;
    if (nextBanned) {
      const input = window.prompt(
        `Reason for banning ${student.pii?.name || student.email} from applying to jobs (optional):`,
        "Placement policy restriction"
      );
      if (input === null) return;
      reason = input;
    }
    setMessage(null);
    try {
      await api.toggleStudentJobBan(rolePrefix, student.id, nextBanned, reason);
      setMessage({
        type: "success",
        text: nextBanned
          ? `${student.pii?.name || student.email} is now banned from applying for jobs.`
          : `${student.pii?.name || student.email} can now apply for jobs again.`,
      });
      loadStudents();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    }
  };

  const handleSemesterChange = async (e, student, semVal) => {
    e.stopPropagation();
    const semester = semVal ? Number(semVal) : null;
    if (!semester) return;
    try {
      await api.updateStudentSemester(rolePrefix, student.id, { semester });
      setStudents((prev) =>
        prev.map((item) => (item.id === student.id ? { ...item, semester } : item))
      );
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    }
  };

  const handleToggleAccountBan = async (e, student) => {
    e.stopPropagation();
    const nextBanned = !student.is_banned;
    let reason = null;
    if (nextBanned) {
      const input = window.prompt(
        `Reason for banning account ${student.email}:`,
        "Suspended by administrator"
      );
      if (input === null) return;
      reason = input;
    }
    try {
      await api.banUserAdmin(student.user_id, nextBanned, reason);
      setMessage({
        type: "success",
        text: nextBanned ? `Account ${student.email} banned.` : `Account ${student.email} unbanned.`,
      });
      loadStudents();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    }
  };

  const handleDeleteAccount = async (e, student) => {
    e.stopPropagation();
    if (
      !window.confirm(
        `Permanently delete student account "${student.pii?.name || student.email}" and all their resumes & applications?`
      )
    ) {
      return;
    }
    try {
      await api.deleteUserAdmin(student.user_id);
      setMessage({ type: "success", text: `Deleted student account ${student.email}.` });
      loadStudents();
    } catch (err) {
      setMessage({ type: "error", text: err.message });
    }
  };

  return (
    <div className="container">
      <div className="page-header">
        <div>
          <h1 className="page-title">Students — Semester Directory</h1>
          <p className="page-subtitle">
            View students semester-wise, inspect profiles &amp; resumes, track hiring status, and manage job-apply bans.
          </p>
        </div>
        <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
          <Link to={`/${rolePrefix}/bulk-apply`} className="btn btn-primary">
            <Send size={15} /> Bulk Apply by Semester
          </Link>
          {isAdmin && (
            <Link to="/admin/bulk-import" className="btn btn-secondary">
              <Upload size={15} /> Bulk Import CSV / Excel
            </Link>
          )}
        </div>
      </div>

      {/* Semester Pill Selector */}
      <div className="pill-tabs">
        {SEMESTER_TABS.map((tab) => (
          <button
            key={tab.key}
            type="button"
            className={`pill-tab ${semesterFilter === tab.key ? "active" : ""}`}
            onClick={() => setSemesterFilter(tab.key)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <FilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search name, USN, email, department, or skill..."
        selectValue={yearFilter}
        onSelectChange={setYearFilter}
        selectLabel="All Grad Years"
        selectOptions={years}
      >
        <select
          className="select"
          style={{ maxWidth: "200px" }}
          value={banFilter}
          onChange={(e) => setBanFilter(e.target.value)}
        >
          <option value="">All Statuses</option>
          <option value="allowed">Allowed to Apply</option>
          <option value="job_banned">Banned from Jobs</option>
          {isAdmin && <option value="account_banned">Account Banned</option>}
        </select>
      </FilterBar>

      {message && (
        <div className={`alert ${message.type === "error" ? "alert-error" : "alert-success"}`}>
          {message.text}
        </div>
      )}

      {loading ? (
        <div className="card">Loading students...</div>
      ) : filtered.length === 0 ? (
        <div className="card">No students found for the current filters.</div>
      ) : (
        <div className="card" style={{ padding: 0, overflow: "hidden" }}>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Student</th>
                  <th>USN / Dept / Sem</th>
                  <th>CGPA &amp; Resume</th>
                  <th>Placement Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((s) => (
                  <tr
                    key={s.id}
                    className="clickable-row"
                    onClick={() => navigate(getDetailPath(s.id))}
                  >
                    <td>
                      <div style={{ display: "flex", alignItems: "center", gap: "0.45rem", flexWrap: "wrap" }}>
                        <span style={{ fontWeight: 600 }}>{s.pii?.name || "Unnamed Student"}</span>
                        {s.is_banned && <span className="badge badge-red">Account Banned</span>}
                        {s.job_apply_banned && <span className="badge badge-amber">Job-Apply Banned</span>}
                      </div>
                      <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>{s.email}</div>
                    </td>

                    <td onClick={(e) => e.stopPropagation()}>
                      <div className="mono" style={{ fontSize: "0.84rem" }}>{s.usn || "-"}</div>
                      <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", marginTop: "0.25rem" }}>
                        <span style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                          {s.department || s.college || "-"}
                        </span>
                        <select
                          className="select"
                          style={{ width: "auto", padding: "0.18rem 0.45rem", fontSize: "0.78rem" }}
                          value={s.semester || ""}
                          onChange={(e) => handleSemesterChange(e, s, e.target.value)}
                          title="Assign Semester"
                        >
                          <option value="">Sem -</option>
                          {[1, 2, 3, 4, 5, 6, 7, 8].map((sem) => (
                            <option key={sem} value={sem}>Sem {sem}</option>
                          ))}
                        </select>
                      </div>
                    </td>

                    <td>
                      <div>
                        <strong>{s.cgpa ?? "-"}</strong> CGPA &bull; Batch {s.passout_year ?? "-"}
                      </div>
                      <div style={{ marginTop: "0.2rem" }}>
                        {s.has_resume ? (
                          <span className="badge badge-green">Resume ({s.document_count})</span>
                        ) : (
                          <span className="badge badge-gray">No Resume</span>
                        )}
                      </div>
                    </td>

                    <td>
                      <div style={{ display: "flex", gap: "0.3rem", flexWrap: "wrap" }}>
                        {s.hired_count > 0 && (
                          <span className="badge badge-green">{s.hired_count} Hired</span>
                        )}
                        {s.in_progress_count > 0 && (
                          <span className="badge badge-blue">{s.in_progress_count} In Progress</span>
                        )}
                        {s.rejected_count > 0 && (
                          <span className="badge badge-red">{s.rejected_count} Rejected</span>
                        )}
                        {s.application_count === 0 && (
                          <span className="badge badge-gray">Not Applied</span>
                        )}
                      </div>
                    </td>

                    <td onClick={(e) => e.stopPropagation()}>
                      <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
                        <Link to={getDetailPath(s.id)} className="btn btn-primary btn-sm">
                          <FileText size={13} /> Profile &amp; Resume
                        </Link>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={(e) => handleToggleJobBan(e, s)}
                          title={s.job_apply_banned ? "Allow student to apply for jobs" : "Ban student from applying for jobs"}
                        >
                          {s.job_apply_banned ? <CheckCircle2 size={13} /> : <Ban size={13} />}
                          {s.job_apply_banned ? "Unban Jobs" : "Ban Jobs"}
                        </button>
                        {isAdmin && (
                          <>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={(e) => handleToggleAccountBan(e, s)}
                            >
                              {s.is_banned ? <UserCheck size={13} /> : <ShieldAlert size={13} />}
                              {s.is_banned ? "Unban Acct" : "Ban Acct"}
                            </button>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              style={{ color: "var(--danger)" }}
                              onClick={(e) => handleDeleteAccount(e, s)}
                            >
                              <Trash2 size={13} /> Delete
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
