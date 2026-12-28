# Proposal: Deterministic, Privacy-First Resume Screening Engine

> **Current-state note:** The sections below preserve the original product and architecture proposal. The implemented system is described in the status section here and in `backend/backend_documentation.md` and `frontend/frontend_documentation.md`. Where the original proposal differs from the code (for example, S3 storage or external vector databases), the current-state section is authoritative.

## Current Project Status

The project is an existing single-college placement management system, not a multi-tenant product. Candidate, company, faculty, and placement-administrator accounts use role-based access within one institution. The latest implementation work completed the remaining faculty/admin portal work and corrected the backend application, moderation, and scoring flows.

### Original Six Development Steps

| Step | Work | Current status and evidence |
| --- | --- | --- |
| 1 | Update database models and migrations | **Complete.** Models include account/job moderation, application attribution, immutable application snapshots, and scoring lease fields. Startup applies additive migrations. A regression test verifies legacy application and job rows survive additions in a temporary SQLite database. |
| 2 | Implement placement and faculty backend services | **Complete.** Faculty profile, student, resume, job, and bulk-apply endpoints call placement services. |
| 3 | Add admin moderation and job endpoints | **Complete.** Admin routes cover student/company/faculty/job directories, company verification, job status moderation, bulk apply, scoring, user management, and audit history. |
| 4 | Update auth, candidate, and company checks | **Complete.** Public registration is limited to candidates and companies; current database roles and record ownership are checked; company verification is distinct from account bans; expired jobs and banned jobs receive the intended checks. |
| 5 | Build faculty and admin frontend views | **Complete.** Routes, navigation, protected views, faculty/admin pages, shared placement views, and API client methods are present in the React app. |
| 6 | Run backend tests and frontend build | **Complete.** Final verification in this documentation pass: backend **12 tests passed**; Vite production build **passed (1,632 modules transformed)**. |

### Features Implemented in the Latest Development Work

- Faculty and administrator dashboards and role-protected routes are connected to the existing Flask APIs.
- Trusted local CLI commands provision faculty and administrators; public registration cannot create either role.
- Companies can post jobs while unverified. Verification status remains visible and is not interpreted as an administrator ban. Administrators retain job moderation; companies cannot reopen an administrator-banned job.
- Individual and bulk applications capture a versioned candidate, contact, resume, and scoring snapshot at application time. Scoring and company review use that application's saved data. Later profile edits affect later applications only.
- Expired open jobs are discovered by a background polling thread started with the Flask app. Database leases, ownership tokens, failure state, and capped retry backoff prevent concurrent duplicate work and make failed work retryable.
- Candidate job lists and apply services reject expired jobs. Cosine scoring is recomputed from snapshot inputs; BM25 and cosine scores are normalized and combined for the eligible pool.
- Admin/faculty student, job, resume, and bulk-apply interfaces reuse shared placement components where appropriate.

### Important Bugs Addressed

- Blocked public administrator/faculty registration and made database role checks authoritative over stale token role data.
- Prevented company edits from clearing an administrator job ban.
- Separated unverified company status from company account bans and allowed unverified job posting.
- Corrected stale profile-derived cosine scoring and made bulk scoring use per-application snapshot data.
- Prevented expired jobs from being presented or applied to as open; added automatic expired-job scoring.
- Added immutable application-time snapshots for both individual and bulk applications.
- During this final migration review, added the missing nullable `application.profile_snapshot` migration for existing SQLite tables. Existing application rows remain present and legacy snapshots remain `NULL`; no attempt is made to invent historical data.

### Tests and Verification Evidence

- Backend command: `python -m unittest discover -s tests -v` from `backend/`.
- Final backend run: `python -m unittest discover -s tests -v` from `backend/` — **12 tests passed, 0 failures**. Tests intentionally log a simulated scoring failure and stale-lease conflict while checking retry and lease protection; these cases passed. The model loader also emitted an `embeddings.position_ids` compatibility note; it did not fail the run.
- Final frontend production run: Vite **6.4.6**, **1,632 modules transformed**, build passed. Output was written to a unique temporary directory and removed, leaving no generated bundle in the project.
- Static review of `App.jsx`, `Navbar.jsx`, `ProtectedRoute.jsx`, the API client, and backend route decorators found no obvious broken route or API path mismatch.
- The backend tests use temporary SQLite files and test clients. They do not reset or delete the project's database. The additive migration test uses synthetic legacy DB files in a temporary directory.
- A production bundle verifies module resolution and compilation, not browser-level behavior. Manual website testing is still needed.

