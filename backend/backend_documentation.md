# Backend Documentation (`backend/`)

> **Companion to `../plan.md`**: `plan.md` contains the original product proposal and a current implementation-status section. This file documents the **actual implemented Flask + SQLAlchemy + LangGraph backend**—its modules, invariants, endpoints, pipelines, and extension points.

---

## 1. Tech Stack & Runtime Entrypoint

- **Framework**: Flask (`create_app` factory in `app.py`), Flask-CORS, Flask-JWT-Extended
- **ORM / DB**: SQLAlchemy 2.x (`providers/db_provider.py`), SQLite by default with foreign keys enabled. `DATABASE_URL` can select another SQLAlchemy database, but the existing-schema migration uses SQLite-oriented DDL and has not been validated for PostgreSQL upgrades.
- **Validation**: Pydantic v2 (`schemas/*.py`)
- **Orchestration**: LangGraph `StateGraph` (`graph/pipeline.py`)
- **Retrieval & Ranking**: Okapi BM25 (`retrievals/bm25_store.py`) + FAISS `IndexFlatIP` (`retrievals/faiss_store.py`) + min-max normalized hybrid ranker (`retrievals/hybrid_ranker.py`)
- **LLM & Embeddings**: Groq (`openai/gpt-oss-20b`) -> OpenRouter (`openrouter/free`) -> deterministic regex/keyword fallback (`providers/llm_provider.py`); local `SentenceTransformer` (`sentence-transformers/all-mpnet-base-v2` -> `sentence-transformers/all-MiniLM-L6-v2` -> deterministic SHA-256 hash projection fallback)
- **Server Start**: `python app.py` runs `127.0.0.1:5000` with `use_reloader=False`.
- **Health Check**: `GET /health` and `GET /api/health`.

---

## 2. Directory & Module Map

```text
backend/
├── app.py                        # create_app(database_url=None), scheduler startup, CORS, JWT, blueprints
├── config.py                     # Typed Config class loaded from .env
├── .env / .env.example           # Runtime secrets, DB URI, LLM/GitHub keys, hybrid weights
├── requirements.txt
│
├── models/                       # SQLAlchemy DeclarativeBase models
│   ├── __init__.py               # Base, utcnow(), exports all models
│   ├── user.py                   # User (__tablename__="login"): id, email, password_hash, role, is_active, activation_token
│   ├── candidate.py              # CandidateProfile ("candidate"), PIIVault ("pii_vault"), Document ("document")
│   ├── company.py                # CompanyProfile ("company"), ContactPersonDetails ("contact_person_details")
│   ├── faculty.py                # FacultyProfile ("faculty")
│   ├── job.py                    # JobPosting ("job_posting")
│   ├── application.py            # Application ("application"), ApplicationScore ("application_scoring")
│   └── admin.py                  # BulkImportJob ("bulk_import_log"), AuditLog ("audit_log")
│
├── schemas/                      # Pydantic v2 request/response & strict LLM JSON schemas
│   ├── auth_schema.py            # RegisterRequest, LoginRequest, ActivateAccountRequest (custom email validator)
│   ├── candidate_schema.py       # ParsedResumeSchema, CandidateProfileUpdateRequest, ApplyJobRequest
│   ├── company_schema.py         # ParsedJobSchema, ContactPersonSchema, CompanyProfileUpdateRequest, JobCreateRequest, JobUpdateRequest, ApplicationStatusUpdateRequest
│   ├── faculty_schema.py         # Faculty profile, bulk apply, student job-ban, and semester request validation
│   └── admin_schema.py           # Company verification, user ban, and job status request validation
│
├── middleware/
│   ├── auth_guard.py             # @require_auth, @require_role(*roles) -> sets g.current_user_id, g.current_user_role, g.current_user_email
│   └── error_handler.py          # AppError, UnauthorizedError (401), ForbiddenError (403), NotFoundError (404), ConflictError (409), Pydantic 422 handler
│
├── providers/
│   ├── db_provider.py            # get_engine, additive migrations, get_session, PII encryption accessors
│   ├── storage_provider.py       # StorageProvider -> uploads/resumes/ & uploads/imports/
│   ├── llm_provider.py           # LLMProvider (parse_resume, parse_job_description, embed_texts)
│   └── github_provider.py        # GitHubProvider (GraphQL pinned repos, REST recent repos, metadata, languages, SBOM, README)
│
├── retrievals/
│   ├── faiss_store.py            # compute_candidate_cosine, FaissJobStore.score_pool (IndexFlatIP over chunk embeddings)
│   ├── bm25_store.py             # BM25Store (Okapi BM25 k1=1.5, b=0.75), tokenize_technical, compute_matched_skills
│   └── hybrid_ranker.py          # min_max_normalize (max==min safe), combine_hybrid_scores (0.50 BM25 + 0.50 Cosine)
│
├── graph/
│   ├── state.py                  # IntakeState, ScoringState TypedDicts
│   ├── pipeline.py               # Compiles intake_graph & scoring_graph; build_jd_scoring_text, build_candidate_scoring_text
│   ├── utils/
│   │   ├── regex_patterns.py     # redact_pii_and_extract_contacts (strips emails, phones, URLs; preserves names & grades/years)
│   │   └── text_utils.py         # extract_text_from_bytes (PDF/DOCX/TXT), normalize_whitespace, chunk_text
│   └── nodes/
│       ├── pii_filter_node.py    # Runs redact_pii_and_extract_contacts -> sanitized_text + pii_contacts
│       ├── parse_node.py         # Calls LLMProvider.parse_resume on sanitized_text; attaches isolated github_project_urls
│       ├── github_node.py        # Calls GitHubProvider.verify_candidate_github using isolated URLs
│       ├── eligibility_node.py   # check_candidate_eligibility & eligibility_node
│       ├── vectorize_node.py     # Builds candidate_texts & computes missing cosine_raw via FaissJobStore
│       ├── retrieve_node.py      # Fits per-job BM25Store on eligible pool & computes matched_skills_map
│       └── rank_node.py          # Calls combine_hybrid_scores & enriches ranked_results with audit metadata
│
├── services/
│   ├── auth_service.py           # register_user, login_user, activate_bulk_account, get_current_user_details (bcrypt + JWT)
│   ├── candidate_service.py      # upload_and_parse_resume, get/update_candidate_profile, list_jobs_for_candidate, apply_to_job, get_candidate_applications
│   ├── company_service.py        # get/update_company_profile, create/list/get/update_job_posting, get_job_applicants_for_company, update_application_status
│   ├── eligibility_service.py    # reevaluate_job_applications (called when job cutoffs change; logs AuditLog)
│   ├── batch_scoring_service.py  # snapshot-based scoring, DB leases/retries, expired-job scoring
│   ├── application_snapshot.py   # immutable apply-time profile/resume/scoring inputs
│   ├── expired_job_scheduler.py  # non-blocking Flask background polling worker
│   ├── bulk_import_service.py    # import_candidates_from_file (CSV/XLSX -> User + CandidateProfile + PIIVault + BulkImportJob)
│   ├── faculty_service.py        # faculty profile reads/updates
│   ├── placement_service.py      # shared student/job views, moderation, resume access, and bulk applications
│   └── admin_service.py          # student/company/faculty/job administration, bulk-import logs, and audit logs
│
├── routes/
│   ├── auth_routes.py            # /api/auth/*
│   ├── candidate_routes.py       # /api/jobs*, /api/candidate/*
│   ├── company_routes.py         # /api/company/*
│   ├── admin_routes.py           # /api/admin/*
│   └── faculty_routes.py         # /api/faculty/*
│
├── scripts/
│   ├── provision_admin.py        # Trusted local administrator provisioning
│   └── provision_faculty.py      # Trusted local faculty provisioning
│
└── tests/
    └── test_end_to_end.py        # UnitPipelineTests & EndToEndApiTests (unittest)
```

