import React, { useState } from "react";
import { Link } from "react-router-dom";
import { Check } from "lucide-react";
import { useAuth } from "../context/AuthContext";

const SAMPLE_CONTACT = [
  ["Email", "aarav.sharma@example.com"],
  ["Phone", "+91 98765 43210"],
  ["GitHub", "github.com/example-aarav"],
];

export default function LandingPage() {
  const { user } = useAuth();
  const [scorerView, setScorerView] = useState(true);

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
        <div>
          <h1 className="landing-title">Judge the work, not the contact card</h1>
          <p className="landing-subtitle">
            VeritasScreen hides contact details, checks each job&rsquo;s cutoffs, and ranks resumes with a score
            you can take apart line by line.
          </p>
          <div className="landing-actions">
            <Link to={portalLink} className="btn btn-primary btn-lg">
              {user ? "Open your portal" : "Sign in or register"}
            </Link>
          </div>
        </div>

        <div className="glass-demo">
          <div className="segmented" role="group" aria-label="Choose whose view to show">
            <button type="button" aria-pressed={!scorerView} onClick={() => setScorerView(false)}>
              Placement cell sees
            </button>
            <button type="button" aria-pressed={scorerView} onClick={() => setScorerView(true)}>
              Scorer sees
            </button>
          </div>
          <article className={`sample-resume${scorerView ? " is-frosted" : ""}`} aria-live="polite">
            <h2>Aarav Sharma</h2>
            {SAMPLE_CONTACT.map(([label, value]) => (
              <p key={label} className="sample-contact">
                <span>{label}</span>
                <span className="sample-value">
                  <span aria-hidden={scorerView}>{value}</span>
                  <i>{scorerView ? "Hidden from scoring" : ""}</i>
                </span>
              </p>
            ))}
            <h3>Education</h3>
            <p>B.E. Computer Science, 2026. CGPA 8.75</p>
            <h3>Skills</h3>
            <div className="chips">
              {["Python", "FastAPI", "PostgreSQL", "Docker"].map((skill) => (
                <span key={skill} className="chip">{skill}</span>
              ))}
            </div>
            <footer>
              <Check size={15} /> Clears a 7.5 CGPA cutoff for the 2026 batch
            </footer>
            <p className="sample-note">Sample resume. The person is invented.</p>
          </article>
        </div>
      </section>

      <ol className="landing-steps">
        <li>
          <h3>Contact details come off first</h3>
          <p>Phone, email and links are stored separately before any language model reads the resume.</p>
        </li>
        <li>
          <h3>Cutoffs are plain rules</h3>
          <p>CGPA, batch and experience are checked against the job. A student who misses one is told which.</p>
        </li>
        <li>
          <h3>Every rank has a receipt</h3>
          <p>Keyword match and meaning match count equally, and GitHub evidence sits beside the score.</p>
        </li>
      </ol>
    </main>
  );
}
