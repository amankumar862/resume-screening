import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus } from "lucide-react";
import { api } from "../../api/client";

export default function NewJobPage() {
  const navigate = useNavigate();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    role: "",
    requirement: "",
    target_skills: "",
    min_cgpa: "7.0",
    allowed_grad_years: "2026",
    min_exp_years: "0",
    location: "",
    ctc: "",
    valid_till: "",
  });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const payload = {
        role: form.role,
        requirement: form.requirement,
        target_skills: form.target_skills.split(",").map((s) => s.trim()).filter(Boolean),
        min_cgpa: Number(form.min_cgpa || 0),
        allowed_grad_years: form.allowed_grad_years
          .split(",")
          .map((y) => Number(y.trim()))
          .filter((y) => !Number.isNaN(y) && y > 1990),
        min_exp_years: Number(form.min_exp_years || 0),
        location: form.location || null,
        ctc: form.ctc || null,
        valid_till: form.valid_till ? new Date(form.valid_till).toISOString() : null,
      };
      const res = await api.createCompanyJob(payload);
      navigate(`/company/jobs/${res.job.id}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container" style={{ maxWidth: "760px" }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">Post New Job</h1>
          <p className="page-subtitle">
            Set role requirements, skills, and eligibility cutoffs.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <form onSubmit={handleSubmit} className="card">
        <div className="form-group">
          <label className="form-label">Role Title</label>
          <input
            className="input"
            required
            value={form.role}
            onChange={(e) => setForm({ ...form, role: e.target.value })}
            placeholder="Backend Engineer (Python / FastAPI)"
          />
        </div>

        <div className="form-group">
          <label className="form-label">Job Description &amp; Requirements</label>
          <textarea
            className="textarea"
            required
            minLength={10}
            value={form.requirement}
            onChange={(e) => setForm({ ...form, requirement: e.target.value })}
            placeholder="Describe responsibilities, tech stack, and expectations..."
          />
        </div>

        <div className="form-group">
          <label className="form-label">Target Skills (comma-separated, used for BM25 &amp; Skill Match Audit)</label>
          <input
            className="input"
            value={form.target_skills}
            onChange={(e) => setForm({ ...form, target_skills: e.target.value })}
            placeholder="Python, FastAPI, PostgreSQL, Docker, React"
          />
        </div>

        <div className="grid grid-3">
          <div className="form-group">
            <label className="form-label">Min CGPA Cutoff</label>
            <input
              type="number"
              step="0.01"
              min="0"
              max="10"
              className="input"
              value={form.min_cgpa}
              onChange={(e) => setForm({ ...form, min_cgpa: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label className="form-label">Allowed Grad Years</label>
            <input
              className="input"
              value={form.allowed_grad_years}
              onChange={(e) => setForm({ ...form, allowed_grad_years: e.target.value })}
              placeholder="2025, 2026"
            />
          </div>
          <div className="form-group">
            <label className="form-label">Min Experience (Yrs)</label>
            <input
              type="number"
              step="0.1"
              min="0"
              className="input"
              value={form.min_exp_years}
              onChange={(e) => setForm({ ...form, min_exp_years: e.target.value })}
            />
          </div>
        </div>

        <div className="grid grid-3">
          <div className="form-group">
            <label className="form-label">Location</label>
            <input className="input" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} placeholder="Bengaluru" />
          </div>
          <div className="form-group">
            <label className="form-label">CTC / Stipend</label>
            <input className="input" value={form.ctc} onChange={(e) => setForm({ ...form, ctc: e.target.value })} placeholder="14 LPA" />
          </div>
          <div className="form-group">
            <label className="form-label">Application Deadline</label>
            <input type="datetime-local" className="input" value={form.valid_till} onChange={(e) => setForm({ ...form, valid_till: e.target.value })} />
          </div>
        </div>

        <button type="submit" className="btn btn-primary" disabled={submitting}>
          <Plus size={16} /> {submitting ? "Publishing..." : "Publish Job Posting"}
        </button>
      </form>
    </div>
  );
}
