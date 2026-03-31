/**
 * App.js - Main Router for DrainLoop
 * 
 * Routes:
 * / - Landing page with auth (login/register)
 * /dashboard - Creator dashboard (protected)
 * /drain/:slug - Public drain page (shareable link)
 * /session/:sessionId - Payment session page (public)
 * 
 * Auth callback is detected by checking URL hash for session_id
 */
import { useEffect } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route, useLocation } from "react-router-dom";
import { AuthProvider } from "@/contexts/AuthContext";
import { Toaster } from "sonner";
import ProtectedRoute from "@/components/ProtectedRoute";
import LandingPage from "@/pages/LandingPage";
import Dashboard from "@/pages/Dashboard";
import AdminPage from "@/pages/AdminPage";
import DrainPage from "@/pages/DrainPage";
import SessionPage from "@/pages/SessionPage";
import AuthCallback from "@/pages/AuthCallback";

/**
 * AppRouter handles route detection.
 * CRITICAL: Check URL hash for session_id SYNCHRONOUSLY during render
 * (not in useEffect) to prevent race conditions with auth checks.
 */
function AppRouter() {
  const location = useLocation();

  // Detect Google OAuth callback (session_id in URL hash)
  if (location.hash?.includes("session_id=")) {
    return <AuthCallback />;
  }

  return (
    <Routes>
      {/* Public routes */}
      <Route path="/" element={<LandingPage />} />
      <Route path="/drain/:slug" element={<DrainPage />} />
      <Route path="/session/:sessionId" element={<SessionPage />} />

      {/* Protected routes (require authentication) */}
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute>
            <Dashboard />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin"
        element={
          <ProtectedRoute>
            <AdminPage />
          </ProtectedRoute>
        }
      />
    </Routes>
  );
}

function App() {
  return (
    <div className="min-h-screen bg-slate-950">
      <BrowserRouter>
        <AuthProvider>
          <AppRouter />
          {/* Toast notifications - dark theme */}
          <Toaster
            theme="dark"
            position="top-right"
            toastOptions={{
              style: {
                background: "hsl(222, 47%, 7%)",
                border: "1px solid hsl(217, 33%, 17%)",
                color: "hsl(210, 40%, 98%)",
              },
            }}
          />
        </AuthProvider>
      </BrowserRouter>
    </div>
  );
}

export default App;
