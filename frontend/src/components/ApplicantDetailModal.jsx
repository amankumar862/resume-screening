import React, { useEffect, useState } from "react";
import { X, FileText, Download, ExternalLink, Github, Linkedin, Mail, Phone } from "lucide-react";
import { api } from "../api/client";
import ScoreBreakdownCard from "./ScoreBreakdownCard";

export default function ApplicantDetailModal({
  applicant,
  rankLabel,
  onClose,
  onStatusChange,
}) {
  const [resumeOpen, setResumeOpen] = useState(false);
  const [resumeLoading, setResumeLoading] = useState(false);
  const [resumeError, setResumeError] = useState("");
  const [resumeBlobUrl, setResumeBlobUrl] = useState(null);
  const [resumeContentType, setResumeContentType] = useState("");

  useEffect(() => {
    setResumeOpen(false);
    setResumeError("");
    if (resumeBlobUrl) {
      URL.revokeObjectURL(resumeBlobUrl);
      setResumeBlobUrl(null);
    }
    return () => {
      if (resumeBlobUrl) URL.revokeObjectURL(resumeBlobUrl);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [applicant?.id]);

  if (!applicant) return null;

  const cand = applicant.candidate || {};
  const pii = cand.pii || {};
  const resumeInfo = applicant.resume_summary || {};
  const fileName = resumeInfo.file_name || "resume";
  const isPdf = fileName.toLowerCase().endsWith(".pdf") || resumeContentType.includes("pdf");
  const hasUploadedFile = Boolean(resumeInfo.has_file);
  const fallbackText =
    resumeInfo.extracted_text ||
    resumeInfo.sanitized_text ||
    cand.resume_summary ||
    "";

  const handleViewResume = async () => {
    setResumeOpen(true);
    setResumeError("");

    if (!hasUploadedFile) {
      return;
    }

    if (resumeBlobUrl) {
      return;
    }

    setResumeLoading(true);
    try {
      const { blob, contentType } = await api.getApplicantResumeBlob(applicant.id, false);
      const url = URL.createObjectURL(blob);
      setResumeBlobUrl(url);
      setResumeContentType(contentType);
    } catch (err) {
      setResumeError(err.message || "Failed to load resume file");
    } finally {
      setResumeLoading(false);
    }
  };

  const handleDownloadResume = async () => {
    try {
      const { blob } = await api.getApplicantResumeBlob(applicant.id, true);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = fileName;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setResumeError(err.message || "Download failed");
    }
  };

  const closeResumeModal = () => {
    setResumeOpen(false);
  };

  return (
    <>
      <div className="modal-backdrop" onClick={onClose}>
        <div className="modal-card" onClick={(e) => e.stopPropagation()}>
          <div className="modal-header">
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: "0.55rem", flexWrap: "wrap" }}>
                {rankLabel && <span className="badge badge-blue">{rankLabel}</span>}
                <h2 style={{ margin: 0, fontSize: "1.2rem" }}>
                  {pii.name || `Candidate #${cand.id}`}
                </h2>
                {cand.usn && (
                  <span className="mono" style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
                    {cand.usn}
                  </span>
                )}
              </div>
              <div style={{ fontSize: "0.84rem", color: "var(--text-muted)", marginTop: "0.2rem" }}>
                Applied {new Date(applicant.applied_on).toLocaleDateString()}
              </div>
            </div>

            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={handleViewResume}
                disabled={!hasUploadedFile && !fallbackText}
                title={!hasUploadedFile && !fallbackText ? "No resume available" : "View student resume"}
              >
                <FileText size={14} /> View Resume
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-icon"
                onClick={onClose}
                aria-label="Close student details"
              >
                <X size={16} />
              </button>
            </div>
          </div>

          <div className="modal-body">
            {/* Selection & Status Bar */}
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: "1rem",
                marginBottom: "1rem",
                flexWrap: "wrap",
              }}
            >
              <div style={{ fontSize: "0.86rem", color: "var(--text-muted)" }}>
                Selection Status
              </div>
              <select
                className="select"
                style={{ width: "auto", minWidth: "160px" }}
                value={applicant.status}
                onChange={(e) => onStatusChange(applicant.id, e.target.value)}
              >
                <option value="applied">Applied</option>
                <option value="shortlisted">Shortlisted</option>
                <option value="interview">Interview</option>
                <option value="hired">Hired</option>
                <option value="rejected">Rejected</option>
              </select>
            </div>

            {/* Academic & Contact Grid */}
            <div className="detail-grid">
              <div>
                <div className="detail-item-label">College</div>
                <div className="detail-item-value">{cand.college || "Unspecified"}</div>
              </div>
              <div>
                <div className="detail-item-label">CGPA</div>
                <div className="detail-item-value">{cand.cgpa ?? "N/A"}</div>
              </div>
              <div>
                <div className="detail-item-label">Graduation Year</div>
                <div className="detail-item-value">{cand.passout_year ?? "N/A"}</div>
              </div>
              <div>
                <div className="detail-item-label">Experience</div>
                <div className="detail-item-value">{cand.experience_years ?? 0} yrs</div>
              </div>
            </div>

            {/* Contact & Links */}
            {(pii.email || pii.phone || pii.github_url || pii.linkedin_url) && (
              <div
                style={{
                  display: "flex",
                  gap: "1rem",
                  flexWrap: "wrap",
                  fontSize: "0.85rem",
                  marginBottom: "1.1rem",
                  color: "var(--text-muted)",
                }}
              >
                {pii.email && (
                  <span style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
                    <Mail size={14} /> {pii.email}
                  </span>
                )}
                {pii.phone && (
                  <span style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
                    <Phone size={14} /> {pii.phone}
                  </span>
                )}
                {pii.github_url && (
                  <a
                    href={pii.github_url}
                    target="_blank"
                    rel="noreferrer"
                    style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}
                  >
                    <Github size={14} /> GitHub
                  </a>
                )}
                {pii.linkedin_url && (
                  <a
                    href={pii.linkedin_url}
                    target="_blank"
                    rel="noreferrer"
                    style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}
                  >
                    <Linkedin size={14} /> LinkedIn
                  </a>
                )}
              </div>
            )}

            {/* Skills & Languages */}
            {((cand.programming_languages || []).length > 0 || (cand.skills || []).length > 0) && (
              <div style={{ marginBottom: "1.1rem" }}>
                <div className="detail-item-label" style={{ marginBottom: "0.45rem" }}>
                  Skills &amp; Languages
                </div>
                <div className="chips">
                  {(cand.programming_languages || []).map((lang) => (
                    <span key={`lang-${lang}`} className="badge badge-blue">
                      {lang}
                    </span>
                  ))}
                  {(cand.skills || []).map((skill) => (
                    <span key={`skill-${skill}`} className="chip">
                      {skill}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* Achievements */}
            {(cand.achievements || []).length > 0 && (
              <div style={{ marginBottom: "1.1rem" }}>
                <div className="detail-item-label" style={{ marginBottom: "0.35rem" }}>
                  Achievements
                </div>
                <ul style={{ margin: 0, paddingLeft: "1.2rem", fontSize: "0.88rem", color: "var(--text)" }}>
                  {cand.achievements.map((ach, idx) => (
                    <li key={idx} style={{ marginBottom: "0.2rem" }}>
                      {ach}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Full Auditable Score Breakdown */}
            <ScoreBreakdownCard
              score={applicant.score}
              eligible={applicant.eligible}
              ineligibleReason={applicant.ineligible_reason}
              githubData={resumeInfo.github_data}
            />
          </div>
        </div>
      </div>

      {/* Resume Viewer Modal */}
      {resumeOpen && (
        <div className="modal-backdrop" style={{ zIndex: 95 }} onClick={closeResumeModal}>
          <div className="modal-card modal-wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div>
                <h3 style={{ margin: 0, fontSize: "1.08rem" }}>
                  {pii.name || `Candidate #${cand.id}`} — Resume
                </h3>
                <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
                  {hasUploadedFile ? fileName : "Profile Resume Summary"}
                </div>
              </div>

              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                {resumeBlobUrl && (
                  <a
                    href={resumeBlobUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="btn btn-secondary btn-sm"
                  >
                    <ExternalLink size={14} /> Open Tab
                  </a>
                )}
                {hasUploadedFile && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={handleDownloadResume}
                  >
                    <Download size={14} /> Download
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-secondary btn-icon"
                  onClick={closeResumeModal}
                  aria-label="Close resume viewer"
                >
                  <X size={16} />
                </button>
              </div>
            </div>

            <div className="modal-body">
              {resumeError && <div className="alert alert-error">{resumeError}</div>}

              {resumeLoading ? (
                <div style={{ padding: "2.5rem", textAlign: "center", color: "var(--text-muted)" }}>
                  Loading resume...
                </div>
              ) : hasUploadedFile && isPdf && resumeBlobUrl ? (
                <iframe
                  src={resumeBlobUrl}
                  title={`${pii.name || "Candidate"} Resume`}
                  className="resume-frame"
                />
              ) : fallbackText ? (
                <>
                  {hasUploadedFile && !isPdf && (
                    <div className="alert alert-info" style={{ marginBottom: "0.85rem" }}>
                      Showing extracted text for <strong>{fileName}</strong>. Use Download for the original file.
                    </div>
                  )}
                  <div className="resume-text-box">{fallbackText}</div>
                </>
              ) : (
                <div style={{ padding: "2rem", textAlign: "center", color: "var(--text-muted)" }}>
                  No resume preview available. Use Download if a file was attached.
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
