import React, { useEffect, useState } from "react";
import { api } from "../../api/client";

const PROFILE_FIELDS = [
  ["name", "Full Name"],
  ["employee_id", "Employee ID"],
  ["college", "Institution"],
  ["department", "Department"],
  ["designation", "Designation"],
  ["phone", "Phone"],
];

export default function FacultyProfilePage() {
  const [profile, setProfile] = useState(null);
  const [form, setForm] = useState({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState(null);

  const loadProfile = async () => {
    setLoading(true);
    setMessage(null);
    try {
      const result = await api.getFacultyProfile();
      const data = result.profile || result.faculty || result;
      setProfile(data);
      setForm(Object.fromEntries(PROFILE_FIELDS.map(([key]) => [key, data[key] || ""])));
    } catch (error) {
      setMessage({ type: "error", text: error.message });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProfile();
  }, []);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setMessage(null);
    try {
      const result = await api.updateFacultyProfile(form);
      const data = result.profile || result.faculty || result;
      setProfile(data);
      setForm(Object.fromEntries(PROFILE_FIELDS.map(([key]) => [key, data[key] || ""])));
      setMessage({ type: "success", text: "Faculty profile updated." });
    } catch (error) {
      setMessage({ type: "error", text: error.message });
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="container"><div className="card">Loading faculty profile...</div></div>;
  if (!profile) {
    return (
      <div className="container">
        <div className="alert alert-error">{message?.text || "Faculty profile could not be loaded."}</div>
      </div>
    );
  }

  return (
    <div className="container" style={{ maxWidth: "760px" }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">Faculty Profile</h1>
          <p className="page-subtitle">Maintain your institutional contact and department details.</p>
        </div>
      </div>

      {message && (
        <div className={`alert ${message.type === "error" ? "alert-error" : "alert-success"}`}>
          {message.text}
        </div>
      )}

      <form className="card" onSubmit={handleSubmit}>
        <div className="form-group">
          <label className="form-label">Account Email</label>
          <input className="input" value={profile.email || ""} readOnly />
        </div>
        <div className="grid grid-2">
          {PROFILE_FIELDS.map(([key, label]) => (
            <div className="form-group" key={key}>
              <label className="form-label" htmlFor={`faculty-${key}`}>{label}</label>
              <input
                id={`faculty-${key}`}
                className="input"
                value={form[key] || ""}
                onChange={(event) => setForm((current) => ({ ...current, [key]: event.target.value }))}
              />
            </div>
          ))}
        </div>
        <button className="btn btn-primary" type="submit" disabled={saving}>
          {saving ? "Saving..." : "Save Profile"}
        </button>
      </form>
    </div>
  );
}
