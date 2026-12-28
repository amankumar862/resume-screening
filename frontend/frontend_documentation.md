# Frontend Documentation (`frontend/`)

> **Companion to `../plan.md`**: `plan.md` contains the original product proposal and current implementation status. This file documents the **actual implemented React + Vite SPA**, its routes, API client methods, auth state, components, and styling conventions.

---

## 1. Tech Stack & Dev Setup

- **Framework**: React 19 (`react`, `react-dom`) + React Router v7 (`react-router-dom`)
- **Build Tool**: Vite 6 (`vite`, `@vitejs/plugin-react`)
- **Icons**: `lucide-react`
- **Styling**: Single CSS design system in `src/index.css` (CSS variables, utility classes `.container`, `.card`, `.grid-2/3/4`, `.btn`, `.badge-*`, `.chip`, `.alert-*`, `.meter-track`, `.table-wrap`) — no Tailwind dependency.
- **API Proxy (`vite.config.js`)**: Dev server runs on `http://localhost:5173` and proxies `/api/*` to `http://127.0.0.1:5000`.
- **Commands**:
  - Install: `npm install`
  - Dev server: `npm run dev`
  - Production build: `npm run build` (outputs `dist/`)

---

## 2. Directory & File Map

```text
frontend/
├── index.html                        # Entry HTML ("VeritasScreen — Deterministic, Privacy-First Resume Screening")
├── package.json                      # Dependencies & scripts (dev, build, preview)
├── vite.config.js                    # Vite config + /api proxy -> http://127.0.0.1:5000
└── src/
    ├── main.jsx                      # React root mount
    ├── App.jsx                       # BrowserRouter, AuthProvider, Navbar, all role-guarded routes
    ├── index.css                     # Design tokens & layout/component classes
    ├── api/
    │   └── client.js                 # Fetch wrapper (JWT from localStorage key "vs_token") + `api` object
    ├── context/
    │   └── AuthContext.jsx           # AuthProvider & useAuth() hook ({ user, loading, loginWithToken, logout })
    ├── components/
    │   ├── Navbar.jsx                # Sticky navigation with role-specific links & logout
    │   ├── ProtectedRoute.jsx        # Enforces auth & allowedRoles; redirects mismatched roles to their home portal
    │   ├── FilterBar.jsx             # Reusable search input + optional select dropdown + extraControls slot
    │   ├── ScoreBreakdownCard.jsx    # Auditable display: SQL gate pass/fail, BM25 (50%) & Cosine (50%) bars, Hybrid score, matched skills, GitHub languages/SBOM/repos
    │   ├── ApplicantDetailModal.jsx  # Company view of a submitted applicant and application-time resume
    │   └── ResumePreviewModal.jsx    # Faculty/admin resume preview and download
    └── pages/
        ├── LandingPage.jsx           # Public overview, privacy/scoring pillars, and role-aware portal CTA
        ├── AuthPage.jsx              # 3-tab auth: Sign In, Register (candidate/company), Activate Invite (bulk-imported students)
        ├── candidate/
        │   ├── JobListingsPage.jsx       # Browse open jobs, live eligibility preview, one-click apply
        │   ├── CandidateProfilePage.jsx  # Upload PDF/DOCX/TXT resume for PII-stripped autofill + edit PIIVault & academic profile
        │   └── AppliedHistoryPage.jsx    # Applied jobs, recruiter status badge, and ScoreBreakdownCard
        ├── company/
        │   ├── CompanyProfilePage.jsx    # Edit company & contact_person details + admin verification badge
        │   ├── MyJobsPage.jsx            # Grid of company job postings with applicant/eligible counts
        │   ├── HiringHistoryPage.jsx     # Previously closed/scored company jobs
        │   ├── NewJobPage.jsx            # Create job posting with hard cutoffs & target skills
        │   └── JobDetailPage.jsx         # View/edit JD & cutoffs, trigger batch hybrid scoring, inspect ranked applicants & update status
        └── admin/
            ├── BulkImportPage.jsx        # Upload CSV/XLSX student roster, view invite tokens & row-level errors, view past imports
            ├── StudentsListPage.jsx      # Student directory with inline profile preview & click-through to application history
            ├── StudentHistoryPage.jsx    # Selected student's profile & full application history with ScoreBreakdownCard
            ├── CompaniesListPage.jsx     # Company directory with inline profile preview, verify toggle & click-through to postings
            ├── CompanyJobsPage.jsx       # All jobs posted by a selected company + admin scoring/moderation details
            └── AdminFacultyPage.jsx      # Provisioned faculty directory and account status
        ├── faculty/
        │   └── FacultyProfilePage.jsx    # View and update provisioned faculty profile
        └── placement/
            ├── StudentsDirectoryView.jsx # Shared faculty/admin semester directory
            ├── StudentDetailView.jsx     # Shared faculty/admin student profile and placement history
            ├── AllJobsView.jsx           # Shared faculty/admin jobs and moderation workspace
            ├── BulkApplyView.jsx         # Shared faculty/admin individual-snapshot bulk application flow
            └── JobOverviewDetailView.jsx # Shared faculty/admin applicant detail and resume review
```