---

## 3. Database Tables Structure

All 12 tables are defined via SQLAlchemy `Base` (`models/__init__.py`) and created on startup by `init_db()` (`Base.metadata.create_all`). SQLite enforces `PRAGMA foreign_keys=ON`.

```text
login (User)
 ├── 1:1 ──▶ candidate (CandidateProfile)
 │             ├── 1:1 ──▶ pii_vault (PIIVault)        [Isolated contacts & URLs]
 │             ├── 1:N ──▶ document (Document)         [Uploaded resumes + parsed/GitHub JSON]
 │             └── 1:N ──▶ application (Application)
 ├── 1:1 ──▶ company (CompanyProfile)
 │             ├── N:1 ──▶ contact_person_details (ContactPersonDetails)
 │             └── 1:N ──▶ job_posting (JobPosting)
 │                           └── 1:N ──▶ application (Application) ── 1:1 ──▶ application_scoring (ApplicationScore)
 ├── 1:1 ──▶ faculty (FacultyProfile)
 └── 1:N ──▶ bulk_import_log (BulkImportJob)
audit_log (AuditLog) [actor_id -> login.id logically]
```

### `login` (`models/user.py` -> `User`)
| Column | Type | Constraints / Default | Notes |
| --- | --- | --- | --- |
| `id` | `Integer` | PK, autoincrement | |
| `email` | `String(255)` | `UNIQUE`, `NOT NULL`, indexed | Stored lowercased |
| `password_hash` | `String(255)` | `NOT NULL` | bcrypt hash |
| `role` | `String(32)` | `NOT NULL`, indexed | `candidate` \| `company` \| `faculty` \| `admin` |
| `is_active` | `Boolean` | `NOT NULL`, default `True` | `False` for invite-pending bulk imports |
| `is_banned` | `Boolean` | `NOT NULL`, default `False`, indexed | Administrator account ban; separate from company verification |
| `ban_reason` | `String(255)` | nullable | Administrator account-ban reason |
| `activation_token` | `String(128)` | nullable, indexed | Cleared upon `/api/auth/activate` |
| `created_at` | `DateTime` | `NOT NULL`, default `utcnow` | |

### `candidate` (`models/candidate.py` -> `CandidateProfile`)
| Column | Type | Constraints / Default | Notes |
| --- | --- | --- | --- |
| `id` | `Integer` | PK, autoincrement | |
| `user_id` | `Integer` | FK -> `login.id` (`ON DELETE CASCADE`), `UNIQUE`, `NOT NULL` | |
| `usn` | `String(64)` | `UNIQUE`, nullable, indexed | University Seat / Roll Number |
| `college` | `String(255)` | nullable | |
| `department` | `String(128)` | nullable, indexed | Department used in faculty placement views |
| `semester` | `Integer` | nullable, indexed | Placement directory filter |
| `cgpa` | `Float` | nullable, indexed | Used by SQL gate |
| `passout_year` | `Integer` | nullable, indexed | Used by SQL gate |
| `experience_years` | `Float` | `NOT NULL`, default `0.0` | Used by SQL gate |
| `skills` | `JSON` | `NOT NULL`, default `[]` | List of skill strings |
| `programming_languages` | `JSON` | `NOT NULL`, default `[]` | List of language strings |
| `achievements` | `JSON` | `NOT NULL`, default `[]` | List of achievement strings |
| `resume_summary` | `Text` | nullable | Sanitized structured summary |
| `default_resume_id` | `Integer` | nullable | Latest/default `document.id` |
| `job_apply_banned` | `Boolean` | `NOT NULL`, default `False`, indexed | Placement restriction controlled by faculty/admin |
| `job_ban_reason` | `String(255)` | nullable | Reason for the candidate-specific application restriction |
| `job_banned_by` | `Integer` | nullable | Actor ID recorded for the restriction |
| `job_banned_at` | `DateTime` | nullable | Time of the restriction |
| `updated_at` | `DateTime` | `NOT NULL`, default/onupdate `utcnow` | |

