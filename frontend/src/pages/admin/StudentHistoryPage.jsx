import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { api } from "../../api/client";
import ScoreBreakdownCard from "../../components/ScoreBreakdownCard";

export default function StudentHistoryPage() {
  const { studentId } = useParams();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .getAdminStudentHistory(studentId)
      .then(setData)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [studentId]);

  if (loading) return <div className="container"><div className="card">Loading student history...</div></div>;
  if (error) return <div className="container"><div className="alert alert-error">{error}</div></div>;
  if (!data) return null;

  const { student, applications } = data;
  const pii = student.pii || {};

  return (
    <div className="container">
      <div style={{ marginBottom: "1rem" }}>
        <Link to="/admin/students" className="btn btn-secondary btn-sm">
          <ArrowLeft size={14} /> Back to Students
        </Link>
      </div>

      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <div className="card-header" style={{ marginBottom: "0.5rem" }}>
          <div>
            <h1 className="page-title">{pii.name || student.email}</h1>
            <p className="page-subtitle">
              USN: {student.usn || "-"} &bull; {student.college || "College N/A"} &bull; CGPA:{" "}
              <strong>{student.cgpa ?? "N/A"}</strong> &bull; Batch: <strong>{student.passout_year ?? "N/A"}</strong>
            </p>
          </div>
          <span className={`badge ${student.is_active ? "badge-green" : "badge-amber"}`}>
            {student.is_active ? "Active Account" : "Pending Invite"}
          </span>
        </div>

        <div className="chips">
          {(student.programming_languages || []).map((l) => (
            <span key={l} className="badge badge-blue">{l}</span>
          ))}
          {(student.skills || []).map((s) => (
            <span key={s} className="chip">{s}</span>
          ))}
        </div>
      </div>

      <h2 style={{ marginBottom: "0.75rem" }}>Application History ({applications.length})</h2>
      {applications.length === 0 ? (
        <div className="card">This student has not applied to any jobs yet.</div>
      ) : (
        <div className="grid" style={{ gap: "1rem" }}>
          {applications.map((app) => (
            <div key={app.id} className="card">
              <div className="card-header" style={{ marginBottom: "0.4rem" }}>
                <div>
                  <h3 style={{ margin: 0 }}>{app.job?.role || `Job #${app.job_id}`}</h3>
                  <div style={{ fontSize: "0.86rem", color: "var(--text-muted)" }}>
                    {app.job?.company_name} &bull; Applied {new Date(app.applied_on).toLocaleDateString()}
                  </div>
                </div>
                <span className="badge badge-blue" style={{ textTransform: "capitalize" }}>{app.status}</span>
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