---

## 3. Routing & Role Flows (`src/App.jsx`)

| Route | Component | Allowed Roles | Purpose |
| --- | --- | --- | --- |
| `/` | `LandingPage` | Public | Architecture overview & portal CTA |
| `/auth` | `AuthPage` | Public | Login, Register, or Activate bulk invite |
| `/candidate/jobs` | `JobListingsPage` | `candidate` | Browse/filter open jobs & apply |
| `/candidate/profile` | `CandidateProfilePage` | `candidate` | Resume upload autofill + PII/profile form |
| `/candidate/applications` | `AppliedHistoryPage` | `candidate` | Application statuses & score breakdowns |
| `/company/profile` | `CompanyProfilePage` | `company` | Company & contact person editor |
| `/company/jobs` | `MyJobsPage` | `company` | List jobs posted by the company |
| `/company/history` | `HiringHistoryPage` | `company` | Previously closed/scored jobs |
| `/company/jobs/new` | `NewJobPage` | `company` | Publish new job posting |
| `/company/jobs/:jobId` | `JobDetailPage` | `company` | Edit JD/cutoffs, run scoring, rank & update applicants |
| `/faculty/profile` | `FacultyProfilePage` | `faculty` | View/update institutional faculty profile |
| `/faculty/students` | `StudentsDirectoryView` | `faculty` | Semester-wise student directory |
| `/faculty/students/:studentId` | `StudentDetailView` | `faculty` | Student profile, resume, and application details |
| `/faculty/jobs` | `AllJobsView` | `faculty` | Browse jobs and applicants |
| `/faculty/jobs/:jobId` | `JobOverviewDetailView` | `faculty` | Review job applicants |
| `/faculty/bulk-apply` | `BulkApplyView` | `faculty` | Bulk apply students to an open job |
| `/admin/bulk-import` | `BulkImportPage` | `admin` | CSV/Excel bulk student creation |
| `/admin/students` | `StudentsListPage` | `admin` | Student list (View Profile / View Applications) |
| `/admin/students/:studentId/applications` | `StudentHistoryPage` | `admin` | Student profile + application history |
| `/admin/companies` | `CompaniesListPage` | `admin` | Company list (View Profile / View Postings / Verify) |
| `/admin/companies/:companyId/jobs` | `CompanyJobsPage` | `admin` | Jobs posted by selected company + batch scoring |
| `/admin/faculty` | `AdminFacultyPage` | `admin` | Faculty account directory |
| `/admin/jobs` | `AllJobsView` | `admin` | Job moderation, scoring, and applicant review |
| `/admin/jobs/:jobId` | `JobOverviewDetailView` | `admin` | Job applicants, application snapshots, resumes, and moderation |
| `/admin/bulk-apply` | `BulkApplyView` | `admin` | Bulk apply students to an open job |
| `/admin/students/:studentId` | `Navigate` | `admin` | Compatibility redirect to the student's applications page |
| `*` | `Navigate to="/"` | Any | Fallback redirect |

