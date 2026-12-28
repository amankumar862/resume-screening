import React, { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { api } from "../../api/client";

export default function CompanyProfilePage() {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState(null);
  const [verified, setVerified] = useState(false);

  const [form, setForm] = useState({
    company_name: "",
    website_url: "",
    location: "",
    company_type: "startup",
    description: "",
    cp_name: "",
    cp_email: "",
    cp_phone: "",
    cp_designation: "",
  });

  useEffect(() => {
    api
      .getCompanyProfile()
      .then((data) => {
        setVerified(Boolean(data.verified));
        setForm({
          company_name: data.company_name || "",
          website_url: data.website_url || "",
          location: data.location || "",
          company_type: data.company_type || "startup",
          description: data.description || "",
          cp_name: data.contact_person?.name || "",
          cp_email: data.contact_person?.email || "",
          cp_phone: data.contact_person?.phone || "",
          cp_designation: data.contact_person?.designation || "",
        });
      })
      .catch((err) => setStatus({ type: "error", text: err.message }))
      .finally(() => setLoading(false));
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setStatus(null);
    try {
      const payload = {
        company_name: form.company_name,
        website_url: form.website_url || null,
        location: form.location || null,
        company_type: form.company_type || null,
        description: form.description || null,
        contact_person:
          form.cp_name && form.cp_email
            ? {
                name: form.cp_name,
                email: form.cp_email,
                phone: form.cp_phone || null,
                designation: form.cp_designation || null,
              }
            : null,
      };
      await api.updateCompanyProfile(payload);
      setStatus({ type: "success", text: "Company profile updated successfully." });
    } catch (err) {
      setStatus({ type: "error", text: err.message });
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="container"><div className="card">Loading company profile...</div></div>;

  return (
    <div className="container">
      <div className="page-header">
        <div>
          <h1 className="page-title">Company Profile</h1>
          <p className="page-subtitle">Organization details and recruiting contact.</p>
        </div>
        <span className={`badge ${verified ? "badge-green" : "badge-amber"}`}>
          {verified ? "Admin Verified" : "Pending Admin Verification"}
        </span>
      </div>

      {status && (
        <div className={`alert ${status.type === "error" ? "alert-error" : "alert-success"}`}>{status.text}</div>
      )}

      <form onSubmit={handleSubmit} className="grid grid-2">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Organization Details</h3>
          <div className="form-group">
            <label className="form-label">Company Name</label>
            <input className="input" required value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">Website URL</label>
            <input className="input" value={form.website_url} onChange={(e) => setForm({ ...form, website_url: e.target.value })} placeholder="https://company.com" />
          </div>
          <div className="grid grid-2">
            <div className="form-group">
              <label className="form-label">Location</label>
              <input className="input" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} placeholder="Bengaluru / Remote" />
            </div>
            <div className="form-group">
              <label className="form-label">Company Type</label>
              <select className="select" value={form.company_type} onChange={(e) => setForm({ ...form, company_type: e.target.value })}>
                <option value="startup">Startup</option>
                <option value="mnc">MNC</option>
                <option value="enterprise">Enterprise</option>
              </select>
            </div>
          </div>
          <div className="form-group">
            <label className="form-label">About Company</label>
            <textarea className="textarea" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>
        </div>

        <div className="card">
          <h3 style={{ marginTop: 0 }}>Contact Person Details</h3>
          <div className="form-group">
            <label className="form-label">Contact Name</label>
            <input className="input" value={form.cp_name} onChange={(e) => setForm({ ...form, cp_name: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">Contact Email</label>
            <input type="email" className="input" value={form.cp_email} onChange={(e) => setForm({ ...form, cp_email: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">Contact Phone</label>
            <input className="input" value={form.cp_phone} onChange={(e) => setForm({ ...form, cp_phone: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label">Designation</label>
            <input className="input" value={form.cp_designation} onChange={(e) => setForm({ ...form, cp_designation: e.target.value })} placeholder="Lead Campus Recruiter" />
          </div>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            <Save size={16} /> {saving ? "Saving..." : "Save Company Profile"}
          </button>
        </div>
      </form>
    </div>
  );
}
