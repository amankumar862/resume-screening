import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, getDemo } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function AuthPage() {
  const [mode, setMode] = useState("login"); // login | register | activate
  const [role, setRole] = useState("candidate");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [usn, setUsn] = useState("");
  const [semester, setSemester] = useState("");
  const [department, setDepartment] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [activationToken, setActivationToken] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [demo, setDemo] = useState(null);

  useEffect(() => {
    getDemo().then(setDemo);
  }, []);

  const { loginWithToken } = useAuth();
  const navigate = useNavigate();

  const redirectByRole = (userRole) => {
    if (userRole === "candidate") navigate("/candidate/jobs");
    else if (userRole === "company") navigate("/company/jobs");
    else if (userRole === "faculty") navigate("/faculty/students");
    else navigate("/admin/students");
  };

  const signInAsDemo = async (demoEmail) => {
    setError("");
    setSubmitting(true);
    try {
      const res = await api.login({ email: demoEmail, password: demo.password });
      const user = await loginWithToken(res.access_token, res.user);
      redirectByRole(user.role);
    } catch (err) {
      setError(err.message);
      setSubmitting(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      let res;
      if (mode === "login") {
        res = await api.login({ email, password });
      } else if (mode === "register") {
        res = await api.register({
          email,
          password,
          role,
          name: role === "candidate" ? name || undefined : undefined,
          usn: role === "candidate" ? usn || undefined : undefined,
          semester: role === "candidate" && semester ? Number(semester) : undefined,
          department: role === "candidate" ? department || undefined : undefined,
          company_name: role === "company" ? companyName || undefined : undefined,
        });
      } else {
        res = await api.activate({
          email,
          activation_token: activationToken,
          password,
        });
      }
      const user = await loginWithToken(res.access_token, res.user);
      redirectByRole(user.role);
    } catch (err) {
      setError(err.message || "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container" style={{ maxWidth: "520px", paddingTop: "2.5rem" }}>
      <div className="card">
        <div className="tabs">
          <button
            type="button"
            className={`tab-btn ${mode === "login" ? "active" : ""}`}
            onClick={() => { setMode("login"); setError(""); }}
          >
            Sign In
          </button>
          <button
            type="button"
            className={`tab-btn ${mode === "register" ? "active" : ""}`}
            onClick={() => { setMode("register"); setError(""); }}
          >
            Register
          </button>
          <button
            type="button"
            className={`tab-btn ${mode === "activate" ? "active" : ""}`}
            onClick={() => { setMode("activate"); setError(""); }}
          >
            Activate Invite
          </button>
        </div>

        {error && <div className="alert alert-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          {mode === "register" && (
            <div className="form-group">
              <label className="form-label">Account Role</label>
              <select className="select" value={role} onChange={(e) => setRole(e.target.value)}>
                <option value="candidate">Student / Candidate</option>
                <option value="company">Company / Recruiter</option>
              </select>
            </div>
          )}

          <div className="form-group">
            <label className="form-label">Email Address</label>
            <input
              type="email"
              className="input"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.edu"
            />
          </div>

          {mode === "register" && role === "candidate" && (
            <>
              <div className="form-group">
                <label className="form-label">Full Name</label>
                <input
                  type="text"
                  className="input"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Aarav Sharma"
                />
              </div>
              <div className="form-group">
                <label className="form-label">USN / Roll Number (Optional)</label>
                <input
                  type="text"
                  className="input"
                  value={usn}
                  onChange={(e) => setUsn(e.target.value)}
                  placeholder="1MS22CS001"
                />
              </div>
              <div className="grid grid-2">
                <div className="form-group">
                  <label className="form-label">Semester (Optional)</label>
                  <select className="select" value={semester} onChange={(e) => setSemester(e.target.value)}>
                    <option value="">Select Sem</option>
                    {[1, 2, 3, 4, 5, 6, 7, 8].map((s) => (
                      <option key={s} value={s}>Semester {s}</option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Department (Optional)</label>
                  <input
                    type="text"
                    className="input"
                    value={department}
                    onChange={(e) => setDepartment(e.target.value)}
                    placeholder="CSE"
                  />
                </div>
              </div>
            </>
          )}

          {mode === "register" && role === "company" && (
            <div className="form-group">
              <label className="form-label">Company Name</label>
              <input
                type="text"
                className="input"
                required
                value={companyName}
                onChange={(e) => setCompanyName(e.target.value)}
                placeholder="Acme Systems"
              />
            </div>
          )}

          {mode === "activate" && (
            <div className="form-group">
              <label className="form-label">Bulk-Import Activation Token</label>
              <input
                type="text"
                className="input mono"
                required
                value={activationToken}
                onChange={(e) => setActivationToken(e.target.value)}
                placeholder="Paste invite token from placement cell"
              />
            </div>
          )}

          <div className="form-group">
            <label className="form-label">
              {mode === "activate" ? "Set New Password" : "Password"}
            </label>
            <input
              type="password"
              className="input"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Minimum 6 characters"
            />
          </div>

          <button type="submit" className="btn btn-primary" style={{ width: "100%" }} disabled={submitting}>
            {submitting
              ? "Please wait..."
              : mode === "login"
              ? "Sign In"
              : mode === "register"
              ? "Create Account"
              : "Activate & Sign In"}
          </button>
        </form>

        {demo && mode === "login" && (
          <div className="demo-logins">
            <p>Demo mode: everyone here is invented. Sign in as</p>
            {demo.accounts.map((account) => (
              <button
                key={account.email}
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={submitting}
                onClick={() => signInAsDemo(account.email)}
              >
                {account.label}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