### Current Architecture

- **Frontend:** React 19 + React Router 7 + Vite 6 single-page app. `src/App.jsx` registers role-guarded candidate, company, faculty, and admin pages; `src/api/client.js` calls the Flask API.
- **Backend:** Flask app factory, JWT authentication, Pydantic schemas, SQLAlchemy models, service layer, route blueprints, and LangGraph intake/scoring flows.
- **Database:** 12 SQLAlchemy tables use SQLite for local development and verification. One college is represented directly; there is no tenant model.
- **Scoring:** BM25 keyword score and cosine semantic similarity are normalized and combined at configured default weights of 0.5 each. FAISS is used for cosine similarity; embeddings use the configured local sentence-transformer with fallbacks.
- **Storage/integrations:** Uploaded resumes and imports use local filesystem storage. Optional integrations include Groq/OpenRouter parsing and GitHub fact gathering. The current storage provider does not implement S3.
- **Scheduler:** A daemon polling thread runs with Flask by default and coordinates workers through database leases. The app can disable it with `EXPIRED_JOB_SCORER_ENABLED=false`.

### Database and Migration Status

`init_db()` creates missing tables, then adds missing columns using additive `ALTER TABLE` statements. The application snapshot column is nullable for compatibility: existing records are preserved, but exact past profile versions cannot be recovered. The final regression test passed with an existing application still present after migration. The existing project database was not reset or migrated during this documentation task; test migrations target temporary databases only.

SQLite is the verified database. Although `DATABASE_URL` can point SQLAlchemy at another supported engine, the lightweight upgrade DDL has not been validated for PostgreSQL and includes SQLite-oriented type declarations. Do not treat PostgreSQL migration or production deployment as certified.

### Remaining Issues, Limitations, and Future Improvements

- Legacy applications cannot be reconstructed as true historical snapshots; they use the best available linked resume/current candidate fallback.
- The admin company directory shows account-ban state and backend ban APIs exist, but the current company-list UI has no ban/unban action.
- Uploaded files are local paths. Production deployment needs durable shared storage, backup/restore procedures, and a policy for missing files.
- The scheduler is an in-process daemon thread, not a separate queue/worker service. Database leases coordinate concurrent app instances, but production operation still needs monitoring, process/lifecycle validation, and operational alerting.
- PostgreSQL existing-database migrations, production WSGI/multi-process startup, and browser-based end-to-end workflows are not verified.
- Before production: replace development secrets, configure Fernet PII encryption, configure HTTPS and API proxying, test backups and restore, and review data retention/access policies.
- Next recommended work: manually test each role's website workflow, including file upload/preview, company verification/ban visibility, moderator job bans, individual and bulk snapshots after profile edits, and automatic scoring/retry behavior.

### Deployment Readiness

The project is **ready for local startup and the user's planned manual testing**, based on the backend test suite and frontend build. It should not be described as production-ready: production secrets, HTTPS/reverse proxy, durable file storage, operational monitoring, deployment process behavior, and non-SQLite migration validation remain to be completed.

---

## Executive Summary

Most AI screening tools rely on black-box Large Language Model (LLM) prompts to rank candidates—introducing hallucinations, inconsistent scoring, and data privacy risks.

Our architecture takes a **deterministic, fact-grounded approach**. Instead of letting an LLM make hiring decisions, we restrict the LLM strictly to structured text parsing. Candidate qualification, technical verification, and final ranking are driven by **verifiable database rules, live GitHub code analysis, and a reproducible hybrid search engine**. Every score is mathematically traceable, auditable, and compliant with strict data privacy standards.

---

## Core Architectural Pillars

* **Contact Redaction (Anti-Spam):** Regular expressions strip phone numbers, email addresses, and URLs before resume text is sent to LLM or embedding APIs, helping prevent spam and unsolicited outreach. Names are not filtered out.
* **Grounded in Verifiable Facts:** Candidate claims are cross-referenced against live GitHub repositories (languages, dependency graphs, and READMEs) rather than relying solely on self-reported resume text.
* **Deterministic & Reproducible:** Identical inputs yield identical rankings. Hard eligibility gates run via standard SQL queries, and candidate scoring relies on fixed mathematical formulas rather than probabilistic AI judgments.
* **Full Traceability:** Every candidate's final rank breaks down cleanly into auditable components: hard-filter pass/fail status, exact keyword match score, and semantic similarity score.

---

## System Architecture

