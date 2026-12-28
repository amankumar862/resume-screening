import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { User, FileText } from "lucide-react";
import { api } from "../../api/client";
import FilterBar from "../../components/FilterBar";

export default function StudentsListPage() {
  const [students, setStudents] = useState([]);
  const [search, setSearch] = useState("");
  const [yearFilter, setYearFilter] = useState("");
  const [selectedProfile, setSelectedProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  useEffect(() => {
    api
      .getAdminStudents()
      .then((res) => setStudents(res.students || []))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const years = Array.from(new Set(students.map((s) => s.passout_year).filter(Boolean)))
    .sort()
    .map((y) => ({ value: String(y), label: `Batch ${y}` }));

  const filtered = students.filter((s) => {
    if (yearFilter && String(s.passout_year) !== yearFilter) return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      const hay = `${s.pii?.name || ""} ${s.email || ""} ${s.usn || ""} ${s.college || ""} ${(s.skills || []).join(" ")}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  return (
    <div className="container">
      <div className="page-header">
        <div>
          <h1 className="page-title">Students</h1>
          <p className="page-subtitle">Manage student profiles and application histories.</p>
        </div>
        <Link to="/admin/bulk-import" className="btn btn-primary">
          Bulk Import CSV / Excel
        </Link>
      </div>

      <FilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search name, USN, email, college, or skill..."
        selectValue={yearFilter}
        onSelectChange={setYearFilter}
        selectLabel="All Grad Years"
        selectOptions={years}
      />

      {error && <div className="alert alert-error">{error}</div>}

      {selectedProfile && (
        <div className="card" style={{ marginBottom: "1.25rem", borderColor: "var(--primary)" }}>
          <div className="card-header">
            <div>
              <h3 style={{ margin: 0 }}>{selectedProfile.pii?.name || selectedProfile.email}</h3>
              <div style={{ fontSize: "0.86rem", color: "var(--text-muted)" }}>
                USN: {selectedProfile.usn || "-"} &bull; {selectedProfile.college || "College N/A"} &bull;
                CGPA: {selectedProfile.cgpa ?? "N/A"} &bull; Batch: {selectedProfile.passout_year ?? "N/A"}
              </div>
            </div>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => setSelectedProfile(null)}>
              Close Profile
            </button>
          </div>
          <div style={{ fontSize: "0.88rem", marginBottom: "0.6rem" }}>
            <strong>Email:</strong> {selectedProfile.email} &bull; <strong>Phone:</strong> {selectedProfile.pii?.phone || "N/A"}{" "}
            {selectedProfile.pii?.github_url && (
              <>
                &bull; <strong>GitHub:</strong>{" "}
                <a href={selectedProfile.pii.github_url} target="_blank" rel="noreferrer">{selectedProfile.pii.github_url}</a>
              </>
            )}
          </div>
          <div className="chips">
            {(selectedProfile.skills || []).map((sk) => (
              <span key={sk} className="chip">{sk}</span>
            ))}
          </div>
        </div>
      )}

      {loading ? (
        <div className="card">Loading students...</div>
      ) : filtered.length === 0 ? (
        <div className="card">No students found.</div>
      ) : (
        <div className="card" style={{ padding: 0, overflow: "hidden" }}>
          <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Student</th>
                <th>USN &amp; College</th>
                <th>CGPA / Batch</th>
                <th>Applications</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((s) => (
                <tr
                  key={s.id}
                  style={{ cursor: "pointer" }}
                  onClick={() => navigate(`/admin/students/${s.id}/applications`)}
                >
                  <td>
                    <div style={{ fontWeight: 600 }}>{s.pii?.name || "Unnamed Student"}</div>
                    <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>{s.email}</div>
                  </td>
                  <td>
                    <div className="mono" style={{ fontSize: "0.84rem" }}>{s.usn || "-"}</div>
                    <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>{s.college || "-"}</div>
                  </td>
                  <td>
                    <strong>{s.cgpa ?? "-"}</strong> CGPA
                    <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
                      Batch {s.passout_year ?? "-"} &bull; {s.experience_years ?? 0}y exp
                    </div>
                  </td>
                  <td>
                    <span className="badge badge-blue">{s.application_count} Applied</span>{" "}
                    <span className="badge badge-green">{s.eligible_count} Eligible</span>
                  </td>
                  <td onClick={(e) => e.stopPropagation()}>
                    <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap" }}>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => setSelectedProfile(s)}
                      >
                        <User size={13} /> View Profile
                      </button>
                      <Link
                        to={`/admin/students/${s.id}/applications`}
                        className="btn btn-primary btn-sm"
                      >
                        <FileText size={13} /> View Applications
                      </Link>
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