---

## 4. Auth & API Client Conventions

- **Token Persistence (`src/api/client.js`)**:
  - JWT is stored in `localStorage` under `"vs_token"` (`getStoredToken`, `setStoredToken`).
  - `request(path, options)` prefixes `API_BASE = "/api"`, attaches `Authorization: Bearer <token>`, sets `Content-Type: application/json` automatically **unless** `options.body instanceof FormData`, and throws an `Error` with `err.status` and `err.details` when `!res.ok`.
- **Auth Lifecycle (`src/context/AuthContext.jsx`)**:
  - On mount, if `"vs_token"` exists, calls `api.me()` to hydrate `user` (clears token if invalid).
  - `loginWithToken(token, fallbackUser)` saves the token and fetches `api.me()` so `user` includes `role`, `candidate_id` / `company_id`, etc.
- **API Methods Exposed on `api` (`src/api/client.js`)**:
  - **Auth**: `register`, `login`, `activate`, `me`
  - **Candidate**: `getJobs(params)`, `applyToJob(jobId, resumeId)`, `uploadResume(file)`, `getCandidateProfile()`, `updateCandidateProfile(payload)`, `getCandidateApplications()`
  - **Company**: `getCompanyProfile()`, `updateCompanyProfile(payload)`, `getCompanyJobs()`, `createCompanyJob(payload)`, `getCompanyJobDetail(jobId)`, `updateCompanyJob(jobId, payload)`, `getCompanyJobApplicants(jobId, params)`, `scoreCompanyJob(jobId)`, `updateApplicationStatus(appId, status)`, `getApplicantResumeBlob(appId, download)`
  - **Admin**: `bulkImportCandidates(file)`, `getBulkImports()`, `getAdminStudents(params)`, `getAdminStudentHistory(studentId)`, `getAdminFaculty(params)`, `getAdminCompanies(params)`, `verifyCompany(companyId, verified)`, `getAdminCompanyJobs(companyId)`, `getAdminJobs(params)`, `getAdminJobDetail(jobId)`, `updateAdminJobStatus(jobId, status)`, `deleteAdminJob(jobId)`, `scoreJobAdmin(jobId)`, `banUserAdmin(userId, banned)`, `deleteUserAdmin(userId)`, `deleteApplicationAdmin(appId)`, `getAuditLogs()`
  - **Faculty and shared placement**: `getFacultyProfile`, `updateFacultyProfile`, `getFacultyStudents`, `getFacultyStudentDetail`, `getFacultyJobs`, `getFacultyJobDetail`, `getPlacementStudents`, `getPlacementStudentDetail`, `getPlacementJobs`, `getPlacementJobDetail`, `bulkApplyJob`, `toggleStudentJobBan`, `updateStudentSemester`, and `getStudentResumeBlob`.

Administrators and faculty accounts are not self-registered through the public auth form. Use the backend provisioning commands documented in `../backend/backend_documentation.md`. Company verification is shown independently from account bans; unverified companies may still post jobs.

---

## 5. Key UI Patterns & Extension Notes

- **Score Audit Rendering (`ScoreBreakdownCard.jsx`)**:
  - Expects `{ score, eligible, ineligibleReason, githubData }`.
  - Handles three states cleanly:
    1. `eligible === false`: shows red SQL Gate Failed badge and `ineligibleReason`.
    2. `eligible === true` and `score && !score.scored_at`: shows `Cosine Ready (Awaiting Batch BM25)`.
    3. `eligible === true` and `score?.scored_at`: shows `Hybrid Finalized`, normalized BM25 & Cosine progress bars with raw scores, `matched_skills`, and verified GitHub languages/SBOM packages/repos.
