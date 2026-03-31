/**
 * AuthCallback - Processes Google OAuth redirect
 * 
 * Flow:
 * 1. User returns from Google auth with #session_id=xxx in URL
 * 2. This component extracts session_id
 * 3. Sends it to backend to exchange for a session
 * 4. On success, redirects to dashboard
 * 
 * Uses useRef for processed flag to prevent double-processing
 * in React StrictMode.
 */
import { useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import { Loader2 } from "lucide-react";

export default function AuthCallback() {
  const { processGoogleSession } = useAuth();
  const navigate = useNavigate();
  // useRef prevents double-processing in StrictMode
  const hasProcessed = useRef(false);

  useEffect(() => {
    // Only process once
    if (hasProcessed.current) return;
    hasProcessed.current = true;

    const processSession = async () => {
      // Extract session_id from URL hash fragment
      const hash = window.location.hash;
      const sessionId = hash
        .split("session_id=")[1]
        ?.split("&")[0];

      if (!sessionId) {
        navigate("/", { replace: true });
        return;
      }

      // Exchange session_id for a session cookie
      const result = await processGoogleSession(sessionId);

      if (result.success) {
        // Navigate to dashboard with user data to skip auth check
        navigate("/dashboard", { replace: true, state: { user: result.user } });
      } else {
        navigate("/", { replace: true });
      }
    };

    processSession();
  }, [processGoogleSession, navigate]);

  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center">
      <div className="text-center space-y-4">
        <Loader2 className="w-10 h-10 text-emerald-500 animate-spin mx-auto" />
        <p className="text-slate-400 font-manrope text-sm">Authenticating...</p>
      </div>
    </div>
  );
}
