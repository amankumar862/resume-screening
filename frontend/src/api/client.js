const API_BASE = "/api";

export function getStoredToken() {
  return localStorage.getItem("vs_token");
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem("vs_token", token);
  } else {
    localStorage.removeItem("vs_token");
  }
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const headers = { ...(options.headers || {}) };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  const text = await res.text();
  let data = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { error: text || "Unexpected server response" };
  }

  if (!res.ok) {
    const firstDetail = Array.isArray(data.details) ? data.details[0] : null;
    const field = firstDetail?.loc?.length ? `${String(firstDetail.loc.at(-1)).replaceAll("_", " ")}: ` : "";
    const detail = firstDetail?.msg ? `${field}${firstDetail.msg.replace(/^Value error, /, "")}` : "";
    const err = new Error(detail || data.error || `Request failed (${res.status})`);
    err.status = res.status;
    err.details = data.details;
    throw err;
  }
  return data;
}

let demoRequest;

/** Sample logins when the server runs in demo mode, otherwise null. */
export function getDemo() {
  demoRequest ??= fetch(`${API_BASE}/health`)
    .then((res) => res.json())
    .then((body) => body.demo || null)
    .catch(() => null);
  return demoRequest;
}

export const api = {
  // Auth
  register: (payload) => request("/auth/register", { method: "POST", body: JSON.stringify(payload) }),
  login: (payload) => request("/auth/login", { method: "POST", body: JSON.stringify(payload) }),
  activate: (payload) => request("/auth/activate", { method: "POST", body: JSON.stringify(payload) }),
  me: () => request("/auth/me"),

  // Candidate
  getJobs: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
    ).toString();
    return request(`/jobs${qs ? `?${qs}` : ""}`);
  },
  applyToJob: (jobId, resumeId = null) =>
    request(`/jobs/${jobId}/apply`, {
      method: "POST",
      body: JSON.stringify(resumeId ? { resume_id: resumeId } : {}),
    }),
  uploadResume: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("/candidate/resume", { method: "POST", body: fd });
  },
  getCandidateProfile: () => request("/candidate/profile"),
  updateCandidateProfile: (payload) =>
    request("/candidate/profile", { method: "PUT", body: JSON.stringify(payload) }),
  getCandidateApplications: () => request("/candidate/applications"),

  // Company
  getCompanyProfile: () => request("/company/profile"),
  updateCompanyProfile: (payload) =>
    request("/company/profile", { method: "PUT", body: JSON.stringify(payload) }),
  getCompanyJobs: () => request("/company/jobs"),
  createCompanyJob: (payload) =>
    request("/company/jobs", { method: "POST", body: JSON.stringify(payload) }),
  getCompanyJobDetail: (jobId) => request(`/company/jobs/${jobId}`),
  updateCompanyJob: (jobId, payload) =>
    request(`/company/jobs/${jobId}`, { method: "PUT", body: JSON.stringify(payload) }),
  getCompanyJobApplicants: (jobId, params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
    ).toString();
    return request(`/company/jobs/${jobId}/applicants${qs ? `?${qs}` : ""}`);
  },
  scoreCompanyJob: (jobId) => request(`/company/jobs/${jobId}/score`, { method: "POST" }),
  updateApplicationStatus: (appId, status) =>
    request(`/company/applications/${appId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  getApplicantResumeBlob: async (appId, download = false) => {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/company/applications/${appId}/resume${download ? "?download=1" : ""}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      let msg = `Unable to load resume (${res.status})`;
      try {
        const data = await res.json();
        if (data?.error) msg = data.error;
      } catch {
        // ignore parse failure
      }
      throw new Error(msg);
    }
    const blob = await res.blob();
    const contentType = res.headers.get("Content-Type") || blob.type || "";
    return { blob, contentType };
  },

  // Admin
  bulkImportCandidates: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("/admin/candidates/bulk", { method: "POST", body: fd });
  },
  getBulkImports: () => request("/admin/bulk-imports"),
  getAdminStudents: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
    ).toString();
    return request(`/admin/students${qs ? `?${qs}` : ""}`);
  },
  getAdminStudentHistory: (studentId) => request(`/admin/students/${studentId}/applications`),
  getAdminFaculty: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
    ).toString();
    return request(`/admin/faculty${qs ? `?${qs}` : ""}`);
  },
  getAdminCompanies: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
    ).toString();
    return request(`/admin/companies${qs ? `?${qs}` : ""}`);
  },
  verifyCompany: (companyId, verified) =>
    request(`/admin/companies/${companyId}/verify`, {
      method: "PATCH",
      body: JSON.stringify({ verified }),
    }),
  getAdminCompanyJobs: (companyId) => request(`/admin/companies/${companyId}/jobs`),
  getAdminJobs: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
    ).toString();
    return request(`/admin/jobs${qs ? `?${qs}` : ""}`);
  },
  getAdminJobDetail: (jobId) => request(`/admin/jobs/${jobId}`),
  updateAdminJobStatus: (jobId, status, reason = null) =>
    request(`/admin/jobs/${jobId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status, reason }),
    }),
  deleteAdminJob: (jobId) => request(`/admin/jobs/${jobId}`, { method: "DELETE" }),
  scoreJobAdmin: (jobId) => request(`/admin/jobs/${jobId}/score`, { method: "POST" }),
  banUserAdmin: (userId, banned, reason = null) =>
    request(`/admin/users/${userId}/ban`, {
      method: "PATCH",
      body: JSON.stringify({ banned, reason }),
    }),
  deleteUserAdmin: (userId) => request(`/admin/users/${userId}`, { method: "DELETE" }),
  deleteApplicationAdmin: (appId) => request(`/admin/applications/${appId}`, { method: "DELETE" }),
  getAuditLogs: () => request("/admin/audit-logs"),

  // Faculty
  getFacultyProfile: () => request("/faculty/profile"),
  updateFacultyProfile: (payload) =>
    request("/faculty/profile", { method: "PUT", body: JSON.stringify(payload) }),
  getFacultyStudents: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
    ).toString();
    return request(`/faculty/students${qs ? `?${qs}` : ""}`);
  },
  getFacultyStudentDetail: (studentId) => request(`/faculty/students/${studentId}`),
  getFacultyJobs: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
    ).toString();
    return request(`/faculty/jobs${qs ? `?${qs}` : ""}`);
  },
  getFacultyJobDetail: (jobId) => request(`/faculty/jobs/${jobId}`),

  // Agile workspace (admin and faculty). Every call resolves to the full workspace.
  agile: (method, path, body) =>
    request(`/agile${path}`, { method, ...(body ? { body: JSON.stringify(body) } : {}) }),

  // Shared Placement Actions (rolePrefix: "faculty" | "admin")
  getPlacementStudents: (rolePrefix, params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
    ).toString();
    return request(`/${rolePrefix}/students${qs ? `?${qs}` : ""}`);
  },
  getPlacementStudentDetail: (rolePrefix, studentId) =>
    rolePrefix === "admin"
      ? request(`/admin/students/${studentId}/applications`)
      : request(`/faculty/students/${studentId}`),
  getPlacementJobs: (rolePrefix, params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
    ).toString();
    return request(`/${rolePrefix}/jobs${qs ? `?${qs}` : ""}`);
  },
  getPlacementJobDetail: (rolePrefix, jobId) => request(`/${rolePrefix}/jobs/${jobId}`),
  bulkApplyJob: (rolePrefix, jobId, payload) =>
    request(`/${rolePrefix}/jobs/${jobId}/bulk-apply`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  toggleStudentJobBan: (rolePrefix, studentId, banned, reason = null) =>
    request(`/${rolePrefix}/students/${studentId}/job-ban`, {
      method: "PATCH",
      body: JSON.stringify({ banned, reason }),
    }),
  updateStudentSemester: (rolePrefix, studentId, payload) =>
    request(`/${rolePrefix}/students/${studentId}/semester`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  getStudentResumeBlob: async (rolePrefix, studentId, docId = null, download = false) => {
    const token = getStoredToken();
    const docSegment = docId ? `/resumes/${docId}` : "/resume";
    const res = await fetch(
      `${API_BASE}/${rolePrefix}/students/${studentId}${docSegment}${download ? "?download=1" : ""}`,
      { headers: token ? { Authorization: `Bearer ${token}` } : {} }
    );
    if (!res.ok) {
      let msg = `Unable to load resume (${res.status})`;
      try {
        const data = await res.json();
        if (data?.error) msg = data.error;
      } catch {
        // ignore parse failure
      }
      throw new Error(msg);
    }
    const blob = await res.blob();
    const contentType = res.headers.get("Content-Type") || blob.type || "";
    return { blob, contentType };
  },
};