To eliminate clutter, the pipeline is unified into a single end-to-end flow showing how both **Job Descriptions (JD)** and **Candidate Profiles** are structured, enriched, and matched deterministically.

```mermaid
flowchart TD
    %% Job Description Ingestion
    subgraph JD_Flow["Job Requirements Ingestion"]
        JD_Raw["Job Description (JD)"] --> JD_Parse["Structured JD Extraction"]
        JD_Parse --> DB_JD[("Relational DB: Hard Criteria & Skill Targets")]
    end

    %% Candidate Ingestion & Privacy
    subgraph Cand_Flow["1. Privacy & Fact Extraction"]
        Res["Candidate Resume (PDF/DOCX)"] --> Regex["Regex PII Redaction"]
        Regex -->|Isolated PII & GitHub URL| DB_PII[("Secure PII Vault")]
        Regex -->|Sanitized Text| LLM["LLM Schema Parser (Strict JSON)"]
        LLM --> DB_Cand[("Relational DB: Structured Candidate Profile")]
        
        DB_PII -->|GitHub Handle| GH["GitHub REST API (Languages, SBOM, README)"]
        GH --> DB_Cand
    end

    %% Deterministic Filtering
    subgraph Gate["2. Deterministic Gatekeeping"]
        DB_JD -->|CGPA, Grad Year, Experience| SQL_Filter{"SQL Eligibility Filter"}
        DB_Cand --> SQL_Filter
    end

    %% Hybrid Scoring
    subgraph Scoring["3. Reproducible Hybrid Ranking"]
        SQL_Filter -->|Qualified Pool Only| Embed["Embedding Model"]
        Embed --> VDB[("Vector Database")]
        
        DB_JD -->|Target Skills & Context| BM25["Keyword Search (BM25)"]
        DB_JD -->|JD Embedding| Cosine["Semantic Search (Cosine Similarity)"]
        
        VDB --> BM25
        VDB --> Cosine
        
        BM25 -->|50% Weight| Score["Normalized Hybrid Score"]
        Cosine -->|50% Weight| Score
        Score --> Rank["Auditable Ranked Shortlist"]
    end

    %% Styling
    classDef privacy fill:#FCE7F3,stroke:#DB2777,color:#831843,stroke-width:1.5px
    classDef db fill:#DCFCE7,stroke:#16A34A,color:#14532D,stroke-width:1.5px
    classDef logic fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A,stroke-width:1.5px
    classDef score fill:#FEF3C7,stroke:#D97706,color:#78350F,stroke-width:1.5px

    class Regex,DB_PII privacy
    class DB_JD,DB_Cand,VDB db
    class JD_Parse,LLM,GH,SQL_Filter,Embed logic
    class BM25,Cosine,Score,Rank score

```

---

## How It Works: Stage-by-Stage

### 1. Contact Redaction & Link Isolation

Resumes are converted to text and scanned with regular expressions to extract contact fields—specifically **phone numbers, email addresses, and URLs** (such as LinkedIn, personal websites, and GitHub links).

- **Spam & Outreach Protection:** Extracted contact details and URLs are stored separately from the text sent to external LLM and embedding APIs, reducing exposure of direct contact channels to spam or scraping.
- **Names Not Filtered:** Candidate names are not treated as a redaction target because names do not uniquely identify a person and regex rules produce false positives or misses on unstructured names.

### 2. Dual Structured Extraction (JD & Resume)

Both the incoming **Job Description** and the **sanitized resume** are parsed into strict, predefined JSON schemas and stored in a relational database:

* **Job Description Schema:** Separates mandatory hard constraints (minimum CGPA, graduation year, years of experience) from target technical skills and role context.
* **Candidate Schema:** Extracts verified academic metrics, employment timelines, and project histories without subjective LLM commentary.

### 3. Technical Fact-Grounding via GitHub

Using the isolated GitHub URL, the system queries the GitHub REST API to verify real-world engineering output:

- `https://api.github.com/graphql` (POST) — fetch user's own non-fork pinned repositories
- `https://api.github.com/users/{username}/repos?sort=pushed&direction=desc&per_page=30` (GET) — fallback non-fork repos by recent push
- `https://api.github.com/repos/{owner}/{repo}` (GET) — repo metadata
- `https://api.github.com/repos/{owner}/{repo}/languages` (GET) — language byte counts
- `https://api.github.com/repos/{owner}/{repo}/dependency-graph/sbom` (GET) — SBOM packages
- `https://api.github.com/repos/{owner}/{repo}/readme` (GET) — README content