### `pii_vault` (`models/candidate.py` -> `PIIVault`)
| Column | Type | Constraints / Default | Notes |
| --- | --- | --- | --- |
| `id` | `Integer` | PK, autoincrement | |
| `candidate_id` | `Integer` | FK -> `candidate.id` (`ON DELETE CASCADE`), `UNIQUE`, `NOT NULL` | |
| `name` | `String(255)` | nullable | |
| `phone` | `String(128)` | nullable | Fernet-encrypted (`enc:...`) if `PII_VAULT_KEY` is set |
| `email` | `String(255)` | nullable | Fernet-encrypted (`enc:...`) if `PII_VAULT_KEY` is set |
| `github_url` | `String(512)` | nullable | Read by `github_node` only |
| `linkedin_url` | `String(512)` | nullable | |
| `other_urls` | `JSON` | `NOT NULL`, default `[]` | Non-GitHub/LinkedIn extracted URLs |
| `updated_at` | `DateTime` | `NOT NULL`, default/onupdate `utcnow` | |

### `document` (`models/candidate.py` -> `Document`)
| Column | Type | Constraints / Default | Notes |
| --- | --- | --- | --- |
| `id` | `Integer` | PK, autoincrement | |
| `candidate_id` | `Integer` | FK -> `candidate.id` (`ON DELETE CASCADE`), `NOT NULL`, indexed | |
| `file_name` | `String(255)` | `NOT NULL` | Original uploaded filename |
| `blob_file` | `String(512)` | `NOT NULL` | Local filesystem path under `uploads/resumes/` |
| `extracted_text` | `Text` | nullable | Raw extracted text (excluded from default `to_dict`) |
| `sanitized_text` | `Text` | nullable | Regex PII-redacted text |
| `parsed_data` | `JSON` | nullable | `ParsedResumeSchema` output |
| `github_data` | `JSON` | nullable | Verified repos, languages, SBOM packages, README excerpts |
| `created_at` | `DateTime` | `NOT NULL`, default `utcnow` | |

### `contact_person_details` (`models/company.py` -> `ContactPersonDetails`)
| Column | Type | Constraints / Default | Notes |
| --- | --- | --- | --- |
| `id` | `Integer` | PK, autoincrement | |
| `name` | `String(255)` | `NOT NULL` | |
| `email` | `String(255)` | `NOT NULL` | |
| `phone` | `String(64)` | nullable | |
| `designation` | `String(128)` | nullable | |

### `company` (`models/company.py` -> `CompanyProfile`)
| Column | Type | Constraints / Default | Notes |
| --- | --- | --- | --- |
| `id` | `Integer` | PK, autoincrement | |
| `user_id` | `Integer` | FK -> `login.id` (`ON DELETE CASCADE`), `UNIQUE`, `NOT NULL` | |
| `contact_person_id` | `Integer` | FK -> `contact_person_details.id` (`ON DELETE SET NULL`), nullable | |
| `company_name` | `String(255)` | `NOT NULL` | |
| `website_url` | `String(512)` | nullable | |
| `location` | `String(255)` | nullable | |
| `company_type` | `String(64)` | nullable | e.g. `startup`, `mnc`, `enterprise` |
| `description` | `Text` | nullable | |
| `verified` | `Boolean` | `NOT NULL`, default `False` | Toggled by admin |
| `created_at` | `DateTime` | `NOT NULL`, default `utcnow` | |

### `faculty` (`models/faculty.py` -> `FacultyProfile`)
| Column | Type | Constraints / Default | Notes |
| --- | --- | --- | --- |
| `id` | `Integer` | PK, autoincrement | |
| `user_id` | `Integer` | FK -> `login.id` (`ON DELETE CASCADE`), `UNIQUE`, `NOT NULL` | One faculty profile per login |
| `name` | `String(255)` | nullable | |
| `employee_id` | `String(64)` | `UNIQUE`, nullable, indexed | |
| `college` | `String(255)` | nullable | Single institution context |
| `department` | `String(128)` | nullable, indexed | |
| `designation` | `String(128)` | nullable | |
| `phone` | `String(64)` | nullable | |
| `created_at`, `updated_at` | `DateTime` | `NOT NULL` | Creation and last-update timestamps |

### `job_posting` (`models/job.py` -> `JobPosting`)
| Column | Type | Constraints / Default | Notes |
| --- | --- | --- | --- |
| `id` | `Integer` | PK, autoincrement | |
| `company_id` | `Integer` | FK -> `company.id` (`ON DELETE CASCADE`), `NOT NULL`, indexed | |
| `role` | `String(255)` | `NOT NULL` | Job title |
| `requirement` | `Text` | `NOT NULL` | Full JD text |
| `target_skills` | `JSON` | `NOT NULL`, default `[]` | Used for BM25 & matched skills |
| `parsed_jd` | `JSON` | nullable | `ParsedJobSchema` output + `parse_provider` |
| `min_cgpa` | `Float` | `NOT NULL`, default `0.0` | Hard SQL cutoff |
| `allowed_grad_years` | `JSON` | `NOT NULL`, default `[]` | List of allowed `int` passout years |
| `min_exp_years` | `Float` | `NOT NULL`, default `0.0` | Hard SQL cutoff |
| `location` | `String(255)` | nullable | |
| `ctc` | `String(128)` | nullable | |
| `created_on` | `DateTime` | `NOT NULL`, default `utcnow` | |
| `valid_till` | `DateTime` | nullable | Application deadline |
| `status` | `String(32)` | `NOT NULL`, default `"open"`, indexed | `open` \| `closed` \| `scored` \| `banned` |
| `scoring_locked_at` | `DateTime` | nullable | Database lease preventing concurrent scoring |
| `scoring_lock_token` | `String(64)` | nullable | Lease ownership token; stale workers cannot overwrite a newer claim |
| `scoring_attempts` | `Integer` | `NOT NULL`, default `0` | Automatic expiry scoring attempts |
| `scoring_next_attempt_at` | `DateTime` | nullable | Retry backoff deadline after failure |
| `scoring_last_error` | `Text` | nullable | Most recent scoring failure for operator diagnosis |

