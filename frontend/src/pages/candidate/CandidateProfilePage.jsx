import React, { useEffect, useState } from "react";
import { UploadCloud, Lock, Github, Save } from "lucide-react";
import { api } from "../../api/client";

export default function CandidateProfilePage() {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [status, setStatus] = useState(null);
  const [lastUploadInfo, setLastUploadInfo] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [jobBanInfo, setJobBanInfo] = useState({ banned: false, reason: "" });

  const [form, setForm] = useState({
    name: "",
    phone: "",
    email: "",
    github_url: "",
    linkedin_url: "",
    usn: "",
    college: "",
    department: "",
    semester: "",
    cgpa: "",
    passout_year: "",
    experience_years: "0",
    skills: "",
    programming_languages: "",
    achievements: "",
    resume_summary: "",
  });

  const hydrate = (data) => {
    const pii = data.pii || {};
    setDocuments(data.documents || []);
    setJobBanInfo({
      banned: Boolean(data.job_apply_banned),
      reason: data.job_ban_reason || "",
    });
    setForm({
      name: pii.name || "",
      phone: pii.phone || "",
      email: pii.email || "",
      github_url: pii.github_url || "",
      linkedin_url: pii.linkedin_url || "",
      usn: data.usn || "",
      college: data.college || "",
      department: data.department || "",
      semester: data.semester ?? "",
      cgpa: data.cgpa ?? "",
      passout_year: data.passout_year ?? "",
      experience_years: data.experience_years ?? 0,
      skills: (data.skills || []).join(", "),
      programming_languages: (data.programming_languages || []).join(", "),
      achievements: (data.achievements || []).join("\n"),
      resume_summary: data.resume_summary || "",
    });
  };

  useEffect(() => {
    api
      .getCandidateProfile()
      .then(hydrate)
      .catch((err) => setStatus({ type: "error", text: err.message }))
      .finally(() => setLoading(false));
  }, []);

  const handleResumeUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setStatus(null);
    try {
      const res = await api.uploadResume(file);
      hydrate({ ...res.profile, pii: res.pii, documents: [...documents, res.document] });
      setLastUploadInfo(res);
      setStatus({
        type: "success",
        text: `Resume parsed (${res.parse_provider}) with PII redacted before AI processing. Profile autofilled!`,
      });
    } catch (err) {
      setStatus({ type: "error", text: err.message });
    } finally {
      setUploading(false);
    }
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setStatus(null);
    try {
      const payload = {
        name: form.name || null,
        phone: form.phone || null,
        email: form.email || null,
        github_url: form.github_url || null,
        linkedin_url: form.linkedin_url || null,
        usn: form.usn || null,
        college: form.college || null,
        department: form.department || null,
        semester: form.semester === "" ? null : Number(form.semester),
        cgpa: form.cgpa === "" ? null : Number(form.cgpa),
        passout_year: form.passout_year === "" ? null : Number(form.passout_year),
        experience_years: form.experience_years === "" ? 0 : Number(form.experience_years),
        skills: form.skills.split(",").map((s) => s.trim()).filter(Boolean),
        programming_languages: form.programming_languages.split(",").map((s) => s.trim()).filter(Boolean),
        achievements: form.achievements.split("\n").map((s) => s.trim()).filter(Boolean),
        resume_summary: form.resume_summary || null,
      };
      const updated = await api.updateCandidateProfile(payload);
      hydrate({ ...updated, documents });
      setStatus({ type: "success", text: "Candidate profile and PII vault saved." });
    } catch (err) {
      setStatus({ type: "error", text: err.message });
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="container"><div className="card">Loading profile...</div></div>;

  return (
    <div className="container">
      <div className="page-header">
        <div>
          <h1 className="page-title">My Profile &amp; Resume</h1>
          <p className="page-subtitle">Upload a resume to autofill your profile.</p>
        </div>
      </div>

      {jobBanInfo.banned && (
        <div className="alert alert-error">
          <strong>Restricted from Applying to Jobs:</strong>{" "}
          {jobBanInfo.reason || "Your faculty or placement administrator has banned you from applying to jobs."}
        </div>
      )}

      {status && (
        <div className={`alert ${status.type === "error" ? "alert-error" : "alert-success"}`}>
          {status.text}
        </div>
      )}

      <div className="card" style={{ marginBottom: "1.25rem" }}>
        <div className="card-header" style={{ marginBottom: "0.5rem" }}>
          <div>
            <h3 style={{ margin: 0, display: "flex", alignItems: "center", gap: "0.45rem" }}>
              <UploadCloud size={18} /> Upload Resume
            </h3>
            <p style={{ margin: "0.25rem 0 0", fontSize: "0.85rem", color: "var(--text-muted)" }}>
              PDF, DOCX, or TXT supported.
            </p>
          </div>
          <label className="btn btn-primary">
            {uploading ? "Processing Pipeline..." : "Choose Resume File"}
            <input
              type="file"
              accept=".pdf,.docx,.txt"
              style={{ display: "none" }}
              disabled={uploading}
              onChange={handleResumeUpload}
            />
          </label>
        </div>

        {lastUploadInfo && (
          <div className="alert alert-info" style={{ marginTop: "0.75rem", marginBottom: 0 }}>
            <strong>GitHub Verification ({lastUploadInfo.github_facts?.selection_mode || "none"}):</strong>{" "}
            {lastUploadInfo.github_facts?.verified_repo_count || 0} repo(s) verified. Languages:{" "}
            {(lastUploadInfo.github_facts?.languages || []).join(", ") || "None detected"}.
          </div>
        )}
      </div>

      <form onSubmit={handleSave} className="grid grid-2">
        <div className="card">
          <h3 style={{ marginTop: 0, display: "flex", alignItems: "center", gap: "0.4rem" }}>
            <Lock size={16} color="var(--privacy)" /> Personal &amp; Contact Details
          </h3>

          <div className="form-group">
            <label className="form-label">Full Name</label>
            <input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">Contact Email</label>
            <input className="input" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">Phone Number</label>
            <input className="input" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label" style={{ display: "flex", alignItems: "center", gap: "0.3rem" }}>
              <Github size={14} /> GitHub URL
            </label>
            <input
              className="input"
              placeholder="https://github.com/username"
              value={form.github_url}
              onChange={(e) => setForm({ ...form, github_url: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">LinkedIn URL</label>
            <input
              className="input"
              placeholder="https://linkedin.com/in/username"
              value={form.linkedin_url}
              onChange={(e) => setForm({ ...form, linkedin_url: e.target.value })}
            />
          </div>
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0 }}>Academic &amp; Skills</h3>

          <div className="grid grid-2">
            <div className="form-group">
              <label className="form-label">USN / Roll No.</label>
              <input className="input" value={form.usn} onChange={(e) => setForm({ ...form, usn: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label">CGPA (0 - 10)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                max="10"
                className="input"
                value={form.cgpa}
                onChange={(e) => setForm({ ...form, cgpa: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Passout Year</label>
              <input
                type="number"
                className="input"
                value={form.passout_year}
                onChange={(e) => setForm({ ...form, passout_year: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Experience (Years)</label>
              <input
                type="number"
                step="0.1"
                min="0"
                className="input"
                value={form.experience_years}
                onChange={(e) => setForm({ ...form, experience_years: e.target.value })}
              />
            </div>
          </div>

          <div className="grid grid-2">
            <div className="form-group">
              <label className="form-label">College / University</label>
              <input className="input" value={form.college} onChange={(e) => setForm({ ...form, college: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label">Department</label>
              <input className="input" placeholder="CSE" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} />
            </div>
          </div>
          <div className="form-group">
            <label className="form-label">Current Semester</label>
            <select
              className="select"
              value={form.semester}
              onChange={(e) => setForm({ ...form, semester: e.target.value })}
            >
              <option value="">Select Semester</option>
              {[1, 2, 3, 4, 5, 6, 7, 8].map((s) => (
                <option key={s} value={s}>Semester {s}</option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Programming Languages (comma-separated)</label>
            <input
              className="input"
              value={form.programming_languages}
              onChange={(e) => setForm({ ...form, programming_languages: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Technical Skills (comma-separated)</label>
            <input className="input" value={form.skills} onChange={(e) => setForm({ ...form, skills: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">Achievements (one per line)</label>
            <textarea
              className="textarea"
              style={{ minHeight: "75px" }}
              value={form.achievements}
              onChange={(e) => setForm({ ...form, achievements: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Sanitized Resume Summary</label>
            <textarea
              className="textarea"
              value={form.resume_summary}
              onChange={(e) => setForm({ ...form, resume_summary: e.target.value })}
            />
          </div>

          <button type="submit" className="btn btn-primary" disabled={saving}>
            <Save size={16} /> {saving ? "Saving..." : "Save Profile"}
          </button>
        </div>
      </form>
    </div>
  );
}
