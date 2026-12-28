import io
import os
import sqlite3
import sys
import tempfile
from threading import Event
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import Config
from graph.utils.regex_patterns import redact_pii_and_extract_contacts
from providers.db_provider import get_session, init_db, reset_engine
from providers.github_provider import GitHubProvider
from retrievals.hybrid_ranker import combine_hybrid_scores, min_max_normalize
from models import CompanyProfile, JobPosting, User, utcnow


class UnitPipelineTests(unittest.TestCase):
    def test_pii_redaction_preserves_names_and_grades(self):
        raw = (
            "Aarav Sharma\n"
            "Email: aarav.sharma@example.com | Phone: +91 98765-43210\n"
            "GitHub: https://github.com/aaravsharma/fastapi-grader\n"
            "LinkedIn: https://linkedin.com/in/aaravsharma\n"
            "B.E. Computer Science (2022-2026) | CGPA: 8.75/10\n"
            "Skills: Python, FastAPI, PostgreSQL, Docker"
        )
        res = redact_pii_and_extract_contacts(raw)
        sanitized = res["sanitized_text"]
        contacts = res["contacts"]

        self.assertIn("Aarav Sharma", sanitized)
        self.assertIn("2022-2026", sanitized)
        self.assertIn("8.75/10", sanitized)
        self.assertNotIn("aarav.sharma@example.com", sanitized)
        self.assertNotIn("98765-43210", sanitized)
        self.assertNotIn("github.com/aaravsharma", sanitized)
        self.assertNotIn("linkedin.com/in/aaravsharma", sanitized)
        self.assertIn("[REDACTED_EMAIL]", sanitized)
        self.assertIn("[REDACTED_PHONE]", sanitized)
        self.assertIn("[REDACTED_URL]", sanitized)
        self.assertEqual(contacts["emails"], ["aarav.sharma@example.com"])
        self.assertEqual(contacts["github_project_urls"], ["https://github.com/aaravsharma/fastapi-grader"])
        self.assertEqual(contacts["github_url"], "https://github.com/aaravsharma")
        self.assertEqual(contacts["linkedin_url"], "https://linkedin.com/in/aaravsharma")

    def test_github_uses_specific_project_urls_when_present(self):
        gh = GitHubProvider(token="test-token")
        with (
            patch.object(gh, "fetch_pinned_repos") as mock_pinned,
            patch.object(gh, "fetch_repo_details") as mock_details,
        ):
            mock_details.return_value = {
                "full_name": "user/specific-repo",
                "languages": {"Python": 5000},
                "sbom_packages": ["fastapi", "sqlalchemy"],
                "readme_excerpt": "FastAPI backend",
                "topics": ["api"],
                "verified": True,
            }
            facts = gh.verify_candidate_github(
                profile_url="https://github.com/user",
                project_urls=["https://github.com/user/specific-repo"],
            )
            mock_pinned.assert_not_called()
            mock_details.assert_called_once_with("user", "specific-repo")
            self.assertEqual(facts["selection_mode"], "resume_project_urls")
            self.assertEqual(facts["languages"], ["Python"])
            self.assertEqual(facts["sbom_packages"], ["fastapi", "sqlalchemy"])

    def test_github_falls_back_to_pinned_top_3(self):
        gh = GitHubProvider(token="test-token")
        with (
            patch.object(gh, "fetch_pinned_repos", return_value=[("user", "p1"), ("user", "p2"), ("user", "p3")]),
            patch.object(gh, "fetch_repo_details") as mock_details,
        ):
            mock_details.return_value = {
                "full_name": "user/repo",
                "languages": {"TypeScript": 1200},
                "sbom_packages": ["react"],
                "readme_excerpt": "UI app",
                "topics": [],
                "verified": True,
            }
            facts = gh.verify_candidate_github(profile_url="https://github.com/user", project_urls=[])
            self.assertEqual(facts["selection_mode"], "pinned_top_3")
            self.assertEqual(facts["verified_repo_count"], 3)

    def test_hybrid_ranker_min_max_and_determinism(self):
        self.assertEqual(min_max_normalize({1: 0.5, 2: 0.5}), {1: 1.0, 2: 1.0})
        self.assertEqual(min_max_normalize({1: 0.0, 2: 0.0}), {1: 0.0, 2: 0.0})

        ranked = combine_hybrid_scores(
            bm25_raw={1: 4.0, 2: 1.0},
            cosine_raw={1: 0.9, 2: 0.3},
            weight_bm25=0.5,
            weight_cosine=0.5,
        )
        self.assertEqual(ranked[0]["application_id"], 1)
        self.assertAlmostEqual(ranked[0]["hybrid_score"], 1.0)
        self.assertAlmostEqual(ranked[1]["hybrid_score"], 0.0)


class EndToEndApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test.db"
        Config.UPLOAD_DIR = Path(self.tmp_dir.name) / "uploads"
        reset_engine()

        from app import create_app

        self.app = create_app(f"sqlite:///{self.db_path.as_posix()}", start_scheduler=False)
        self.client = self.app.test_client()

    def tearDown(self):
        reset_engine()
        self.tmp_dir.cleanup()

    def _auth_header(self, token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    def test_authorization_uses_the_current_database_role(self):
        registration = self.client.post(
            "/api/auth/register",
            json={"email": "role-check@edu.in", "password": "password123", "role": "candidate"},
        )
        self.assertEqual(registration.status_code, 201)
        token = registration.get_json()["access_token"]
        user_id = registration.get_json()["user"]["id"]

        with get_session() as session:
            session.get(User, user_id).role = "admin"
        self.assertEqual(
            self.client.get("/api/admin/students", headers=self._auth_header(token)).status_code,
            200,
        )

        with get_session() as session:
            session.get(User, user_id).role = "candidate"
        self.assertEqual(
            self.client.get("/api/admin/students", headers=self._auth_header(token)).status_code,
            403,
        )

    def test_applying_does_not_hold_the_database_while_embedding(self):
        student = self.client.post(
            "/api/auth/register", json={"email": "slow@edu.in", "password": "password123", "role": "candidate"}
        ).get_json()
        self.client.post(
            "/api/auth/register",
            json={"email": "hr@firm.in", "password": "password123", "role": "company", "company_name": "Firm"},
        )
        with get_session() as session:
            company = session.query(CompanyProfile).one()
            job = JobPosting(company_id=company.id, role="Developer", requirement="Python", target_skills=["Python"])
            session.add(job)
            session.flush()
            job_id = job.id

        def embed_while_someone_else_writes(*_args):
            other = sqlite3.connect(self.db_path, timeout=0.2)
            try:
                other.execute("BEGIN IMMEDIATE")
                other.rollback()
            finally:
                other.close()
            return 0.5

        with patch("services.candidate_service.compute_candidate_cosine", side_effect=embed_while_someone_else_writes):
            response = self.client.post(
                f"/api/jobs/{job_id}/apply", json={}, headers=self._auth_header(student["access_token"])
            )
        self.assertIn(response.status_code, (200, 201), response.get_data(as_text=True))
        self.assertTrue(response.get_json()["application"]["eligible"])

    def test_full_recruitment_pipeline_and_admin_flows(self):
        # Administrator accounts cannot be created through public registration.
        public_admin_res = self.client.post(
            "/api/auth/register",
            json={"email": "admin@college.edu", "password": "SecureAdmin123!", "role": "admin"},
        )
        self.assertEqual(public_admin_res.status_code, 422)

        from services.auth_service import provision_admin_account

        provision_admin_account("admin@college.edu", "SecureAdmin123!")
        admin_res = self.client.post(
            "/api/auth/login",
            json={"email": "admin@college.edu", "password": "SecureAdmin123!"},
        )
        self.assertEqual(admin_res.status_code, 200)
        admin_token = admin_res.get_json()["access_token"]

        comp_res = self.client.post(
            "/api/auth/register",
            json={
                "email": "hr@acme.io",
                "password": "password123",
                "role": "company",
                "company_name": "Acme Systems",
            },
        )
        self.assertEqual(comp_res.status_code, 201)
        comp_token = comp_res.get_json()["access_token"]

        # Update company profile
        upd_comp = self.client.put(
            "/api/company/profile",
            headers=self._auth_header(comp_token),
            json={
                "company_name": "Acme Systems",
                "location": "Bengaluru",
                "company_type": "startup",
                "contact_person": {
                    "name": "Priya Nair",
                    "email": "priya@acme.io",
                    "designation": "Engineering Manager",
                },
            },
        )
        self.assertEqual(upd_comp.status_code, 200)

        # Create job posting
        job_res = self.client.post(
            "/api/company/jobs",
            headers=self._auth_header(comp_token),
            json={
                "role": "Backend Engineer",
                "requirement": "Looking for a Python developer experienced in FastAPI, PostgreSQL, and Docker.",
                "target_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
                "min_cgpa": 7.5,
                "allowed_grad_years": [2026],
                "min_exp_years": 0.0,
            },
        )
        self.assertEqual(job_res.status_code, 201)
        job_id = job_res.get_json()["job"]["id"]
        self.assertFalse(job_res.get_json()["job"]["company_verified"])

        # Register 3 candidates
        c1 = self.client.post(
            "/api/auth/register",
            json={"email": "c1@edu.in", "password": "password123", "role": "candidate", "name": "Alice", "usn": "USN001"},
        ).get_json()["access_token"]
        c2 = self.client.post(
            "/api/auth/register",
            json={"email": "c2@edu.in", "password": "password123", "role": "candidate", "name": "Bob", "usn": "USN002"},
        ).get_json()["access_token"]
        c3 = self.client.post(
            "/api/auth/register",
            json={"email": "c3@edu.in", "password": "password123", "role": "candidate", "name": "Charlie", "usn": "USN003"},
        ).get_json()["access_token"]

        public_faculty_res = self.client.post(
            "/api/auth/register",
            json={
                "email": "faculty@college.edu",
                "password": "SecureFaculty123!",
                "role": "faculty",
                "name": "Prof. Meera Rao",
                "department": "CSE",
            },
        )
        self.assertEqual(public_faculty_res.status_code, 422)
        from services.auth_service import provision_faculty_account

        provision_faculty_account(
            "faculty@college.edu",
            "SecureFaculty123!",
            name="Prof. Meera Rao",
            department="CSE",
        )
        faculty_res = self.client.post(
            "/api/auth/login",
            json={"email": "faculty@college.edu", "password": "SecureFaculty123!"},
        )
        self.assertEqual(faculty_res.status_code, 200)
        faculty_token = faculty_res.get_json()["access_token"]
        faculty_header = self._auth_header(faculty_token)
        self.assertEqual(self.client.get("/api/faculty/profile", headers=faculty_header).status_code, 200)
        self.assertEqual(
            self.client.put(
                "/api/faculty/profile",
                headers=faculty_header,
                json={"designation": "Placement Coordinator"},
            ).status_code,
            200,
        )
        faculty_students = self.client.get("/api/faculty/students", headers=faculty_header)
        self.assertEqual(faculty_students.status_code, 200)
        self.assertEqual(self.client.get("/api/faculty/jobs", headers=faculty_header).status_code, 200)

        candidate_admin_access = self.client.get("/api/admin/students", headers=self._auth_header(c1))
        self.assertEqual(candidate_admin_access.status_code, 403)

        candidate_jobs = self.client.get("/api/jobs", headers=self._auth_header(c1))
        self.assertEqual(candidate_jobs.status_code, 200)
        self.assertTrue(any(job["id"] == job_id for job in candidate_jobs.get_json()["jobs"]))

        # Upload resumes (mocking GitHubProvider network call for deterministic offline test)
        with patch("providers.github_provider.GitHubProvider.verify_candidate_github") as mock_gh:
            mock_gh.return_value = {
                "username": "alice",
                "selection_mode": "resume_project_urls",
                "requested_repo_count": 1,
                "verified_repo_count": 1,
                "repositories": [{"full_name": "alice/fastapi-pg", "verified": True}],
                "languages": ["Python", "SQL"],
                "sbom_packages": ["fastapi", "sqlalchemy", "psycopg2"],
                "verified_summary_text": "FastAPI PostgreSQL Docker microservice",
            }
            r1 = self.client.post(
                "/api/candidate/resume",
                headers=self._auth_header(c1),
                data={
                    "file": (
                        io.BytesIO(
                            b"Alice\nEmail: alice@secret.com\nPhone: +91 9876543210\n"
                            b"https://github.com/alice/fastapi-pg\n"
                            b"Example Institute of Technology\nCGPA: 8.9/10\nPassout: 2026\n"
                            b"1 year experience building FastAPI, PostgreSQL, Docker services in Python."
                        ),
                        "alice_resume.txt",
                    )
                },
                content_type="multipart/form-data",
            )
            self.assertEqual(r1.status_code, 201)
            r1_json = r1.get_json()
            self.assertIn("[REDACTED_EMAIL]", r1_json["document"]["sanitized_text"])
            self.assertEqual(r1_json["profile"]["cgpa"], 8.9)
            self.assertEqual(r1_json["profile"]["passout_year"], 2026)

            mock_gh.return_value = {
                "username": "bob",
                "selection_mode": "none",
                "requested_repo_count": 0,
                "verified_repo_count": 0,
                "repositories": [],
                "languages": ["Java"],
                "sbom_packages": [],
                "verified_summary_text": "Spring Boot desktop utility",
            }
            r2 = self.client.post(
                "/api/candidate/resume",
                headers=self._auth_header(c2),
                data={
                    "file": (
                        io.BytesIO(
                            b"Bob\nEmail: bob@secret.com\nCGPA: 8.2/10\nPassout: 2026\n"
                            b"Skills: Java, Spring Boot, HTML, CSS"
                        ),
                        "bob_resume.txt",
                    )
                },
                content_type="multipart/form-data",
            )
            self.assertEqual(r2.status_code, 201)

        # Candidate 3 has low CGPA (6.5) -> should fail SQL eligibility gate
        self.client.put(
            "/api/candidate/profile",
            headers=self._auth_header(c3),
            json={"cgpa": 6.5, "passout_year": 2026, "skills": ["Python", "FastAPI"]},
        )

        # All 3 candidates apply
        a1 = self.client.post(f"/api/jobs/{job_id}/apply", headers=self._auth_header(c1), json={})
        a2 = self.client.post(f"/api/jobs/{job_id}/apply", headers=self._auth_header(c2), json={})
        a3 = self.client.post(f"/api/jobs/{job_id}/apply", headers=self._auth_header(c3), json={})
        self.assertEqual(a1.status_code, 201)
        self.assertTrue(a1.get_json()["application"]["eligible"])
        self.assertTrue(a2.get_json()["application"]["eligible"])
        self.assertFalse(a3.get_json()["application"]["eligible"])
        self.assertIn("CGPA 6.50 below cutoff 7.50", a3.get_json()["application"]["ineligible_reason"])

        # Later candidate edits and resume uploads must not change the submitted snapshot.
        with patch("providers.github_provider.GitHubProvider.verify_candidate_github") as mock_gh:
            mock_gh.return_value = {
                "username": "alice",
                "selection_mode": "none",
                "requested_repo_count": 0,
                "verified_repo_count": 0,
                "repositories": [],
                "languages": [],
                "sbom_packages": [],
                "verified_summary_text": "Later resume",
            }
            later_resume = self.client.post(
                "/api/candidate/resume",
                headers=self._auth_header(c1),
                data={"file": (io.BytesIO(b"Alicia\nCGPA: 5.0\nSkills: Rust"), "later_resume.txt")},
                content_type="multipart/form-data",
            )
            self.assertEqual(later_resume.status_code, 201)
        profile_update = self.client.put(
            "/api/candidate/profile",
            headers=self._auth_header(c1),
            json={"cgpa": 5.0, "skills": ["Rust"], "name": "Alicia Updated"},
        )
        self.assertEqual(profile_update.status_code, 200)

        # Run batch hybrid scoring twice -> verify deterministic identical rankings
        score1 = self.client.post(f"/api/company/jobs/{job_id}/score", headers=self._auth_header(comp_token))
        self.assertEqual(score1.status_code, 200)
        s1_data = score1.get_json()
        self.assertEqual(s1_data["eligible_count"], 2)
        self.assertEqual(s1_data["ineligible_count"], 1)

        score2 = self.client.post(f"/api/company/jobs/{job_id}/score", headers=self._auth_header(comp_token))
        self.assertEqual(score1.get_json()["ranked_results"], score2.get_json()["ranked_results"])

        # Inspect company applicants endpoint
        applicants_res = self.client.get(
            f"/api/company/jobs/{job_id}/applicants",
            headers=self._auth_header(comp_token),
        )
        self.assertEqual(applicants_res.status_code, 200)
        applicants = applicants_res.get_json()["applicants"]
        self.assertEqual(len(applicants), 3)
        # Rank #1 must be Alice (c1)
        self.assertEqual(applicants[0]["candidate"]["pii"]["name"], "Alice")
        self.assertEqual(applicants[0]["candidate"]["cgpa"], 8.9)
        self.assertIn("FastAPI", applicants[0]["candidate"]["skills"])
        self.assertEqual(applicants[0]["resume_summary"]["file_name"], "alice_resume.txt")
        self.assertGreater(applicants[0]["score"]["hybrid_score"], applicants[1]["score"]["hybrid_score"])
        self.assertIn("FastAPI", applicants[0]["score"]["matched_skills"])
        self.assertTrue(applicants[0]["resume_summary"]["has_file"])

        # Company can fetch Alice's uploaded resume file
        alice_app_id = applicants[0]["id"]
        resume_file_res = self.client.get(
            f"/api/company/applications/{alice_app_id}/resume",
            headers=self._auth_header(comp_token),
        )
        self.assertEqual(resume_file_res.status_code, 200)
        self.assertIn(b"Alice", resume_file_res.data)
        resume_file_res.close()

        # Admin Bulk Import CSV + Account Activation
        csv_bytes = (
            b"email,name,usn,college,cgpa,passout_year,skills\n"
            b"bulk1@edu.in,Bulk Student,USN900,Tech Inst,8.4,2026,\"Python, React\"\n"
            b"invalid-email,Bad Row,USN901,Tech Inst,8.0,2026,Java\n"
        )
        bulk_res = self.client.post(
            "/api/admin/candidates/bulk",
            headers=self._auth_header(admin_token),
            data={"file": (io.BytesIO(csv_bytes), "students.csv")},
            content_type="multipart/form-data",
        )
        self.assertEqual(bulk_res.status_code, 201)
        bulk_data = bulk_res.get_json()
        self.assertEqual(bulk_data["created_count"], 1)
        self.assertEqual(bulk_data["failed_rows"], 1)
        invite_token = bulk_data["invites"][0]["activation_token"]

        # Activate bulk-imported student account
        act_res = self.client.post(
            "/api/auth/activate",
            json={"email": "bulk1@edu.in", "activation_token": invite_token, "password": "newpassword123"},
        )
        self.assertEqual(act_res.status_code, 200)
        invited_student_token = act_res.get_json()["access_token"]

        second_job_res = self.client.post(
            "/api/company/jobs",
            headers=self._auth_header(comp_token),
            json={
                "role": "Frontend Engineer",
                "requirement": "React and TypeScript development",
                "target_skills": ["React", "TypeScript"],
                "min_cgpa": 0,
                "allowed_grad_years": [2026],
                "min_exp_years": 0,
            },
        )
        self.assertEqual(second_job_res.status_code, 201)
        second_job_id = second_job_res.get_json()["job"]["id"]
        second_individual_apply = self.client.post(
            f"/api/jobs/{second_job_id}/apply",
            headers=self._auth_header(c1),
            json={},
        )
        self.assertEqual(second_individual_apply.status_code, 201)
        students_before_bulk = self.client.get("/api/admin/students", headers=self._auth_header(admin_token))
        imported_student = next(
            student for student in students_before_bulk.get_json()["students"] if student["usn"] == "USN900"
        )
        bulk_apply_res = self.client.post(
            f"/api/admin/jobs/{second_job_id}/bulk-apply",
            headers=self._auth_header(admin_token),
            json={"student_ids": [imported_student["id"]]},
        )
        self.assertEqual(bulk_apply_res.status_code, 200)
        self.assertEqual(bulk_apply_res.get_json()["applied_count"], 1)

        bulk_profile_update = self.client.put(
            "/api/candidate/profile",
            headers=self._auth_header(invited_student_token),
            json={"cgpa": 4.0, "skills": ["Changed after application"], "name": "Changed Name"},
        )
        self.assertEqual(bulk_profile_update.status_code, 200)
        bulk_job_detail = self.client.get(
            f"/api/admin/jobs/{second_job_id}",
            headers=self._auth_header(admin_token),
        )
        bulk_applicant = next(
            applicant for applicant in bulk_job_detail.get_json()["applicants"]
            if applicant["candidate"]["usn"] == "USN900"
        )
        self.assertEqual(bulk_applicant["candidate"]["cgpa"], 8.4)
        self.assertEqual(bulk_applicant["candidate"]["pii"]["name"], "Bulk Student")
        self.assertIn("React", bulk_applicant["candidate"]["skills"])
        updated_individual_applicant = next(
            applicant for applicant in bulk_job_detail.get_json()["applicants"]
            if applicant["candidate"]["usn"] == "USN001"
        )
        self.assertEqual(updated_individual_applicant["candidate"]["cgpa"], 5.0)
        self.assertEqual(updated_individual_applicant["candidate"]["pii"]["name"], "Alicia Updated")
        self.assertEqual(updated_individual_applicant["resume_summary"]["file_name"], "later_resume.txt")

        expired_job_res = self.client.post(
            "/api/company/jobs",
            headers=self._auth_header(comp_token),
            json={
                "role": "Expired Role",
                "requirement": "This role has an expired application deadline",
                "target_skills": [],
                "min_cgpa": 0,
                "allowed_grad_years": [],
                "min_exp_years": 0,
                "valid_till": "2020-01-01T00:00:00",
            },
        )
        self.assertEqual(expired_job_res.status_code, 201)
        expired_job_id = expired_job_res.get_json()["job"]["id"]
        listed_jobs = self.client.get("/api/jobs", headers=self._auth_header(c1)).get_json()["jobs"]
        self.assertFalse(any(job["id"] == expired_job_id for job in listed_jobs))
        expired_individual_apply = self.client.post(
            f"/api/jobs/{expired_job_id}/apply",
            headers=self._auth_header(c1),
            json={},
        )
        self.assertEqual(expired_individual_apply.status_code, 400)
        expired_bulk_apply = self.client.post(
            f"/api/faculty/jobs/{expired_job_id}/bulk-apply",
            headers=faculty_header,
            json={"student_ids": [imported_student["id"]]},
        )
        self.assertEqual(expired_bulk_apply.status_code, 400)

        # Admin directory & drill-downs
        students_res = self.client.get("/api/admin/students", headers=self._auth_header(admin_token))
        self.assertEqual(students_res.status_code, 200)
        self.assertEqual(len(students_res.get_json()["students"]), 4)

        companies_res = self.client.get("/api/admin/companies", headers=self._auth_header(admin_token))
        self.assertEqual(companies_res.status_code, 200)
        self.assertEqual(len(companies_res.get_json()["companies"]), 1)
        faculty_admin_res = self.client.get("/api/admin/faculty", headers=self._auth_header(admin_token))
        self.assertEqual(faculty_admin_res.status_code, 200)
        self.assertEqual(len(faculty_admin_res.get_json()["faculty"]), 1)
        comp_id = companies_res.get_json()["companies"][0]["id"]

        comp_jobs_res = self.client.get(
            f"/api/admin/companies/{comp_id}/jobs",
            headers=self._auth_header(admin_token),
        )
        self.assertEqual(comp_jobs_res.status_code, 200)
        self.assertEqual(len(comp_jobs_res.get_json()["jobs"]), 3)

        ban_res = self.client.patch(
            f"/api/admin/jobs/{job_id}/status",
            headers=self._auth_header(admin_token),
            json={"status": "banned"},
        )
        self.assertEqual(ban_res.status_code, 200)
        reopen_res = self.client.put(
            f"/api/company/jobs/{job_id}",
            headers=self._auth_header(comp_token),
            json={"status": "open"},
        )
        self.assertEqual(reopen_res.status_code, 403)


class ExpiredJobScoringTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "scheduler-test.db"
        reset_engine()
        from app import create_app

        self.app = create_app(f"sqlite:///{self.db_path.as_posix()}", start_scheduler=False)

    def tearDown(self):
        reset_engine()
        self.tmp_dir.cleanup()

    def _create_expired_job(self, suffix: str) -> int:
        with get_session() as session:
            user = User(email=f"company-{suffix}@test.invalid", password_hash="unused", role="company")
            session.add(user)
            session.flush()
            company = CompanyProfile(user_id=user.id, company_name=f"Company {suffix}")
            session.add(company)
            session.flush()
            job = JobPosting(
                company_id=company.id,
                role=f"Role {suffix}",
                requirement="A test job",
                target_skills=[],
                min_cgpa=0,
                allowed_grad_years=[],
                min_exp_years=0,
                status="open",
                valid_till=utcnow() - timedelta(minutes=1),
            )
            session.add(job)
            session.flush()
            return job.id

    def test_expired_jobs_are_claimed_once_and_failures_are_deferred_for_retry(self):
        from services.batch_scoring_service import score_expired_open_jobs

        success_job_id = self._create_expired_job("success")
        with patch(
            "services.batch_scoring_service.scoring_graph.invoke",
            return_value={"ineligible_applicants": [], "ranked_results": []},
        ):
            results = score_expired_open_jobs()
        self.assertEqual([item["job_id"] for item in results], [success_job_id])
        with get_session() as session:
            job = session.get(JobPosting, success_job_id)
            self.assertEqual(job.status, "scored")
            self.assertEqual(job.scoring_attempts, 1)
            self.assertIsNone(job.scoring_locked_at)
        self.assertEqual(score_expired_open_jobs(), [])

        failed_job_id = self._create_expired_job("failure")
        with patch(
            "services.batch_scoring_service.scoring_graph.invoke",
            side_effect=RuntimeError("temporary scoring failure"),
        ):
            failed_results = score_expired_open_jobs()
        self.assertEqual(failed_results[0]["status"], "retry_scheduled")
        with get_session() as session:
            job = session.get(JobPosting, failed_job_id)
            self.assertEqual(job.status, "open")
            self.assertEqual(job.scoring_attempts, 1)
            self.assertIsNone(job.scoring_locked_at)
            self.assertIsNotNone(job.scoring_next_attempt_at)
            self.assertIn("temporary scoring failure", job.scoring_last_error)
        self.assertEqual(score_expired_open_jobs(), [])

    def test_running_scheduler_processes_expired_jobs_automatically(self):
        from services.expired_job_scheduler import start_expired_job_scheduler, stop_expired_job_scheduler

        self.app.config["EXPIRED_JOB_SCORER_INTERVAL_SECONDS"] = 1
        job_id = self._create_expired_job("automatic")
        invoked = Event()

        def score_once(_state):
            invoked.set()
            return {"ineligible_applicants": [], "ranked_results": []}

        with patch("services.batch_scoring_service.scoring_graph.invoke", side_effect=score_once):
            start_expired_job_scheduler(self.app)
            self.assertTrue(invoked.wait(5), "scheduler did not automatically trigger expired-job scoring")
            stop_expired_job_scheduler(self.app)

        with get_session() as session:
            self.assertEqual(session.get(JobPosting, job_id).status, "scored")

    def test_scoring_never_overwrites_an_administrator_job_ban(self):
        from services.batch_scoring_service import _claim_job_for_scoring, run_batch_scoring_for_job

        job_id = self._create_expired_job("banned")
        lock_token = _claim_job_for_scoring(job_id, automatic=False)
        with get_session() as session:
            job = session.get(JobPosting, job_id)
            job.status = "banned"
        with patch("services.batch_scoring_service.scoring_graph.invoke") as invoke:
            result = run_batch_scoring_for_job(
                job_id,
                lock_acquired=True,
                lock_token=lock_token,
                automatic=True,
            )
        invoke.assert_not_called()
        self.assertTrue(result["skipped"])
        with get_session() as session:
            job = session.get(JobPosting, job_id)
            self.assertEqual(job.status, "banned")
            self.assertIsNone(job.scoring_locked_at)
            self.assertIsNone(job.scoring_lock_token)

    def test_expired_lease_owner_cannot_overwrite_a_newer_claim(self):
        from config import Config
        from middleware.error_handler import ConflictError
        from services.batch_scoring_service import _claim_job_for_scoring, run_batch_scoring_for_job

        job_id = self._create_expired_job("lease-takeover")
        stale_token = _claim_job_for_scoring(job_id, automatic=False)
        with get_session() as session:
            job = session.get(JobPosting, job_id)
            job.scoring_locked_at = utcnow() - timedelta(seconds=Config.EXPIRED_JOB_SCORER_LEASE_SECONDS + 1)
        current_token = _claim_job_for_scoring(job_id, automatic=True)
        self.assertNotEqual(stale_token, current_token)

        with patch(
            "services.batch_scoring_service.scoring_graph.invoke",
            return_value={"ineligible_applicants": [], "ranked_results": []},
        ):
            with self.assertRaises(ConflictError):
                run_batch_scoring_for_job(
                    job_id,
                    lock_acquired=True,
                    lock_token=stale_token,
                )

        with get_session() as session:
            job = session.get(JobPosting, job_id)
            self.assertEqual(job.scoring_lock_token, current_token)
            self.assertIsNotNone(job.scoring_locked_at)
            self.assertEqual(job.status, "open")


class AdditiveMigrationTests(unittest.TestCase):
    def test_application_snapshot_migration_preserves_existing_application_rows(self):
        tmp_dir = tempfile.TemporaryDirectory()
        db_path = Path(tmp_dir.name) / "legacy_application.db"
        try:
            connection = sqlite3.connect(db_path)
            connection.execute(
                """
                CREATE TABLE application (
                    id INTEGER PRIMARY KEY,
                    candidate_id INTEGER NOT NULL,
                    job_id INTEGER NOT NULL,
                    resume_id INTEGER,
                    applied_on DATETIME NOT NULL,
                    eligible BOOLEAN NOT NULL DEFAULT 0,
                    ineligible_reason TEXT,
                    status VARCHAR(32) NOT NULL DEFAULT 'applied'
                )
                """
            )
            connection.execute(
                "INSERT INTO application "
                "(id, candidate_id, job_id, applied_on, eligible, status) "
                "VALUES (81, 5, 12, '2025-01-02 00:00:00', 1, 'applied')"
            )
            connection.commit()
            connection.close()

            reset_engine()
            init_db(f"sqlite:///{db_path.as_posix()}")
            connection = sqlite3.connect(db_path)
            row = connection.execute(
                "SELECT candidate_id, job_id, status, profile_snapshot "
                "FROM application WHERE id = 81"
            ).fetchone()
            connection.close()

            self.assertEqual(row, (5, 12, "applied", None))
        finally:
            reset_engine()
            tmp_dir.cleanup()

    def test_scheduler_migration_preserves_existing_job_rows(self):
        tmp_dir = tempfile.TemporaryDirectory()
        db_path = Path(tmp_dir.name) / "legacy.db"
        try:
            connection = sqlite3.connect(db_path)
            connection.execute(
                """
                CREATE TABLE job_posting (
                    id INTEGER PRIMARY KEY,
                    company_id INTEGER NOT NULL,
                    role VARCHAR(255) NOT NULL,
                    requirement TEXT NOT NULL,
                    target_skills JSON NOT NULL DEFAULT '[]',
                    parsed_jd JSON,
                    min_cgpa FLOAT NOT NULL DEFAULT 0,
                    allowed_grad_years JSON NOT NULL DEFAULT '[]',
                    min_exp_years FLOAT NOT NULL DEFAULT 0,
                    location VARCHAR(255),
                    ctc VARCHAR(128),
                    created_on DATETIME NOT NULL,
                    valid_till DATETIME,
                    status VARCHAR(32) NOT NULL DEFAULT 'open'
                )
                """
            )
            connection.execute(
                "INSERT INTO job_posting (id, company_id, role, requirement, created_on, status) "
                "VALUES (73, 3, 'Legacy role', 'Existing posting', '2025-01-01 00:00:00', 'open')"
            )
            connection.commit()
            connection.close()

            reset_engine()
            init_db(f"sqlite:///{db_path.as_posix()}")
            with get_session() as session:
                job = session.get(JobPosting, 73)
                self.assertEqual(job.role, "Legacy role")
                self.assertEqual(job.scoring_attempts, 0)
                self.assertIsNone(job.scoring_locked_at)
                self.assertIsNone(job.scoring_lock_token)
        finally:
            reset_engine()
            tmp_dir.cleanup()

if __name__ == "__main__":
    unittest.main()