### `application` (`models/application.py` -> `Application`)
Unique constraint: `uq_candidate_job (candidate_id, job_id)` — prevents duplicate applications per job.

| Column | Type | Constraints / Default | Notes |
| --- | --- | --- | --- |
| `id` | `Integer` | PK, autoincrement | |
| `candidate_id` | `Integer` | FK -> `candidate.id` (`ON DELETE CASCADE`), `NOT NULL`, indexed | |
| `job_id` | `Integer` | FK -> `job_posting.id` (`ON DELETE CASCADE`), `NOT NULL`, indexed | |
| `resume_id` | `Integer` | FK -> `document.id` (`ON DELETE SET NULL`), nullable | |
| `applied_on` | `DateTime` | `NOT NULL`, default `utcnow` | |
| `eligible` | `Boolean` | `NOT NULL`, default `False`, indexed | Deterministic gate outcome |
| `ineligible_reason` | `Text` | nullable | Semicolon-joined cutoff failure reasons |
| `status` | `String(32)` | `NOT NULL`, default `"applied"`, indexed | `applied` \| `shortlisted` \| `interview` \| `rejected` \| `hired` |
| `profile_snapshot` | `JSON` | nullable | Versioned immutable application-time candidate, PII, resume, and scoring snapshot |
| `applied_by_user_id` | `Integer` | FK -> `login.id` (`ON DELETE SET NULL`), nullable | Faculty/admin actor for bulk applications; candidate applies may leave this empty |
| `applied_by_role` | `String(32)` | nullable | Role that submitted the application |

### `application_scoring` (`models/application.py` -> `ApplicationScore`)
| Column | Type | Constraints / Default | Notes |
| --- | --- | --- | --- |
| `id` | `Integer` | PK, autoincrement | |
| `application_id` | `Integer` | FK -> `application.id` (`ON DELETE CASCADE`), `UNIQUE`, `NOT NULL` | |
| `bm25_raw` | `Float` | `NOT NULL`, default `0.0` | Raw Okapi BM25 score across eligible pool |
| `cosine_raw` | `Float` | `NOT NULL`, default `0.0` | Raw FAISS chunk cosine similarity |
| `bm25_score` | `Float` | `NOT NULL`, default `0.0` | Min-max normalized `[0, 1]` |
| `cosine_score` | `Float` | `NOT NULL`, default `0.0` | Min-max normalized `[0, 1]` |
| `hybrid_score` | `Float` | `NOT NULL`, default `0.0`, indexed | `w_bm25 * bm25_score + w_cosine * cosine_score` |
| `matched_skills` | `JSON` | `NOT NULL`, default `[]` | Exact hits from `job_posting.target_skills` |
| `github_evidence` | `JSON` | nullable | GitHub facts used during scoring |
| `eligibility_audit` | `JSON` | nullable | Per-gate pass/fail & actual vs required values |
| `scored_at` | `DateTime` | nullable | `None` until batch hybrid scoring finalizes |

### `bulk_import_log` (`models/admin.py` -> `BulkImportJob`)
| Column | Type | Constraints / Default | Notes |
| --- | --- | --- | --- |
| `id` | `Integer` | PK, autoincrement | |
| `admin_id` | `Integer` | FK -> `login.id` (`ON DELETE SET NULL`), nullable | |
| `file_name` | `String(255)` | `NOT NULL` | |
| `total_rows` | `Integer` | `NOT NULL`, default `0` | |
| `created_count` | `Integer` | `NOT NULL`, default `0` | |
| `failed_rows` | `Integer` | `NOT NULL`, default `0` | |
| `errors` | `JSON` | `NOT NULL`, default `[]` | List of `{ row, email, error }` |
| `created_on` | `DateTime` | `NOT NULL`, default `utcnow` | |

### `audit_log` (`models/admin.py` -> `AuditLog`)
| Column | Type | Constraints / Default | Notes |
| --- | --- | --- | --- |
| `id` | `Integer` | PK, autoincrement | |
| `actor_id` | `Integer` | nullable, indexed | User ID performing action |
| `entity_type` | `String(64)` | `NOT NULL`, indexed | e.g. `user`, `document`, `application`, `job_posting`, `company`, `bulk_import_log` |
| `entity_id` | `Integer` | nullable | Target row ID |
| `action` | `String(128)` | `NOT NULL` | e.g. `register`, `resume_upload_and_parse`, `apply_job`, `reevaluate_eligibility`, `batch_hybrid_scoring` |
| `details` | `JSON` | nullable | Structured event metadata |
| `created_on` | `DateTime` | `NOT NULL`, default `utcnow` | |

---

## 4. Core Invariants & Pipeline Behavior

### A. Privacy & PII Isolation Boundary
1. **Redaction (`graph/utils/regex_patterns.py`)**:
   - Strips **URLs**, **emails**, and **phone numbers** (replaced with `[REDACTED_URL]`, `[REDACTED_EMAIL]`, `[REDACTED_PHONE]`).
   - Phone validation rejects academic decimals (`8.75`) and year ranges (`2022-2026`).
   - **Candidate names are intentionally NOT filtered out.**
