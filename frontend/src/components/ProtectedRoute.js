/**
 * ProtectedRoute - Auth guard component
 * 
 * Shows loading spinner while checking auth,
 * redirects to landing page if not authenticated.
 */
import { Navigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import { Loader2 } from "lucide-react";

export default function ProtectedRoute({ children }) {
  const { user, loading } = useAuth();

  // Still checking auth status - show loading
  if (loading || user === null) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-emerald-500 animate-spin" />
      </div>
    );
  }

  // Not authenticated - redirect to landing page
  if (!user || user === false) {
    return <Navigate to="/" replace />;
  }

  return children;
}
