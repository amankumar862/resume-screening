import React, { useEffect, useState } from "react";
import { GraduationCap } from "lucide-react";
import { api } from "../../api/client";
import FilterBar from "../../components/FilterBar";

export default function AdminFacultyPage() {
  const [faculty, setFaculty] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    api.getAdminFaculty({ search })
      .then((result) => {
        if (active) setFaculty(result.faculty || []);
      })
      .catch((requestError) => {
        if (active) setError(requestError.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [search]);

  return (
    <div className="container">
      <div className="page-header">
        <div>
          <h1 className="page-title">Faculty Accounts</h1>
          <p className="page-subtitle">Review registered faculty and their institutional roles.</p>
        </div>
      </div>
      <FilterBar search={search} onSearchChange={setSearch} searchPlaceholder="Search name, email, employee ID, or department..." />
      {error && <div className="alert alert-error">{error}</div>}
      {loading ? (
        <div className="card">Loading faculty accounts...</div>
      ) : faculty.length === 0 ? (
        <div className="card">No faculty accounts found.</div>
      ) : (
        <div className="card" style={{ padding: 0, overflow: "hidden" }}>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Faculty</th>
                  <th>Department / Designation</th>
                  <th>Employee ID</th>
                  <th>Account Status</th>
                </tr>
              </thead>
              <tbody>
                {faculty.map((member) => (
                  <tr key={member.id}>
                    <td>
                      <div style={{ fontWeight: 600 }}><GraduationCap size={14} /> {member.name || "Unnamed faculty"}</div>
                      <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>{member.email || "-"}</div>
                    </td>
                    <td>{member.department || "-"}<div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>{member.designation || "-"}</div></td>
                    <td className="mono">{member.employee_id || "-"}</td>
                    <td>
                      {member.is_banned ? (
                        <span className="badge badge-red">Banned</span>
                      ) : member.is_active ? (
                        <span className="badge badge-green">Active</span>
                      ) : (
                        <span className="badge badge-amber">Pending Activation</span>
                      )}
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