2. **Storage Isolation (`providers/db_provider.py`)**:
   - Contact details (`name`, `phone`, `email`, `github_url`, `linkedin_url`, `other_urls`) live strictly in `pii_vault`.
   - When `PII_VAULT_KEY` (Fernet key) is set, `phone` and `email` are encrypted at rest with an `enc:` prefix.
   - `parse_node` and `vectorize_node` / `retrieve_node` **never** read `PIIVault` contact fields—only `sanitized_text`, structured `CandidateProfile` fields, and `github_data`. `github_node` only receives GitHub URLs.

### B. Intake Pipeline (`intake_graph` in `graph/pipeline.py`)
Triggered by `candidate_service.upload_and_parse_resume`:
1. `extract_text_from_bytes`: PyMuPDF (`fitz`) -> `pdfplumber` fallback for PDF; `python-docx` -> stdlib `zipfile` + `word/document.xml` fallback for DOCX.
2. `pii_filter_node`: produces `sanitized_text` and `pii_contacts`.
3. `parse_node`: parses `sanitized_text` into `ParsedResumeSchema` (`cgpa`, `college`, `passout_year`, `programming_languages`, `skills`, `experience_years`, `project_github_urls`, `achievements`, `resume_formatted_text`).
4. `github_node`:
   - **Selection rule**: If resume text contained specific project repo URLs (`github.com/<owner>/<repo>`), **only those** (up to 5) are inspected. Otherwise, uses profile `github_url` to fetch top 3 non-fork pinned repos via GraphQL (`POST https://api.github.com/graphql`), falling back to recent non-fork repos (`GET /users/{username}/repos?sort=pushed&direction=desc&per_page=30`).
   - Per repo fetches: `/repos/{owner}/{repo}`, `/languages`, `/dependency-graph/sbom`, `/readme`.
   - Degrades gracefully if unauthenticated, rate-limited, or offline.
5. Service persists `Document`, updates `PIIVault`, and autofills `CandidateProfile` (`default_resume_id` updated).

### C. Deterministic Gatekeeping & Hybrid Scoring (`scoring_graph`)
1. **SQL Eligibility Gate (`check_candidate_eligibility` in `graph/nodes/eligibility_node.py`)**:
   - Checks `min_cgpa` (if `> 0`), `allowed_grad_years` (if non-empty), and `min_exp_years` (if `> 0`).
   - Evaluated on apply (`apply_to_job`), re-evaluated automatically on job cutoff edits (`eligibility_service.reevaluate_job_applications`), and verified again inside `scoring_graph`.
2. **Apply-Time Snapshot and Cosine**:
   - Each application captures candidate profile, PII (encrypted at rest when configured), selected resume contents/metadata, and scoring text before later profile edits can affect it.
   - Eligible applications compute initial `cosine_raw`; batch scoring always recalculates cosine against the current job description using the application-time snapshot.
3. **Batch Hybrid Finalization (`batch_scoring_service.run_batch_scoring_for_job`)**:
   - Invokes `scoring_graph`: `eligibility_node` -> `vectorize_node` -> `retrieve_node` -> `rank_node`.
   - Candidate scoring text (`build_candidate_scoring_text`) combines sanitized profile + `sanitized_text` + verified GitHub languages, SBOM packages, and README/repo summary.
   - `FaissJobStore` aggregates top-2 chunk cosine similarities (clamped `>= 0`).
   - `BM25Store` builds a per-job corpus across **only the frozen eligible pool** (`tokenize_technical` preserves `c++`, `c#`, `node.js`, etc.).
   - `combine_hybrid_scores` min-max normalizes both metrics to `[0, 1]` (if `max == min`, returns `1.0` when `> 0` else `0.0`) and computes:
     `hybrid_score = w_bm25 * bm25_score + w_cosine * cosine_score` (default `0.5 / 0.5`).
   - Deterministic tie-breaking: `(-hybrid_score, -bm25_score, -cosine_score, application_id)`.
   - Uses application-time data for eligibility and scores; marks eligible open jobs `scored` and writes `AuditLog`. Scoring never reopens an administrator-banned job.

### D. Expired-Job Scoring
- `create_app()` starts a daemon polling thread by default; it does not block requests and can be disabled with `EXPIRED_JOB_SCORER_ENABLED=false`.
- Workers query expired open jobs and claim each job with an atomic database lease. The ownership token prevents a stale worker from persisting results after another worker takes over.
- Failed jobs remain open, store the error, and retry with capped exponential backoff. A process restart resumes due work from the database.
- Configure the lease longer than the expected duration of a scoring batch; if it expires, the old worker cannot overwrite the newer claim.

### E. Account Provisioning, Verification, and Legacy Applications
- Public registration accepts only candidate and company roles. Faculty/admin accounts are provisioned locally with the scripts below; API permissions use the current database role, not the JWT role claim.
- Company verification and administrator bans are separate states. Unverified companies may post jobs; verification is shown independently to students and administrators.
- New applications use a versioned immutable snapshot. Existing records are preserved; their missing historical profile values cannot be reconstructed, so legacy review/scoring uses the best retained data (the linked resume where present, otherwise the current profile).

---

## 5. API Endpoints Reference

All `/api/*` routes (except `/api/auth/register`, `/api/auth/login`, `/api/auth/activate`, `/api/health`) require `Authorization: Bearer <jwt>`.

### Auth (`routes/auth_routes.py`, prefix `/api/auth`)
- `POST /register` — `{ email, password, role: "candidate"|"company", name?, company_name?, usn? }` -> `201 { access_token, user }`; elevated roles cannot self-register.
- `POST /login` — `{ email, password }` -> `200 { access_token, user }`
- `POST /activate` — `{ email, activation_token, password }` -> `200 { access_token, user }` (activates bulk-imported student)
- `GET /me` (`@require_auth`) -> `200` user details + `candidate_id` or `company_id`