If user resume contained specific project github urls, then only those will be used, or else github pinned repo top 3 will be used to extract above specified details.

**Authentication & Quota:** Authenticate requests with `Bearer` token (`GITHUB_TOKEN` / `GH_TOKEN` from environment/config) using standard GitHub REST and GraphQL endpoints.


### 4. Deterministic Gatekeeping (SQL Pre-Filtering)

Before any vector computation occurs, structured candidate records are queried against the structured JD constraints in the database. Candidates who do not meet mandatory thresholds (e.g., CGPA cutoffs or required pass-out year) are filtered out deterministically—cutting compute overhead and guaranteeing compliance with baseline hiring rules.

### 5. Reproducible Hybrid Scoring & Ranking

Qualified candidate profiles (combining sanitized resume text and verified GitHub metadata) are indexed into a Vector Database. When matched against the structured Job Description, the engine runs two parallel, normalized retrieval passes:

| Retrieval Method | Mechanism | What It Captures | Weight |
| --- | --- | --- | --- |
| **Keyword Search (BM25)** | Exact lexical & term-frequency matching against JD skill targets | Mandatory tech stacks, exact frameworks, and specific tools (e.g., `FastAPI`, `PostgreSQL`) | **50%** |
| **Semantic Search (Cosine)** | Dense vector similarity between JD context and candidate profile | Conceptual alignment and transferable experience across varied terminology | **50%** |

Both scores are min-max normalized to a $[0, 1]$ scale and combined into a deterministic final score:

$$S_{\text{final}} = 0.50 \cdot S_{\text{semantic}} + 0.50 \cdot S_{\text{BM25}}$$

---

## Why This Matters for Recruitment Operations

* **Audit & Compliance Ready:** If a stakeholder asks *why* Candidate A ranked above Candidate B, the system provides an exact breakdown of hard-filter eligibility, verified GitHub dependencies, keyword hit rates, and semantic similarity—eliminating "AI black-box" liability.
* **Bias Mitigation:** Because PII (names, emails, demographics) is stripped prior to structuring and vectorization, ranking algorithms evaluate candidates strictly on verifiable skills and qualifications.
* **Cost & Latency Efficiency:** Running deterministic SQL filters *before* embedding generation ensures compute resources are spent exclusively on eligible applicants.


## Frontend Solution
- Roles: Student/Candidate, Company, Admin/College

### Flow
- Landing Page
- Login/Register Page

- Seeker/Student/Candidate Portal
    - Job Listing Page - where candidate sees all listing avaialable and can apply.
    - Profile Page - Edit personal info for autofil later usecase.
    - Applied History Page

- Provider/Company
    - Profile page - complete your profile with details
    - Job posted by you - clicking on a job takes you to "view job posting" page
    - View Job Posting - where he can look at job details with edit option and can also view applicant list.
    - add new job posting

- Admin
    - Bulk Candidate creation option - upload csv/excel to directly register multiple new student account. Bulk job creation is not allowed.
    - Student/Candidate List - each entry should have two optins - view profile and view applications.
    - Company List - view profile, view postings.
    
    - Clicking on a student should take to application history page where all his application with status can be viewed
    - Cllicking on a company should take to job listing page where all jobs posted by the company should be visible



### Candidate Solution
- These are just suggestions and can be further changed to match the frontend solution provided earlier.

#### Database Schema
```
login - id, email, password, role, is_active

pii_vault - id, candidate_id, name, phone, github_url, linkedin_url
candidate - id, user_id, USN, college, cgpa, passout_year, experience, skills, default_resume_id

company - id, user_id, contact_person_id, company_name, website_url, location, type(startup/mnc), verified
contact_person_details - id, name, email, phone, designation

job_posting - id, company_id, role, requirement, target_skills, cgpa_cut_off, passout_year, experience, created_on, valid_till, status
application - id, candidate_id, job_id, resume_id, scoring_id, applied_on, eligible, ineligible_reason, status

application_scoring - id, application_id, bm25_score, cosine_score, hybrid_score, scored_at

document - id, candidate_id, blob_file, extracted_text, sanitized_text, parsed_data, github_data

bulk_import_log - id, admin_id, file_name, total_rows, created_count, failed_rows, created_on
audit_log - id, actor_id, entity_type, entity_id, action, created_on
```

### LLM Provider & Fallback Strategy

