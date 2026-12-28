import React from "react";
import { Link } from "react-router-dom";
import { Lock, GitBranch, Scale, ArrowRight } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function LandingPage() {
  const { user } = useAuth();

  const portalLink =
    user?.role === "candidate"
      ? "/candidate/jobs"
      : user?.role === "company"
      ? "/company/jobs"
      : user?.role === "faculty"
      ? "/faculty/students"
      : user?.role === "admin"
      ? "/admin/students"
      : "/auth";

  return (
    <main className="landing-shell">
      <section className="landing-hero">
        <div className="landing-eyebrow">Privacy-First Campus &amp; Tech Hiring</div>
        <h1 className="landing-title">Fair, Fact-Grounded Resume Screening</h1>
        <p className="landing-subtitle">
          Verify candidate skills from real code, enforce clear eligibility rules, and rank
          applicants transparently without black-box bias.
        </p>
        <div className="landing-actions">
          <Link to={portalLink} className="btn btn-primary btn-lg">
            {user ? "Open Portal" : "Get Started"} <ArrowRight size={17} />
          </Link>
          {!user && (
            <Link to="/auth" className="btn btn-secondary btn-lg">
              Activate Invite
            </Link>
          )}
        </div>
      </section>

      <section className="landing-pillars">
        <div className="landing-pillar">
          <div className="landing-pillar-icon">
            <Lock size={19} />
          </div>
          <h3>Private by Design</h3>
          <p>Personal contact details are isolated before resumes are parsed.</p>
        </div>

        <div className="landing-pillar">
          <div className="landing-pillar-icon">
            <GitBranch size={19} />
          </div>
          <h3>Code Verified</h3>
          <p>Claims are checked directly against candidate GitHub repositories.</p>
        </div>

        <div className="landing-pillar">
          <div className="landing-pillar-icon">
            <Scale size={19} />
          </div>
          <h3>Transparent Scores</h3>
          <p>Deterministic eligibility gates and reproducible applicant rankings.</p>
        </div>
      </section>
    </main>
  );
}