### Candidate (`routes/candidate_routes.py`, `@require_role("candidate")`)
- `GET /api/jobs` — query params `search`, `company_id` -> `{ jobs }` (includes `already_applied`, `candidate_eligible_preview`, `candidate_ineligible_reason`)
- `POST /api/jobs/<job_id>/apply` — `{ resume_id? }` -> `201 { application }`
- `POST /api/candidate/resume` — `multipart/form-data` (`file`) -> `201 { document, profile, pii, parse_provider, github_facts }`
- `GET /api/candidate/profile` -> `200` profile + `pii` + `documents`
- `PUT /api/candidate/profile` -> `200` updated profile + `pii`
- `GET /api/candidate/applications` -> `200 { applications }` (with `job` and `score`)

### Company (`routes/company_routes.py`, prefix `/api/company`, `@require_role("company")`)
- `GET /profile`, `PUT /profile` — company & `contact_person` details
- `GET /jobs`, `POST /jobs` — list own jobs / create job (auto-parses JD via `LLMProvider.parse_job_description`)
- `GET /jobs/<job_id>`, `PUT /jobs/<job_id>` — view / edit job (changing cutoffs triggers `reevaluate_job_applications`)
- `GET /jobs/<job_id>/applicants` — query params `eligible=true|false`, `status` -> `{ applicants }` sorted by eligibility & hybrid score
- `POST /jobs/<job_id>/score` — runs `run_batch_scoring_for_job`
- `PATCH /applications/<application_id>/status` — `{ status: "applied"|"shortlisted"|"interview"|"rejected"|"hired" }`
- `GET /applications/<application_id>/resume` — return the resume attached to that application; `?download=1` downloads it

### Admin (`routes/admin_routes.py`, prefix `/api/admin`, `@require_role("admin")`)
- `POST /candidates/bulk` — `multipart/form-data` (`file` `.csv`/`.xlsx`) -> `201` import log + `invites` (`activation_token` list) + row `errors`
- `GET /bulk-imports` -> `{ imports }`
- `GET /students` — query params `search`, `passout_year` -> `{ students }` (with derived counts)
- `GET /students/<student_id>/applications` -> `{ student, applications }`
- `GET /companies` — query param `search` -> `{ companies }`
- `PATCH /companies/<company_id>/verify` -> `{ verified: bool }`
- `GET /companies/<company_id>/jobs` -> `{ company, jobs }`
- `GET /faculty` — list provisioned faculty
- `GET /jobs`, `GET /jobs/<job_id>` — view jobs and job/applicant detail for moderation
- `POST /jobs/<job_id>/bulk-apply` — submit selected student applications with individual immutable snapshots
- `PATCH /jobs/<job_id>/status` — administrator moderation; a company cannot remove a ban
- `DELETE /jobs/<job_id>` — delete a job through the admin service
- `POST /jobs/<job_id>/score` -> runs `run_batch_scoring_for_job`
- `PATCH /users/<user_id>/ban`, `DELETE /users/<user_id>` — ban/unban or remove a user account
- `DELETE /applications/<application_id>` — remove an application through the admin service
- `POST /jobs/score-expired` -> runs `score_expired_open_jobs()`
- `GET /audit-logs` -> `{ logs }`
- `GET /students/<student_id>/resume` and `GET /students/<student_id>/resumes/<doc_id>` — view or download student resume files (`?download=1`)

### Faculty (`routes/faculty_routes.py`, prefix `/api/faculty`, `@require_role("faculty")`)
- `GET /profile`, `PUT /profile` — view/update provisioned faculty profile
- `GET /students`, `GET /students/<student_id>` — placement directory and student details
- `GET /students/<student_id>/resume` and `GET /students/<student_id>/resumes/<doc_id>` — view or download student resume files (`?download=1`)
- `PATCH /students/<student_id>/job-ban`, `PATCH /students/<student_id>/semester` — update student placement controls and semester/department
- `GET /jobs`, `GET /jobs/<job_id>` — job and applicant views
- `POST /jobs/<job_id>/bulk-apply` — submit selected student applications with individual immutable snapshots

---

## 6. Configuration & Common Commands