Use `openai/gpt-oss-20b` (or `openai/gpt-oss-120b`) on **Groq** as primary for fast structured JSON parsing, falling back to `openrouter/free` on **OpenRouter** when Groq rate-limits or errors. Both support OpenAI-compatible structured outputs so resume and JD extraction stays fast and schema-valid.

### Embedding Model Strategy

Use local `sentence-transformers/all-mpnet-base-v2` (768-d, 384 tokens) for semantic similarity on eligible, PII-stripped profiles + GitHub facts—it captures role and skill nuance better than `all-MiniLM-L6-v2` (384-d, 256 tokens, faster) without external API calls. Chunk text within the model's token limit (with small overlap) and aggregate chunk cosine scores deterministically before hybrid ranking.

### BM25 & Hybrid Finalization Strategy

Compute and store `cosine_score` when an application arrives, then run BM25 offline in `batch_scoring_service.py` after the deadline closes. BM25 depends on corpus-wide IDF across all eligible applicants, so waiting until the deadline freezes the pool for reproducible scores before min-max normalizing both metrics into $S_{\text{final}}$.


#### JSON Schema
```json
{
  "cgpa": 8.75,
  "college": "Example Institute of Technology",
  "passout_year": 2026,
  "programming_languages": ["Python", "TypeScript", "SQL"],
  "skills": ["FastAPI", "PostgreSQL", "React", "Docker"],
  "experience_years": 0.5,
  "project_github_urls": [
    "https://github.com/username/project-repo"
  ],
  "achievements": [
    "Finalist at Smart India Hackathon"
  ],
  "resume_formatted_text": "Sanitized structured summary of education, projects, and internships..."
}
```