- **Adding a New Endpoint / Page**:
  1. Add the method to `api` in `src/api/client.js` (relative to `/api`).
  2. Create the page under `src/pages/<role>/`.
  3. Register the route inside `<ProtectedRoute allowedRoles={[...]} />` in `src/App.jsx` and add navigation links in `src/components/Navbar.jsx` if needed.

## 6. How the Portals Work Together

### Application entry and navigation

- `src/main.jsx` mounts `<App />` into the `#root` element from `index.html` and loads the shared stylesheet.
- `App.jsx` wraps the router in `AuthProvider`, renders the shared `Navbar`, and declares every public and role-specific route. Admin and faculty reuse the components in `pages/placement/` for student directories, student details, job moderation/review, and bulk application.
- `Navbar.jsx` only displays portal links for the current authenticated role. `ProtectedRoute.jsx` shows a loading state while authentication is being checked, redirects unauthenticated visitors to `/auth`, and redirects users who try a different role's route to their own portal.
- Unknown URLs return to `/`. The compatibility route `/admin/students/:studentId` redirects to that student's applications view.

### Authentication and API calls

- `AuthProvider` checks the saved `vs_token` on initial render with `GET /api/auth/me`. Signing out removes the token and clears the in-memory user.
- `src/api/client.js` is the single API boundary for page components. It attaches the bearer token, sends JSON or `FormData`, parses backend JSON errors, and throws an error with the HTTP status when the server responds unsuccessfully.
- The Vite development server proxies `/api` requests to Flask, so pages use relative `/api` URLs rather than hard-coding a backend host. Binary resume methods use `fetch` directly because they return a `Blob`.
- Component-level `loadData`/`useEffect` calls fetch the page's data. Forms call the corresponding API method, then update local state or reload the affected data.

### Candidate workflow

1. A candidate registers or signs in from `AuthPage`.
2. `CandidateProfilePage` loads their profile and document list. They may upload PDF, DOCX, or TXT; the page shows processing feedback and the parsed result, then lets the candidate review and save contact, academic, and skill fields.
3. `JobListingsPage` requests the open jobs with search and eligibility preview. It shows verification information and prevents applying to expired jobs; apply requests go to `POST /api/jobs/<jobId>/apply`.
4. `AppliedHistoryPage` loads the candidate's applications and shows job, eligibility, recruiter status, and score details.

The browser does not construct an application snapshot. It submits the apply action (and optionally a selected resume ID); the Flask service captures the current profile, contact details, resume and scoring text atomically for that application. Bulk submissions from faculty/admin take the same backend snapshot path for each selected student. Later profile edits do not change submitted application data.

### Company workflow

1. Company users maintain their details on `CompanyProfilePage`; the page displays the current verification state.
2. `NewJobPage` creates a posting. The backend permits an unverified company to post; unverified is a displayed status and is not an administrator ban.
3. `MyJobsPage` and `HiringHistoryPage` divide active and previously closed/scored postings.
4. `JobDetailPage` loads the job and applicants, edits job requirements/cutoffs, can request scoring, and lets the company update applicant status.
5. `ApplicantDetailModal` displays the submitted application data and uses the protected resume endpoint to preview/download the resume that belongs to that application.

### Faculty workflow

- Faculty accounts are provisioned by an administrator using the backend CLI, not created through public registration.
- `FacultyProfilePage` displays and updates the provisioned faculty profile.
- `StudentsDirectoryView` filters students by semester and department. `StudentDetailView` shows student placement history, supports job-application eligibility controls, and opens `ResumePreviewModal`.
- `AllJobsView` and `JobOverviewDetailView` provide job/applicant review. `BulkApplyView` selects a job and students, then sends one bulk request; the backend creates an independent snapshot per application.

### Administrator workflow