- **Key `.env` variables** (`config.py`): `FLASK_ENV`, `SECRET_KEY`, `JWT_SECRET_KEY`, `JWT_EXPIRES_HOURS`, `DATABASE_URL`, `UPLOAD_DIR`, `PII_VAULT_KEY`, `GROQ_API_KEY`, `GROQ_MODEL`, `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `GITHUB_TOKEN` (or `GH_TOKEN`), `EMBEDDING_MODEL`, `EMBEDDING_FALLBACK_MODEL`, `EMBEDDING_CHUNK_WORDS`, `EMBEDDING_CHUNK_OVERLAP`, `HYBRID_WEIGHT_BM25`, `HYBRID_WEIGHT_COSINE`, and `CORS_ORIGINS`. Scheduler variables are `EXPIRED_JOB_SCORER_ENABLED`, `EXPIRED_JOB_SCORER_INTERVAL_SECONDS`, `EXPIRED_JOB_SCORER_LEASE_SECONDS`, `EXPIRED_JOB_SCORER_RETRY_BASE_SECONDS`, and `EXPIRED_JOB_SCORER_RETRY_MAX_SECONDS`. Defaults are in `.env.example`.
- **Important defaults**: development mode; JWT lifetime 24 hours; SQLite database named `resume_screening.db`; upload folder `backend/uploads/`; Groq model `openai/gpt-oss-20b`; OpenRouter fallback `openrouter/free`; embedding model `sentence-transformers/all-mpnet-base-v2` with `sentence-transformers/all-MiniLM-L6-v2` fallback; embedding chunks 260 words with 40-word overlap; BM25/cosine weights `0.5` each; CORS allows `localhost:5173` and `127.0.0.1:5173`. Scheduler defaults are enabled, 60-second polling, 900-second lease, and retries from 60 up to 3600 seconds. `MAX_CONTENT_LENGTH` is a code default of 16 MiB, not an environment variable.
- **Database path detail**: if `.env` is absent, `Config` uses an absolute SQLite path under `backend/`. The sample `.env.example` URI is relative; when launched from the documented `backend/` directory it also resolves to `backend/resume_screening.db`. Confirm `DATABASE_URL` before provisioning or launching against an existing database.
- **PII encryption**: `PII_VAULT_KEY` is a Fernet key. It is optional in local development; production should provide a valid key and retain it securely. If no valid key is available, the provider does not encrypt these fields.
- **Install backend dependencies**: from `backend/`, run `python -m pip install -r requirements.txt`.
- **Provision the first administrator**: from `backend/`, run `python -m scripts.provision_admin --email admin@example.edu`; the password is requested without echo.
- **Provision faculty**: run `python -m scripts.provision_faculty --email faculty@example.edu --name "Faculty Name" --department CSE`; the password is requested without echo.
- **Run API server**: from `backend/`, run `python app.py`.
- **Run frontend**: from `frontend/`, run `npm install` once, then `npm run dev`; Vite proxies `/api` to Flask on `127.0.0.1:5000`.
- **Run test suite**: from `backend/`, run `python -m unittest discover -s tests -v`.
- **Safe schema upgrades**: startup calls `create_all` for missing tables and then applies additive `ALTER TABLE ... ADD COLUMN` migrations. Existing application tables gain a nullable `profile_snapshot` JSON column; pre-existing applications remain intact and have `NULL` snapshots because their historical profile cannot be reconstructed. The job scheduler adds five scoring-state columns to `job_posting`. No migration drops tables, deletes rows, or fabricates historical data. Migration tests use temporary SQLite databases, not the project's database.

## 7. How a Backend Request Works

The request path is easiest to follow in this order:

1. The React app sends an HTTP request to `/api/...`. In local development Vite forwards it to Flask.
2. The matching blueprint in `routes/` parses the request. Protected routes use `@require_role(...)` before doing work.
3. Pydantic request schemas validate JSON input. Invalid input is returned as a client error rather than being passed directly into the database.
4. The route calls a function in `services/`. Services implement product rules such as ownership checks, application snapshots, eligibility, and moderation.
5. Services use `providers/db_provider.py` to open a SQLAlchemy session and read/write the models. The session commits on success and rolls back on an exception.
6. The route returns JSON (or a protected file response). `middleware/error_handler.py` converts known application and validation errors into consistent JSON error responses.

The database contains one institution's candidate, faculty, administrator, and company accounts. There is no tenant or college selector. Role checks and ownership checks are the access boundary.

## 8. Main Workflows and Business Rules

### Registration, accounts, and permissions

- `POST /api/auth/register` is public but only accepts `candidate` and `company`. It cannot create an administrator or faculty account.
- Create privileged accounts from a trusted local terminal using the provisioning scripts. For example, from `backend/`:
  - `python -m scripts.provision_admin --email admin@example.edu`
  - `python -m scripts.provision_faculty --email faculty@example.edu --name "Faculty Name" --department CSE`
- Login returns a JWT. Protected routes resolve the user's current role from the database, rather than trusting a potentially stale role claim in the token.
- `@require_role` checks the role; service methods also check record ownership where required (for example, a company can only edit its own job or review its own applicants).

### Company verification and job moderation

- A company may create jobs while unverified. `CompanyProfile.verified` records verification separately from `User.is_banned`.
- Student job listings and administrator company listings show verification status; a company being unverified does not mean that it is banned.
- Administrators control job moderation through the admin job endpoints. A company cannot change an administrator-banned job back to open.
- Administrator account bans are enforced separately from verification. Do not treat either field as a substitute for the other.

### Resume intake and applications

- Resume upload is handled by `POST /api/candidate/resume`. `StorageProvider` writes the original file under `UPLOAD_DIR/resumes/`; extraction and parsing populate the candidate document and profile.
- The intake pipeline extracts text from supported PDF, DOCX, and TXT files, isolates contact details in `PIIVault`, redacts email/phone/URLs from text used for parsing and matching, optionally gathers GitHub facts, then stores parsed results.
- An individual apply request (`POST /api/jobs/<job_id>/apply`) takes the candidate's current profile, contact details, and selected/default resume while processing the request. It stores a versioned `Application.profile_snapshot`, including scoring inputs and resume text/metadata, with that application.
- Bulk apply (`POST /api/admin/jobs/<job_id>/bulk-apply` or `/api/faculty/jobs/<job_id>/bulk-apply`) goes through the same snapshot creation path once per student. Each application gets a separate snapshot.
- Later edits to the live candidate profile do not rewrite existing application snapshots. A later application captures the updated values. Companies review the candidate and resume snapshot associated with each application; the original uploaded file remains stored separately for preview/download.
- Old applications receive a `NULL` snapshot from the additive migration. Their exact historical profile cannot be recreated, so the code uses the linked resume and best available retained candidate data as a compatibility fallback. New applications use the immutable snapshot.

### Eligibility and ranking

- Job listings and application services reject expired jobs; candidate-facing job lists contain currently open, unexpired jobs.
- Eligibility is checked against the job's minimum CGPA, allowed graduation years, and minimum experience. Faculty/admin bulk application can skip ineligible students according to the request.
- `scoring_graph` first applies deterministic eligibility checks, then computes BM25 lexical relevance and cosine semantic similarity. The cosine implementation uses FAISS inner-product search with normalized embeddings; the scoring service recomputes it from each application's saved scoring text rather than using stale profile-derived values.
- The configured hybrid weights default to 0.50 BM25 and 0.50 cosine. Each component is min-max normalized across the eligible pool; the ranker handles constant-score pools explicitly. `ApplicationScore` stores raw values, normalized values, matched skills, GitHub evidence, eligibility audit data, and score time.
- BM25 is evaluated over the eligible applicant pool when scoring runs, so the batch score uses one consistent corpus. Manual scoring remains available to the job owner and administrators; it is not required for expired jobs.

### Automatic expired-job scoring

- `create_app()` starts `services/expired_job_scheduler.py` as a daemon thread by default. It runs outside request handling, so scoring does not hold a Flask request open.
- The polling interval defaults to 60 seconds. Each cycle selects due expired jobs that are still open, then claims them using an atomic database lease stored on `job_posting`.
- A unique lock token is checked before scores are persisted. If a lease expires and another worker claims the job, the older worker cannot commit over the newer claim.
- A failed scoring attempt records the error and a next-retry time, then retries with capped exponential backoff (defaults: 60 seconds base, 3600 seconds maximum). A process restart resumes due work from the database.
- Successfully scored jobs transition from `open` to `scored`; banned or otherwise non-open jobs are not automatically reopened or rescored.
- The lease default is 900 seconds. Set it longer than the longest expected scoring batch. The polling worker is in-process; a deployment with multiple app processes may start multiple pollers, coordinated by the database leases.
- Disable it with `EXPIRED_JOB_SCORER_ENABLED=false`. No separate scheduler command is needed: start the normal Flask server and keep that process running.

## 9. Database and Files: Upgrade and Persistence Notes

- `init_db()` first creates missing tables, then checks existing tables and adds absent columns. It does not rebuild tables or reset the SQLite file.
- Current additive columns include role/account moderation fields, candidate department/semester and job-ban fields, application attribution fields plus `profile_snapshot`, and the five job-scoring lease/retry fields. Existing rows are preserved; nullable new snapshot fields remain empty for legacy applications.
- The regression tests construct temporary legacy databases and verify that job and application rows survive column additions. The real project database was not used for those tests.
- Uploaded resumes and import files are local filesystem files under `UPLOAD_DIR/resumes/` and `UPLOAD_DIR/imports/`. The provider does not implement S3. Back up the database and upload directory together; moving only the database can leave resume paths pointing to absent files.
- The models use SQLAlchemy types, but the lightweight migration DDL uses types such as `DATETIME`. SQLite is the verified development database. Before upgrading an existing PostgreSQL database, write/test dialect-specific migration handling; do not assume the SQLite migration is portable.

## 10. Run and Verify the Backend

From PowerShell at the project root:

```powershell
Set-Location "D:\project 3\M Project\backend"
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit `backend/.env` before production use. In particular, replace development signing secrets, confirm `DATABASE_URL`, configure any LLM/GitHub credentials you intend to use, and set a valid `PII_VAULT_KEY` if encrypting PII. Do not overwrite an existing `.env`. Provisioning commands use this same database configuration and call database initialization, so check the target DB before running them.

