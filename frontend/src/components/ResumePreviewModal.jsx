import React, { useEffect, useState } from "react";
import { Download, ExternalLink, X } from "lucide-react";
import { api } from "../api/client";

export default function ResumePreviewModal({
  rolePrefix,
  studentId,
  studentName,
  documentItem,
  fallbackSummary = "",
  onClose,
}) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [blobUrl, setBlobUrl] = useState(null);
  const [contentType, setContentType] = useState("");

  const hasUploadedFile = Boolean(documentItem?.has_file);
  const fileName = documentItem?.file_name || "resume";
  const isPdf = fileName.toLowerCase().endsWith(".pdf") || contentType.includes("pdf");
  const fallbackText =
    documentItem?.extracted_text ||
    documentItem?.sanitized_text ||
    fallbackSummary ||
    "";

  useEffect(() => {
    let active = true;
    let createdUrl = null;

    if (!studentId || (!documentItem && !fallbackSummary)) {
      return undefined;
    }

    if (hasUploadedFile) {
      setLoading(true);
      setError("");
      api
        .getStudentResumeBlob(rolePrefix, studentId, documentItem?.id || null, false)
        .then(({ blob, contentType: ct }) => {
          if (!active) return;
          createdUrl = URL.createObjectURL(blob);
          setBlobUrl(createdUrl);
          setContentType(ct);
        })
        .catch((err) => {
          if (!active) return;
          setError(err.message || "Unable to load resume file");
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }

    return () => {
      active = false;
      if (createdUrl) URL.revokeObjectURL(createdUrl);
    };
  }, [rolePrefix, studentId, documentItem?.id, hasUploadedFile, fallbackSummary]);

  if (!studentId) return null;

  const handleDownload = async () => {
    try {
      const { blob } = await api.getStudentResumeBlob(rolePrefix, studentId, documentItem?.id || null, true);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = fileName;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message || "Download failed");
    }
  };

  return (
    <div className="modal-backdrop" style={{ zIndex: 95 }} onClick={onClose}>
      <div className="modal-card modal-wide" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div>
            <h3 style={{ margin: 0, fontSize: "1.08rem" }}>
              {studentName || `Student #${studentId}`} — Resume
            </h3>
            <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
              {hasUploadedFile ? fileName : "Profile Resume Summary"}
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            {blobUrl && (
              <a
                href={blobUrl}
                target="_blank"
                rel="noreferrer"
                className="btn btn-secondary btn-sm"
              >
                <ExternalLink size={14} /> Open Tab
              </a>
            )}
            {hasUploadedFile && (
              <button type="button" className="btn btn-secondary btn-sm" onClick={handleDownload}>
                <Download size={14} /> Download
              </button>
            )}
            <button
              type="button"
              className="btn btn-secondary btn-icon"
              onClick={onClose}
              aria-label="Close resume viewer"
            >
              <X size={16} />
            </button>
          </div>
        </div>

        <div className="modal-body">
          {error && <div className="alert alert-error">{error}</div>}

          {loading ? (
            <div style={{ padding: "2.5rem", textAlign: "center", color: "var(--text-muted)" }}>
              Loading resume...
            </div>
          ) : hasUploadedFile && isPdf && blobUrl ? (
            <iframe
              src={blobUrl}
              title={`${studentName || "Student"} Resume`}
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
              No resume preview available.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
