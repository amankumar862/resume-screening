import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import Backdrop from "./components/Backdrop";
import Navbar from "./components/Navbar";
import ProtectedRoute from "./components/ProtectedRoute";
import { AuthProvider, useAuth } from "./context/AuthContext";
import AuthPage from "./pages/AuthPage";
import LandingPage from "./pages/LandingPage";
import CompanyJobsPage from "./pages/admin/CompanyJobsPage";
import CompaniesListPage from "./pages/admin/CompaniesListPage";
import BulkImportPage from "./pages/admin/BulkImportPage";
import StudentHistoryPage from "./pages/admin/StudentHistoryPage";
import StudentsListPage from "./pages/admin/StudentsListPage";
import AppliedHistoryPage from "./pages/candidate/AppliedHistoryPage";
import CandidateProfilePage from "./pages/candidate/CandidateProfilePage";
import JobListingsPage from "./pages/candidate/JobListingsPage";
import CompanyProfilePage from "./pages/company/CompanyProfilePage";
import HiringHistoryPage from "./pages/company/HiringHistoryPage";
import JobDetailPage from "./pages/company/JobDetailPage";
import MyJobsPage from "./pages/company/MyJobsPage";
import NewJobPage from "./pages/company/NewJobPage";
import StudentsDirectoryView from "./pages/placement/StudentsDirectoryView";
import StudentDetailView from "./pages/placement/StudentDetailView";
import AllJobsView from "./pages/placement/AllJobsView";
import BulkApplyView from "./pages/placement/BulkApplyView";
import JobOverviewDetailView from "./pages/placement/JobOverviewDetailView";
import FacultyProfilePage from "./pages/faculty/FacultyProfilePage";
import AdminFacultyPage from "./pages/admin/AdminFacultyPage";
import AgilePage from "./pages/agile/AgilePage";

function Shell({ children }) {
  const { user } = useAuth();
  return <div className={user ? "shell shell-rail" : "shell"}>{children}</div>;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Backdrop />
        <Shell>
        <Navbar />
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/auth" element={<AuthPage />} />

          {/* Candidate Portal */}
          <Route
            path="/candidate/jobs"
            element={
              <ProtectedRoute allowedRoles={["candidate"]}>
                <JobListingsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/candidate/profile"
            element={
              <ProtectedRoute allowedRoles={["candidate"]}>
                <CandidateProfilePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/candidate/applications"
            element={
              <ProtectedRoute allowedRoles={["candidate"]}>
                <AppliedHistoryPage />
              </ProtectedRoute>
            }
          />

          {/* Company Portal */}
          <Route
            path="/company/profile"
            element={
              <ProtectedRoute allowedRoles={["company"]}>
                <CompanyProfilePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/company/jobs"
            element={
              <ProtectedRoute allowedRoles={["company"]}>
                <MyJobsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/company/history"
            element={
              <ProtectedRoute allowedRoles={["company"]}>
                <HiringHistoryPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/company/jobs/new"
            element={
              <ProtectedRoute allowedRoles={["company"]}>
                <NewJobPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/company/jobs/:jobId"
            element={
              <ProtectedRoute allowedRoles={["company"]}>
                <JobDetailPage />
              </ProtectedRoute>
            }
          />

          {/* Admin Portal */}
          <Route
            path="/admin/bulk-import"
            element={
              <ProtectedRoute allowedRoles={["admin"]}>
                <BulkImportPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/students"
            element={
              <ProtectedRoute allowedRoles={["admin"]}>
                <StudentsListPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/students/:studentId/applications"
            element={
              <ProtectedRoute allowedRoles={["admin"]}>
                <StudentHistoryPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/companies"
            element={
              <ProtectedRoute allowedRoles={["admin"]}>
                <CompaniesListPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/companies/:companyId/jobs"
            element={
              <ProtectedRoute allowedRoles={["admin"]}>
                <CompanyJobsPage />
              </ProtectedRoute>
            }
          />

          {/* Faculty Portal */}
          <Route
            path="/faculty/students"
            element={
              <ProtectedRoute allowedRoles={["faculty"]}>
                <StudentsDirectoryView portalRole="faculty" />
              </ProtectedRoute>
            }
          />
          <Route
            path="/faculty/students/:studentId"
            element={
              <ProtectedRoute allowedRoles={["faculty"]}>
                <StudentDetailView portalRole="faculty" />
              </ProtectedRoute>
            }
          />
          <Route
            path="/faculty/jobs"
            element={
              <ProtectedRoute allowedRoles={["faculty"]}>
                <AllJobsView portalRole="faculty" />
              </ProtectedRoute>
            }
          />
          <Route
            path="/faculty/jobs/:jobId"
            element={
              <ProtectedRoute allowedRoles={["faculty"]}>
                <JobOverviewDetailView portalRole="faculty" />
              </ProtectedRoute>
            }
          />
          <Route
            path="/faculty/bulk-apply"
            element={
              <ProtectedRoute allowedRoles={["faculty"]}>
                <BulkApplyView portalRole="faculty" />
              </ProtectedRoute>
            }
          />
          <Route
            path="/faculty/profile"
            element={
              <ProtectedRoute allowedRoles={["faculty"]}>
                <FacultyProfilePage />
              </ProtectedRoute>
            }
          />

          {/* Additional administrator workflows */}
          <Route
            path="/admin/faculty"
            element={
              <ProtectedRoute allowedRoles={["admin"]}>
                <AdminFacultyPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/jobs"
            element={
              <ProtectedRoute allowedRoles={["admin"]}>
                <AllJobsView portalRole="admin" />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/jobs/:jobId"
            element={
              <ProtectedRoute allowedRoles={["admin"]}>
                <JobOverviewDetailView portalRole="admin" />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/bulk-apply"
            element={
              <ProtectedRoute allowedRoles={["admin"]}>
                <BulkApplyView portalRole="admin" />
              </ProtectedRoute>
            }
          />
          <Route path="/admin/students/:studentId" element={<Navigate to="applications" replace />} />

          {/* Agile workspace */}
          <Route path="/agile" element={<Navigate to="/agile/board" replace />} />
          <Route
            path="/agile/:view"
            element={
              <ProtectedRoute allowedRoles={["admin", "faculty"]}>
                <AgilePage />
              </ProtectedRoute>
            }
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
        </Shell>
      </BrowserRouter>
    </AuthProvider>
  );
}
