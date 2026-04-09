/**
 * AuthContext - Global authentication state management
 * 
 * Supports two auth methods:
 * 1. Email/Password (JWT) - access_token + refresh_token cookies + Bearer Token fallback
 * 2. Google OAuth (Emergent) - session_token cookie
 */
import { createContext, useContext, useState, useEffect, useCallback } from "react";
import axios from "axios";

// Backend API base URL from environment
const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

// Force axios to send cookies with EVERY request
axios.defaults.withCredentials = true;

// FOOLPROOF FALLBACK: Also use Bearer token if cookies are blocked by browser
axios.interceptors.request.use((config) => {
  const token = localStorage.getItem("sl_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

const AuthContext = createContext(null);

/**
 * Helper to extract a readable error message from API responses.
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
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  /**
   * Check if user is already authenticated by calling /api/auth/me.
   */
  const checkAuth = useCallback(async () => {
    if (window.location.hash?.includes("session_id=")) {
      setLoading(false);
      return;
    }

    try {
      const { data } = await axios.get(`${API}/auth/me`);
      setUser(data);
    } catch {
      setUser(false);
      localStorage.removeItem("sl_token");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  /**
   * Login with email and password.
   */
  const login = async (email, password) => {
    try {
      const { data } = await axios.post(`${API}/auth/login`, { email, password });
      
      // Store token for manual fallback
      if (data.access_token) {
        localStorage.setItem("sl_token", data.access_token);
      }
      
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
   */
  const register = async (email, password, name) => {
    try {
      const { data } = await axios.post(`${API}/auth/register`, { email, password, name });
      
      // Store token for manual fallback
      if (data.access_token) {
        localStorage.setItem("sl_token", data.access_token);
      }
      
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
   * Logout - clears all auth state locally and on backend.
   */
  const logout = async () => {
    try {
      await axios.post(`${API}/auth/logout`);
    } finally {
      setUser(false);
      localStorage.removeItem("sl_token");
    }
  };

  /**
   * Exchange Google OAuth session_id for a session.
   */
  const processGoogleSession = async (sessionId) => {
    try {
      const { data } = await axios.post(`${API}/auth/session`, { session_id: sessionId });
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