#### Updated Project Structure
```
resume-screening/
├── backend/
│   ├── app.py                              # Flask app factory, CORS, JWT setup, blueprint registration
│   ├── config.py                           # Typed config loader (DB URI, PII vault key, GitHub token, weights)
│   ├── .env                                # Secrets, DB URI, HYBRID_WEIGHT_BM25=0.5, HYBRID_WEIGHT_COSINE=0.5
│   ├── requirements.txt
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py                         # User (id, email, password_hash, role, is_active, created_at)
│   │   ├── candidate.py                    # CandidateProfile, PIIVault, Document
│   │   ├── company.py                      # CompanyProfile, ContactPersonDetails
│   │   ├── job.py                          # JobPosting (min_cgpa, allowed_grad_years, min_exp_years, deadline, status)
│   │   ├── application.py                  # Application (eligible, ineligible_reason, recruiter_status) & ApplicationScore
│   │   └── admin.py                        # BulkImportJob & AuditLog
│   │
│   ├── schemas/                            # Pydantic / Marshmallow request & response validation
│   │   ├── auth_schema.py                  # Login, register, invite/password activation for bulk-imported students
│   │   ├── candidate_schema.py             # Resume autofill payload, profile update, application history view
│   │   ├── company_schema.py               # Company profile update, JD create/edit, ranked applicant response
│   │   └── admin_schema.py                 # Bulk CSV/XLSX import summary, student/company directory & drill-down views
│   │
│   ├── middleware/
│   │   ├── auth_guard.py                   # @require_auth & @require_role("candidate" | "company" | "admin")
│   │   └── error_handler.py                # Standardized JSON error responses & validation formatting
│   │
│   ├── providers/
│   │   ├── db_provider.py                  # SQLAlchemy session management & isolated PIIVault accessors
│   │   ├── storage_provider.py             # Local / S3 storage for uploaded resumes & admin CSV/Excel files
│   │   ├── llm_provider.py                 # Strict JSON schema parser (JD & sanitized resume) + embedding client
│   │   └── github_provider.py              # GitHub REST client (specific repo URLs or top 3 repos: languages, SBOM, README)
│   │
│   ├── retrievals/
│   │   ├── faiss_store.py                  # Per-job FAISS index build & cosine similarity search
│   │   ├── bm25_store.py                   # Per-job BM25 lexical index & keyword scoring
│   │   └── hybrid_ranker.py                # Safe min-max normalization (handles max==min) + 0.50 BM25 + 0.50 Cosine ranker
│   │
│   ├── graph/                              # LangGraph / deterministic orchestration pipelines
│   │   ├── state.py                        # TypedDict state (doc_id, sanitized_text, pii_ref, github_facts, scores)
│   │   ├── nodes/
│   │   │   ├── pii_filter_node.py          # Deterministic regex PII redaction & PIIVault storage
│   │   │   ├── parse_node.py               # Strict JSON extraction for resume autofill & JD hard criteria
│   │   │   ├── github_node.py              # Fetches GitHub URLs from PIIVault & verifies repos/SBOM/README (graceful fallback)
│   │   │   ├── eligibility_node.py         # Deterministic rule check (min_cgpa, allowed_grad_years, min_exp_years)
│   │   │   ├── vectorize_node.py           # Embeds eligible sanitized profile + verified GitHub summary
│   │   │   ├── retrieve_node.py            # Runs BM25 + FAISS search on eligible pool
│   │   │   └── rank_node.py                # Computes normalized hybrid score & persists ApplicationScore breakdown
│   │   ├── utils/
│   │   │   ├── text_utils.py               # PDF/DOCX extraction, cleaning, chunking
│   │   │   └── regex_patterns.py           # Deterministic PII & GitHub URL extraction rules
│   │   └── pipeline.py                     # Compiles `intake_graph` (upload/parse/GitHub) & `scoring_graph` (post-deadline)
│   │
│   ├── services/
│   │   ├── auth_service.py                 # Registration, login, JWT issuance, bulk-import account activation
│   │   ├── candidate_service.py            # Resume upload -> autofill, profile/PII CRUD, job apply, history + derived counts
│   │   ├── company_service.py              # Company profile CRUD, create/edit job postings, ranked applicants & status updates
│   │   ├── admin_service.py                # Student/company directories, cross-entity drill-downs, audit logs
│   │   ├── bulk_import_service.py          # Parses CSV/Excel, validates rows, creates student accounts & PIIVault entries
│   │   ├── eligibility_service.py          # Re-evaluates existing applications if JD cutoffs change & logs to AuditLog
│   │   └── batch_scoring_service.py        # Triggers `scoring_graph` on job deadline expiry or manual admin/company run
│   │
│   └── routes/
│       ├── auth_routes.py                  # POST /auth/register, /auth/login, /auth/activate, GET /auth/me
│       ├── candidate_routes.py             # GET /jobs, POST /jobs/:id/apply, POST /candidate/resume, GET/PUT /candidate/profile, GET /candidate/applications
│       ├── company_routes.py               # GET/PUT /company/profile, CRUD /company/jobs, GET /company/jobs/:id/applicants, PATCH /company/applications/:id/status
│       └── admin_routes.py                 # POST /admin/candidates/bulk, GET /admin/students, GET /admin/students/:id/applications, GET /admin/companies, GET /admin/companies/:id/jobs, POST /admin/jobs/:id/score
│
└── frontend/
    └── src/
        ├── api/
        │   └── client.js                   # Axios/fetch wrapper with JWT interceptor & typed endpoints
        ├── components/
        │   ├── ScoreBreakdownCard.jsx      # Renders BM25, Cosine, Hybrid score, GitHub SBOM & filter audit
        │   ├── FilterBar.jsx               # Search & filter controls for jobs, students, and applicants
        │   └── ProtectedRoute.jsx          # Role guard for candidate | company | admin
        ├── pages/
        │   ├── LandingPage.jsx
        │   ├── AuthPage.jsx                # Login / Register / Bulk-invite password setup
        │   ├── candidate/
        │   │   ├── JobListingsPage.jsx     # Browse open jobs & one-click apply with saved profile/resume
        │   │   ├── CandidateProfilePage.jsx # Upload resume for autofill + edit personal & academic fields
        │   │   └── AppliedHistoryPage.jsx  # View applied jobs, eligibility status, and recruiter status
        │   ├── company/
        │   │   ├── CompanyProfilePage.jsx  # Complete/edit company & contact person details
        │   │   ├── MyJobsPage.jsx          # List of jobs posted by the company
        │   │   ├── JobDetailPage.jsx       # View/edit JD + ranked applicant list with ScoreBreakdownCard
        │   │   └── NewJobPage.jsx          # Create job posting with hard cutoffs & target skills
        │   └── admin/
        │       ├── BulkImportPage.jsx      # CSV / Excel upload with row-level validation report
        │       ├── StudentsListPage.jsx    # Student directory + drill-down to StudentApplicationHistoryPage
        │       ├── StudentHistoryPage.jsx  # Admin view of a selected student's applications & statuses
        │       ├── CompaniesListPage.jsx   # Company directory + drill-down to CompanyJobsPage
        │       └── CompanyJobsPage.jsx     # Admin view of all jobs posted by a selected company
        └── App.jsx
```
