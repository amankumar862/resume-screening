import React, { useEffect, useState } from "react";
import { UploadCloud } from "lucide-react";
import { api } from "../../api/client";

export default function BulkImportPage() {
  const [uploading, setUploading] = useState(false);
  const [report, setReport] = useState(null);
  const [history, setHistory] = useState([]);
  const [error, setError] = useState("");

  const loadHistory = () => {
    api
      .getBulkImports()
      .then((res) => setHistory(res.imports || []))
      .catch(() => {});
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError("");
    try {
      const res = await api.bulkImportCandidates(file);
      setReport(res);
      loadHistory();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="container">
      <div className="page-header">
        <div>
          <h1 className="page-title">Bulk Student Import</h1>
          <p className="page-subtitle">Import student rosters from CSV or Excel files.</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <div className="card-header" style={{ marginBottom: "0.5rem" }}>
          <div>
            <h3 style={{ margin: 0, display: "flex", alignItems: "center", gap: "0.45rem" }}>
              <UploadCloud size={18} /> Upload Student Roster (.csv / .xlsx)
            </h3>
            <p style={{ margin: "0.35rem 0 0", fontSize: "0.85rem", color: "var(--text-muted)" }}>
              Supported columns: <code>email</code> (required), <code>name</code>, <code>usn</code>,{" "}
              <code>college</code>, <code>department</code>, <code>semester</code>, <code>cgpa</code>, <code>passout_year</code>, <code>experience_years</code>,{" "}
              <code>skills</code>, <code>phone</code>, <code>github_url</code>, <code>password</code> (optional).
            </p>
          </div>
          <label className="btn btn-primary">
            {uploading ? "Importing..." : "Select CSV / Excel"}
            <input
              type="file"
              accept=".csv,.xlsx,.xls"
              style={{ display: "none" }}
              disabled={uploading}
              onChange={handleFileUpload}
            />
          </label>
        </div>
      </div>

      {report && (
        <div className="card" style={{ marginBottom: "1.25rem" }}>
          <h3 style={{ marginTop: 0 }}>Latest Import Report: {report.file_name}</h3>
          <div style={{ display: "flex", gap: "1rem", marginBottom: "1rem", flexWrap: "wrap" }}>
            <span className="badge badge-blue">Total Rows: {report.total_rows}</span>
            <span className="badge badge-green">Created: {report.created_count}</span>
            <span className="badge badge-red">Failed: {report.failed_rows}</span>
          </div>

          {report.invites?.length > 0 && (
            <div className="table-wrap" style={{ marginBottom: "1rem" }}>
              <table>
                <thead>
                  <tr>
                    <th>Email</th>
                    <th>USN</th>
                    <th>Status</th>
                    <th>Activation Invite Token</th>
                  </tr>
                </thead>
                <tbody>
                  {report.invites.map((inv) => (
                    <tr key={inv.user_id}>
                      <td>{inv.email}</td>
                      <td className="mono">{inv.usn || "-"}</td>
                      <td>
                        <span className={`badge ${inv.is_active ? "badge-green" : "badge-amber"}`}>
                          {inv.is_active ? "Active" : "Pending Activation"}
                        </span>
                      </td>
                      <td className="mono">{inv.activation_token || "Password set via import"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {report.errors?.length > 0 && (
            <div className="alert alert-error" style={{ marginBottom: 0 }}>
              <strong>Row Errors:</strong>
              <ul style={{ margin: "0.4rem 0 0", paddingLeft: "1.2rem" }}>
                {report.errors.map((err, i) => (
                  <li key={i}>
                    Row {err.row} ({err.email || "no email"}): {err.error}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Past Bulk Imports</h3>
        {history.length === 0 ? (
          <p style={{ color: "var(--text-muted)", margin: 0 }}>No bulk imports recorded yet.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>File</th>
                  <th>Total</th>
                  <th>Created</th>
                  <th>Failed</th>
                  <th>Date</th>
                </tr>
              </thead>
              <tbody>
                {history.map((h) => (
                  <tr key={h.id}>
                    <td>{h.file_name}</td>
                    <td>{h.total_rows}</td>
                    <td>{h.created_count}</td>
                    <td>{h.failed_rows}</td>
                    <td>{new Date(h.created_on).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
