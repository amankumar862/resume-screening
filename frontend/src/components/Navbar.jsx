import React, { useEffect, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  ShieldCheck,
  LogOut,
  Menu,
  X,
  Home,
  Briefcase,
  User,
  Clock,
  PlusCircle,
  Building2,
  History,
  Users,
  Upload,
  LogIn,
  GraduationCap,
  Send,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  // Close sliding sidebar on route change
  useEffect(() => {
    setSidebarOpen(false);
  }, [location.pathname]);

  // Close on Escape key
  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.key === "Escape") setSidebarOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const handleLogout = () => {
    setSidebarOpen(false);
    logout();
    navigate("/");
  };

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="topbar-left">
            <button
              type="button"
              className="menu-toggle-btn"
              onClick={() => setSidebarOpen((v) => !v)}
              aria-label="Toggle navigation menu"
              aria-expanded={sidebarOpen}
            >
              <Menu size={18} />
            </button>

            <Link to="/" className="brand">
              <span className="brand-badge">
                <ShieldCheck size={17} />
              </span>
              <span>VeritasScreen</span>
            </Link>
          </div>

          <div className="topbar-right">
            {user ? (
              <>
                <span className="user-pill">
                  <span style={{ fontWeight: 600, color: "var(--text)", textTransform: "capitalize" }}>
                    {user.role}
                  </span>
                  <span style={{ opacity: 0.45 }}>&bull;</span>
                  <span>{user.email}</span>
                </span>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={handleLogout}
                  title="Sign out"
                >
                  <LogOut size={14} /> Logout
                </button>
              </>
            ) : (
              <Link to="/auth" className="btn btn-primary btn-sm">
                Sign In
              </Link>
            )}
          </div>
        </div>
      </header>

      {/* Backdrop */}
      <div
        className={`sidebar-backdrop ${sidebarOpen ? "open" : ""}`}
        onClick={() => setSidebarOpen(false)}
      />

      {/* Sliding Sidebar */}
      <aside className={`sidebar-drawer ${sidebarOpen ? "open" : ""}`} aria-label="Sidebar Navigation">
        <div className="sidebar-header">
          <Link to="/" className="brand" onClick={() => setSidebarOpen(false)}>
            <span className="brand-badge">
              <ShieldCheck size={17} />
            </span>
            <span>VeritasScreen</span>
          </Link>
          <button
            type="button"
            className="menu-toggle-btn"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation menu"
          >
            <X size={18} />
          </button>
        </div>

        <nav className="sidebar-nav">
          <div className="sidebar-section-label">General</div>
          <NavLink to="/" end className="sidebar-link">
            <Home size={16} /> Home
          </NavLink>

          {!user && (
            <NavLink to="/auth" className="sidebar-link">
              <LogIn size={16} /> Sign In / Register
            </NavLink>
          )}

          {user?.role === "candidate" && (
            <>
              <div className="sidebar-section-label">Candidate</div>
              <NavLink to="/candidate/jobs" className="sidebar-link">
                <Briefcase size={16} /> Job Listings
              </NavLink>
              <NavLink to="/candidate/profile" className="sidebar-link">
                <User size={16} /> My Profile &amp; Resume
              </NavLink>
              <NavLink to="/candidate/applications" className="sidebar-link">
                <Clock size={16} /> Applied History
              </NavLink>
            </>
          )}

          {user?.role === "company" && (
            <>
              <div className="sidebar-section-label">Recruiting</div>
              <NavLink to="/company/jobs" end className="sidebar-link">
                <Briefcase size={16} /> Active Hiring
              </NavLink>
              <NavLink to="/company/history" className="sidebar-link">
                <History size={16} /> Hiring History
              </NavLink>
              <NavLink to="/company/jobs/new" className="sidebar-link">
                <PlusCircle size={16} /> Post New Job
              </NavLink>
              <NavLink to="/company/profile" className="sidebar-link">
                <Building2 size={16} /> Company Profile
              </NavLink>
            </>
          )}

          {user?.role === "faculty" && (
            <>
              <div className="sidebar-section-label">College / Faculty</div>
              <NavLink to="/faculty/students" className="sidebar-link">
                <GraduationCap size={16} /> Students (Sem-Wise)
              </NavLink>
              <NavLink to="/faculty/jobs" className="sidebar-link">
                <Briefcase size={16} /> All Jobs
              </NavLink>
              <NavLink to="/faculty/bulk-apply" className="sidebar-link">
                <Send size={16} /> Bulk Apply
              </NavLink>
              <NavLink to="/faculty/profile" className="sidebar-link">
                <User size={16} /> Faculty Profile
              </NavLink>
            </>
          )}

          {user?.role === "admin" && (
            <>
              <div className="sidebar-section-label">Placement Cell</div>
              <NavLink to="/admin/students" className="sidebar-link">
                <Users size={16} /> Students
              </NavLink>
              <NavLink to="/admin/faculty" className="sidebar-link">
                <GraduationCap size={16} /> Faculty
              </NavLink>
              <NavLink to="/admin/companies" className="sidebar-link">
                <Building2 size={16} /> Companies
              </NavLink>
              <NavLink to="/admin/jobs" className="sidebar-link">
                <Briefcase size={16} /> All Jobs
              </NavLink>
              <NavLink to="/admin/bulk-apply" className="sidebar-link">
                <Send size={16} /> Bulk Apply
              </NavLink>
              <NavLink to="/admin/bulk-import" className="sidebar-link">
                <Upload size={16} /> Bulk Import
              </NavLink>
            </>
          )}
        </nav>

        {user && (
          <div className="sidebar-footer">
            <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
              Signed in as <strong style={{ color: "var(--text)" }}>{user.email}</strong>
            </div>
            <button type="button" className="btn btn-secondary btn-sm" onClick={handleLogout}>
              <LogOut size={14} /> Sign Out
            </button>
          </div>
        )}
      </aside>
    </>
  );
}
