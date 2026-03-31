/**
 * AuthContext - Global authentication state management
 * 
 * Supports two auth methods:
 * 1. Email/Password (JWT) - access_token + refresh_token cookies
 * 2. Google OAuth (Emergent) - session_token cookie
 * 
 * State:
 * - null: Still checking auth status (loading)
 * - false: Not authenticated
 * - {user object}: Authenticated
 */
import { createContext, useContext, useState, useEffect, useCallback } from "react";
import axios from "axios";

const AuthContext = createContext(null);

// Backend API base URL from environment
const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

/**
 * Helper to extract a readable error message from API responses.
 * FastAPI 422 validation errors return arrays of {msg, ...} objects,
 * which would crash React if rendered directly.
 */
function formatApiError(detail) {
  if (detail == null) return "Something went wrong. Please try again.";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail))
    return detail
      .map((e) => (e && typeof e.msg === "string" ? e.msg : JSON.stringify(e)))
      .filter(Boolean)
      .join(" ");
  if (detail && typeof detail.msg === "string") return detail.msg;
  return String(detail);
}

export function AuthProvider({ children }) {
  // Three states: null (checking), false (not auth), user object (auth)
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  /**
   * Check if user is already authenticated by calling /api/auth/me.
   * Cookies are sent automatically with credentials: 'include'.
   */
  const checkAuth = useCallback(async () => {
    // CRITICAL: If returning from OAuth callback, skip the /me check.
    // AuthCallback will exchange the session_id and establish the session first.
    if (window.location.hash?.includes("session_id=")) {
      setLoading(false);
      return;
    }

    try {
      const { data } = await axios.get(`${API}/auth/me`, {
        withCredentials: true,
      });
      setUser(data);
    } catch {
      setUser(false);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  /**
   * Login with email and password.
   * On success, sets httpOnly cookies and updates user state.
   */
  const login = async (email, password) => {
    try {
      const { data } = await axios.post(
        `${API}/auth/login`,
        { email, password },
        { withCredentials: true }
      );
      setUser(data);
      return { success: true };
    } catch (e) {
      return {
        success: false,
        error: formatApiError(e.response?.data?.detail) || e.message,
      };
    }
  };

  /**
   * Register a new creator account.
   * On success, sets httpOnly cookies and updates user state.
   */
  const register = async (email, password, name) => {
    try {
      const { data } = await axios.post(
        `${API}/auth/register`,
        { email, password, name },
        { withCredentials: true }
      );
      setUser(data);
      return { success: true };
    } catch (e) {
      return {
        success: false,
        error: formatApiError(e.response?.data?.detail) || e.message,
      };
    }
  };

  /**
   * Logout - clears all auth cookies on the backend.
   */
  const logout = async () => {
    try {
      await axios.post(`${API}/auth/logout`, {}, { withCredentials: true });
    } catch {
      // Even if the API call fails, clear local state
    }
    setUser(false);
  };

  /**
   * Exchange Google OAuth session_id for a session.
   * Called by AuthCallback component after Google redirect.
   */
  const processGoogleSession = async (sessionId) => {
    try {
      const { data } = await axios.post(
        `${API}/auth/session`,
        { session_id: sessionId },
        { withCredentials: true }
      );
      setUser(data);
      return { success: true, user: data };
    } catch (e) {
      return {
        success: false,
        error: formatApiError(e.response?.data?.detail) || e.message,
      };
    }
  };

  return (
    <AuthContext.Provider
      value={{ user, loading, login, register, logout, processGoogleSession, setUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}
