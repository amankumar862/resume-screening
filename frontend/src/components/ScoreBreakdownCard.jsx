import React from "react";
import { CheckCircle2, XCircle, Github, Cpu, Search } from "lucide-react";

function pct(val) {
  return `${Math.round((Number(val) || 0) * 100)}%`;
}

export default function ScoreBreakdownCard({ score, eligible, ineligibleReason, githubData }) {
  const gh = (score && score.github_evidence && Object.keys(score.github_evidence).length > 0)
    ? score.github_evidence
    : githubData || {};

  const repos = gh.repositories || [];
  const packages = gh.sbom_packages || [];
  const languages = gh.languages || [];
  const matchedSkills = (score && score.matched_skills) || [];

  return (
    <div
      style={{
        background: "var(--surface-muted)",
        border: "1px solid var(--border)",
        borderRadius: "10px",
        padding: "0.95rem",
        marginTop: "0.75rem",
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.75rem", flexWrap: "wrap", marginBottom: "0.75rem" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          {eligible ? (
            <span className="badge badge-green">
              <CheckCircle2 size={13} /> SQL Gate Passed
            </span>
          ) : (
            <span className="badge badge-red">
              <XCircle size={13} /> SQL Gate Failed
            </span>
          )}
          {score && score.scored_at && (
            <span className="badge badge-blue">Hybrid Finalized</span>
          )}
          {score && !score.scored_at && eligible && (
            <span className="badge badge-amber">Cosine Ready (Awaiting Batch BM25)</span>
          )}
        </div>

        {score && score.scored_at && (
          <div style={{ fontWeight: 700, fontSize: "1.05rem", color: "var(--primary)" }}>
            Hybrid Score: {pct(score.hybrid_score)} <span className="mono" style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>({score.hybrid_score.toFixed(4)})</span>
          </div>
        )}
      </div>

      {!eligible && ineligibleReason && (
        <div className="alert alert-error" style={{ marginBottom: "0.75rem" }}>
          <strong>Ineligibility Reason:</strong> {ineligibleReason}
        </div>
      )}

      {eligible && score && (
        <div className="grid grid-2" style={{ gap: "0.75rem", marginBottom: "0.75rem" }}>
          <div style={{ background: "var(--surface)", padding: "0.7rem", borderRadius: "8px", border: "1px solid var(--border)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.82rem", fontWeight: 600, marginBottom: "0.35rem" }}>
              <span style={{ display: "inline-flex", alignItems: "center", gap: "0.3rem" }}>
                <Search size={13} /> BM25 Lexical (50%)
              </span>
              <span className="mono">{score.bm25_score.toFixed(3)} (raw {score.bm25_raw.toFixed(2)})</span>
            </div>
            <div className="meter-track">
              <div className="meter-fill" style={{ width: pct(score.bm25_score), background: "var(--series-1)" }} />
            </div>
          </div>

          <div style={{ background: "var(--surface)", padding: "0.7rem", borderRadius: "8px", border: "1px solid var(--border)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.82rem", fontWeight: 600, marginBottom: "0.35rem" }}>
              <span style={{ display: "inline-flex", alignItems: "center", gap: "0.3rem" }}>
                <Cpu size={13} /> Semantic Cosine (50%)
              </span>
              <span className="mono">{score.cosine_score.toFixed(3)} (raw {score.cosine_raw.toFixed(3)})</span>
            </div>
            <div className="meter-track">
              <div className="meter-fill" style={{ width: pct(score.cosine_score), background: "var(--series-2)" }} />
            </div>
          </div>
        </div>
      )}

      {matchedSkills.length > 0 && (
        <div style={{ marginBottom: "0.65rem" }}>
          <div style={{ fontSize: "0.78rem", fontWeight: 600, color: "var(--text-muted)", marginBottom: "0.3rem" }}>
            Matched JD Target Skills
          </div>
          <div className="chips">
            {matchedSkills.map((s) => (
              <span key={s} className="badge badge-green">
                {s}
              </span>
            ))}
          </div>
        </div>
      )}

      {(repos.length > 0 || languages.length > 0 || packages.length > 0) && (
        <div style={{ borderTop: "1px solid var(--border)", paddingTop: "0.65rem", marginTop: "0.5rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", fontSize: "0.8rem", fontWeight: 600, marginBottom: "0.4rem" }}>
            <Github size={14} /> Verified GitHub Evidence ({gh.selection_mode || "verified"})
          </div>
          {languages.length > 0 && (
            <div className="chips" style={{ marginBottom: "0.4rem" }}>
              {languages.map((lang) => (
                <span key={lang} className="chip">{lang}</span>
              ))}
            </div>
          )}
          {packages.length > 0 && (
            <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", marginBottom: "0.35rem" }}>
              <strong>SBOM Dependencies:</strong> {packages.slice(0, 12).join(", ")}
              {packages.length > 12 ? ` (+${packages.length - 12} more)` : ""}
            </div>
          )}
          {repos.length > 0 && (
            <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
              <strong>Repos Checked:</strong>{" "}
              {repos.map((r) => r.full_name).join(", ")}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
