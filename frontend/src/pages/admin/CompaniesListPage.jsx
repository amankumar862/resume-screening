import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Building2, Briefcase, CheckCircle2 } from "lucide-react";
import { api } from "../../api/client";
import FilterBar from "../../components/FilterBar";

export default function CompaniesListPage() {
  const [companies, setCompanies] = useState([]);
  const [search, setSearch] = useState("");
  const [selectedCompany, setSelectedCompany] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  const loadCompanies = () => {
    setLoading(true);
    api
      .getAdminCompanies()
      .then((res) => setCompanies(res.companies || []))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadCompanies();
  }, []);

  const handleToggleVerify = async (e, company) => {
    e.stopPropagation();
    try {
      await api.verifyCompany(company.id, !company.verified);
      loadCompanies();
    } catch (err) {
      setError(err.message);
    }
  };

  const filtered = companies.filter((c) => {
    if (!search.trim()) return true;
    const q = search.toLowerCase();
    return `${c.company_name} ${c.location || ""} ${c.company_type || ""}`.toLowerCase().includes(q);
  });

  return (
    <div className="container">
      <div className="page-header">
        <div>
          <h1 className="page-title">Companies</h1>
          <p className="page-subtitle">Review registered companies and their job postings.</p>
        </div>
      </div>

      <FilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search company name, location, or type..."
      />

      {error && <div className="alert alert-error">{error}</div>}

      {selectedCompany && (
        <div className="card" style={{ marginBottom: "1.25rem", borderColor: "var(--primary)" }}>
          <div className="card-header">
            <div>
              <h3 style={{ margin: 0 }}>{selectedCompany.company_name}</h3>
              <div style={{ fontSize: "0.86rem", color: "var(--text-muted)" }}>
                {selectedCompany.location || "Location N/A"} &bull; {selectedCompany.company_type || "Unspecified"} &bull;{" "}
                {selectedCompany.website_url || "No website"}
              </div>
            </div>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => setSelectedCompany(null)}>
              Close Profile
            </button>
          </div>
          {selectedCompany.description && <p style={{ marginTop: 0 }}>{selectedCompany.description}</p>}
          {selectedCompany.contact_person && (
            <div style={{ fontSize: "0.88rem", color: "var(--text-muted)" }}>
              <strong>Contact Person:</strong> {selectedCompany.contact_person.name} ({selectedCompany.contact_person.designation || "Recruiter"}) &bull;{" "}
              {selectedCompany.contact_person.email}
            </div>
          )}
        </div>
      )}

      {loading ? (
        <div className="card">Loading companies...</div>
      ) : filtered.length === 0 ? (
        <div className="card">No companies found.</div>
      ) : (
        <div className="card" style={{ padding: 0, overflow: "hidden" }}>
          <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Company</th>
                <th>Location &amp; Type</th>
                <th>Status</th>
                <th>Jobs Posted</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((c) => (
                <tr
                  key={c.id}
                  style={{ cursor: "pointer" }}
                  onClick={() => navigate(`/admin/companies/${c.id}/jobs`)}
                >
                  <td>
                    <div style={{ fontWeight: 600 }}>{c.company_name}</div>
                    <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>{c.email}</div>
                  </td>
                  <td>
                    {c.location || "-"}
                    <div style={{ fontSize: "0.82rem", color: "var(--text-muted)", textTransform: "uppercase" }}>
                      {c.company_type || "-"}
                    </div>
                  </td>
                  <td>
                    <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
                      <span className={`badge ${c.verified ? "badge-green" : "badge-amber"}`}>
                        {c.verified ? "Verified" : "Unverified"}
                      </span>
                      {c.is_banned && <span className="badge badge-red">Account Banned</span>}
                    </div>
                  </td>
                  <td>
                    <span className="badge badge-blue">{c.job_count} Jobs ({c.open_job_count} Open)</span>
                  </td>
                  <td onClick={(e) => e.stopPropagation()}>
                    <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap" }}>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => setSelectedCompany(c)}
                      >
                        <Building2 size={13} /> View Profile
                      </button>
                      <Link to={`/admin/companies/${c.id}/jobs`} className="btn btn-primary btn-sm">
                        <Briefcase size={13} /> View Postings
                      </Link>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={(e) => handleToggleVerify(e, c)}
                      >
                        <CheckCircle2 size={13} /> {c.verified ? "Unverify" : "Verify"}
                      </button>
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
