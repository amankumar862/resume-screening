import React from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function ProtectedRoute({ allowedRoles, children }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="container">
        <div className="card">Loading session...</div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/auth" replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    const fallbackPath =
      user.role === "candidate"
        ? "/candidate/jobs"
        : user.role === "company"
        ? "/company/jobs"
        : user.role === "faculty"
        ? "/faculty/students"
        : "/admin/students";
    return <Navigate to={fallbackPath} replace />;
  }

  return children;
}
