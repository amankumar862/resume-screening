import React, { useEffect, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  Briefcase,
  Building2,
  Clock,
  GraduationCap,
  History,
  LogOut,
  Menu,
  Moon,
  Pause,
  Play,
  PlusCircle,
  Send,
  ShieldCheck,
  SquareKanban,
  Sun,
  Upload,
  User,
  Users,
  X,
} from "lucide-react";
import { getDemo } from "../api/client";
import { useAuth } from "../context/AuthContext";

const LINKS = {
  candidate: [
    ["/candidate/jobs", "Open jobs", Briefcase],
    ["/candidate/profile", "Profile and resume", User],
    ["/candidate/applications", "My applications", Clock],
  ],
  company: [
    ["/company/jobs", "Active hiring", Briefcase, true],
    ["/company/history", "Hiring history", History],
    ["/company/jobs/new", "Post a job", PlusCircle],
    ["/company/profile", "Company profile", Building2],
  ],
  faculty: [
    ["/faculty/students", "Students", GraduationCap],
    ["/faculty/jobs", "All jobs", Briefcase],
    ["/faculty/bulk-apply", "Bulk apply", Send],
    ["/agile", "Agile workspace", SquareKanban],
    ["/faculty/profile", "My profile", User],
  ],
  admin: [
    ["/admin/students", "Students", Users],
    ["/admin/faculty", "Faculty", GraduationCap],
    ["/admin/companies", "Companies", Building2],
    ["/admin/jobs", "All jobs", Briefcase],
    ["/admin/bulk-apply", "Bulk apply", Send],
    ["/admin/bulk-import", "Bulk import", Upload],
    ["/agile", "Agile workspace", SquareKanban],
  ],
};

function Brand() {
  return (
    <Link to="/" className="brand">
      <span className="brand-badge">
        <ShieldCheck size={17} />
      </span>
      VeritasScreen
    </Link>
  );
}

/** A two-state display setting, kept on <html data-*> so CSS and the 3D scene can both react. */
function useRootSetting(name, fallback, other) {
  const [value, setValue] = useState(document.documentElement.dataset[name] || fallback);
  const next = value === fallback ? other : fallback;
  const toggle = () => {
    document.documentElement.dataset[name] = next;
    setValue(next);
    try {
      localStorage.setItem(`vs_${name}`, next);
    } catch {
      // Private browsing: the choice lasts for this visit only.
    }
  };
  return [value, toggle];
}

function DisplayToggles() {
  const [theme, toggleTheme] = useRootSetting("theme", "dark", "light");
  const [motion, toggleMotion] = useRootSetting("motion", "on", "off");
  const themeLabel = `Switch to ${theme === "dark" ? "light" : "dark"} theme`;
  const motionLabel = `${motion === "on" ? "Pause" : "Play"} background motion`;
  return (
    <>
      <button type="button" className="menu-toggle-btn" onClick={toggleMotion} aria-label={motionLabel} title={motionLabel}>
        {motion === "on" ? <Pause size={15} /> : <Play size={15} />}
      </button>
      <button type="button" className="menu-toggle-btn" onClick={toggleTheme} aria-label={themeLabel} title={themeLabel}>
        {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
      </button>
    </>
  );
}

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const [demo, setDemo] = useState(false);

  useEffect(() => {
    getDemo().then((info) => setDemo(Boolean(info)));
  }, []);

  useEffect(() => setOpen(false), [pathname]);

  useEffect(() => {
    const onKeyDown = (event) => event.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  return (
    <>
      <header className="topbar">
        <div className="topbar-left">
          {user && (
            <button
              type="button"
              className="menu-toggle-btn"
              onClick={() => setOpen(true)}
              aria-label="Open navigation"
              aria-expanded={open}
            >
              <Menu size={18} />
            </button>
          )}
          <Brand />
        </div>
        <div className="topbar-right">
          <DisplayToggles />
          {!user && (
            <Link to="/auth" className="btn btn-primary btn-sm">
              Sign in
            </Link>
          )}
        </div>
      </header>

      {user && (
        <>
          <div className={`sidebar-backdrop${open ? " open" : ""}`} onClick={() => setOpen(false)} />
          <aside className={`sidebar-drawer${open ? " open" : ""}`} aria-label="Main navigation">
            <div className="sidebar-header">
              <Brand />
              <button
                type="button"
                className="menu-toggle-btn sidebar-close"
                onClick={() => setOpen(false)}
                aria-label="Close navigation"
              >
                <X size={18} />
              </button>
            </div>
            <nav className="sidebar-nav">
              {(LINKS[user.role] || []).map(([to, label, Icon, end]) => (
                <NavLink key={to} to={to} end={Boolean(end)} className="sidebar-link">
                  <Icon size={17} /> {label}
                </NavLink>
              ))}
            </nav>
            <div className="sidebar-footer">
              <div className="sidebar-user">
                <strong>{user.name || user.company_name || user.email}</strong>
                <span>{user.role}{demo && ", sample data"}</span>
              </div>
              <DisplayToggles />
              <button type="button" className="menu-toggle-btn" onClick={handleLogout} aria-label="Sign out" title="Sign out">
                <LogOut size={16} />
              </button>
            </div>
          </aside>
        </>
      )}
    </>
  );
}