- `AdminFacultyPage` lists faculty accounts. Provisioning a new faculty or admin still happens through the trusted local CLI.
- `BulkImportPage` uploads a CSV/XLSX student roster and displays the import result and row errors. Students activate their accounts using the invitation flow in `AuthPage`.
- `StudentsListPage` and `StudentHistoryPage` provide student search and application history. Shared placement pages also support student details and job-related controls.
- `CompaniesListPage` shows verification and account-ban badges and offers company profile, job-posting, and verify/unverify actions. Verification is separate from bans.
- `CompanyJobsPage`, `AllJobsView`, and `JobOverviewDetailView` support job inspection, scoring, applicant review, and job status moderation.
- **UI limitation to know about:** the backend has an administrator account-ban endpoint and the company list displays the account-ban state, but `CompaniesListPage` does not currently offer a ban/unban button for companies. This is a missing UI action, not an API route mismatch. Job moderation remains available.

## 7. Loading, Errors, and Success Feedback

- Pages generally use a local `loading` state for initial fetches and show a loading card or message while waiting. Directory pages show an empty state when a filter returns no records.
- Submit/upload actions disable or relabel the relevant button while working. Pages show success/error alerts or inline status messages after saving, importing, scoring, or updating a status.
- The API client exposes backend error text through `Error.message`, plus `status` and `details` where returned. Page components decide how to show it; there is no global toast/error-boundary system.
- The resume preview modal has separate loading, error, PDF preview, extracted-text fallback, and no-resume states. Download failures are shown in the modal.

## 8. Application Snapshot Behavior in the UI

Snapshot creation is a backend responsibility. The candidate page sends an application request; the faculty/admin bulk-apply page sends the selected student IDs and options. The server captures the latest profile/resume as part of each application transaction.

For company review, the applicant API returns the candidate fields and resume summary associated with that particular application. `ApplicantDetailModal` displays that response and requests the corresponding protected resume file. Changing the live candidate profile later only affects a future application; it does not refresh the data already returned for prior applications. Legacy applications with no stored snapshot use the backend's compatibility fallback and cannot show a guaranteed historical profile.

## 9. Install, Run, and Build

In PowerShell, from the project root:

```powershell
Set-Location "D:\project 3\M Project\frontend"
npm install
npm run dev
```

Vite prints its local URL; with the current configuration it is `http://localhost:5173`. Start the Flask backend in a second terminal first or alongside it; the default API URL is `http://127.0.0.1:5000` and the Vite proxy forwards API requests there.

Create a production bundle with:

```powershell
Set-Location "D:\project 3\M Project\frontend"
npm run build
```

Vite writes the static bundle to `frontend/dist/`. A production static host must serve the SPA routes and make `/api` reach the Flask backend (for example through a same-origin reverse proxy); the development Vite proxy is not a production API server.

## 10. Common Frontend Troubleshooting

| Symptom | Checks |
| --- | --- |
| `npm` or `vite` command not found | Install Node.js/npm, then run `npm install` from `frontend/`. |
| Page loads but API data fails | Start Flask, check `http://127.0.0.1:5000/health`, and confirm `vite.config.js` proxies `/api` to port 5000. |
| Browser shows `401` or redirects to sign-in | Sign in again; an expired/invalid token is removed during authentication hydration. |
| Redirected away from a page | Check the account's role. `ProtectedRoute` intentionally blocks other roles and sends the user to their own portal. |
| Resume upload fails | Check Flask is running, file is PDF/DOCX/TXT, file is under the configured 16 MB limit, and the backend upload directory is writable. |
| Resume preview is blank or reports missing file | Confirm the application has a resume and that its local file still exists. The database stores a path; it does not embed the uploaded binary. |
| Build reports missing module | Run `npm install` in `frontend/` and rerun `npm run build`; check the import path and filename casing. |
| Production page refresh returns 404 | Configure the static host to fall back to `index.html` for React Router paths and separately proxy `/api` to Flask. |

There is no standalone frontend test script in `package.json`; the production build checks bundling/import resolution, but browser-based manual checks are still needed for the role workflows.