Provision each required administrator/faculty account once, not on every server start. Passwords are prompted without echo:

```powershell
python -m scripts.provision_admin --email admin@example.edu
python -m scripts.provision_faculty --email faculty@example.edu --name "Faculty Name" --department CSE
```

For regular backend startup (from `backend/`):

```powershell
python app.py
```

The provisioning commands are examples; create only the accounts you need. The Flask development server listens on `http://127.0.0.1:5000`. Check `http://127.0.0.1:5000/health` (or `/api/health`) for `{"status":"ok",...}`.

The expired-job worker starts with Flask when `EXPIRED_JOB_SCORER_ENABLED=true` (the default). To verify real work, keep the backend running and use a test job with a past deadline and `open` status. After the next polling cycle, its status should become `scored`, attempts should increase, and the scoring fields should be cleared. On failure it remains open and records `scoring_last_error` plus `scoring_next_attempt_at`. There is no dedicated scheduler health endpoint; use application logs and these database fields. Do not use a production job as a test.

## 11. Common Backend Troubleshooting

| Symptom | Checks |
| --- | --- |
| `Address already in use` on port 5000 | Stop the other local Flask process or identify its owner before changing ports. Vite's proxy target must match the Flask port. |
| Frontend reports a network/fetch error | Start Flask first, check `/health`, then confirm `vite.config.js` proxies `/api` to `127.0.0.1:5000`. |
| `401` or `403` responses | Sign in again; confirm the provisioned account is active and its current database role matches the route. A candidate/company cannot open faculty/admin routes. |
| Admin/faculty cannot register on `/auth` | This is intentional. Use the local `scripts.provision_admin` or `scripts.provision_faculty` command. |
| `no such column` after deploying updated code | Confirm the backend is pointed at the intended database and has completed startup migrations. Back up first; do not delete/recreate the database to clear the error. |
| Resume upload rejected | Check supported PDF/DOCX/TXT format, the configured 16 MB Flask request limit, writable `UPLOAD_DIR`, and disk space. |
| Resume record exists but file cannot be opened | Verify that the file still exists at the stored path and that the upload directory was moved/backed up with the DB. |
| Resume parsing or GitHub enrichment unavailable | Check the relevant API key/network access. The LLM provider has fallbacks; GitHub integration may have a lower unauthenticated quota. |
| Embedding model is slow on first use | The sentence-transformer model may need to download on its first run; ensure network/cache access or configure the fallback model. |
| Expired job stays open | Check `EXPIRED_JOB_SCORER_ENABLED`, process uptime, job status/deadline, lease timestamp, `scoring_next_attempt_at`, `scoring_last_error`, and worker logs. A future retry time or active lease can delay a retry. |
| Database migration fails on PostgreSQL | PostgreSQL existing-schema upgrades are not verified; the current lightweight DDL is SQLite-oriented. Back up and create a dialect-specific migration before deploying there. |
