/**
 * LandingPage - Authentication page with login/register
 * 
 * Layout: Asymmetric split
 * - Left: Auth form (glassmorphism card)
 * - Right: Hero image with floating coin graphic
 * 
 * Supports:
 * - Email/password login & registration
 * - Google OAuth via Emergent Auth
 */
import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Loader2, Zap, ArrowRight, Shield } from "lucide-react";

export default function LandingPage() {
  const { user, loading, login, register } = useAuth();
  const navigate = useNavigate();

  // If already authenticated, redirect to dashboard
  useEffect(() => {
    if (user && user !== false) {
      navigate("/dashboard", { replace: true });
    }
  }, [user, navigate]);

  // Form state
  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [regName, setRegName] = useState("");
  const [regEmail, setRegEmail] = useState("");
  const [regPassword, setRegPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleLogin = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    const result = await login(loginEmail, loginPassword);
    if (!result.success) setError(result.error);
    else navigate("/dashboard", { replace: true });
    setSubmitting(false);
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setError("");
    if (regPassword.length < 6) {
      setError("Password must be at least 6 characters");
      return;
    }
    setSubmitting(true);
    const result = await register(regEmail, regPassword, regName);
    if (!result.success) setError(result.error);
    else navigate("/dashboard", { replace: true });
    setSubmitting(false);
  };

  /**
   * Google OAuth via Emergent Auth
   * REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
   */
  const handleGoogleLogin = () => {
    const redirectUrl = window.location.origin + "/dashboard";
    window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-emerald-500 animate-spin" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 relative overflow-hidden">
      {/* Background image with dark overlay */}
      <div
        className="absolute inset-0 bg-cover bg-center opacity-30"
        style={{
          backgroundImage: `url(https://static.prod-images.emergentagent.com/jobs/90231a3c-99ae-4bd4-b911-144f5c547d57/images/6a4297982bf6ee46ba67255f37ae75f6a5f3a3dfa921919fc0cebd2ebb18b606.png)`,
        }}
      />
      <div className="absolute inset-0 bg-slate-950/70" />

      {/* Content */}
      <div className="relative z-10 min-h-screen flex items-center">
        <div className="w-full max-w-7xl mx-auto px-6 lg:px-12 grid grid-cols-1 lg:grid-cols-2 gap-16 items-center">
          
          {/* Left side: Auth form */}
          <div className="max-w-md mx-auto lg:mx-0 w-full">
            {/* Logo / Brand */}
            <div className="mb-10">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 rounded-xl bg-emerald-500 flex items-center justify-center">
                  <Zap className="w-5 h-5 text-slate-950" />
                </div>
                <h1 className="text-2xl font-semibold tracking-tight text-slate-50 font-[Outfit]"
                    data-testid="brand-logo">
                  SupportLoop
                </h1>
              </div>
              <p className="text-slate-400 text-sm leading-relaxed">
                Enable flexible fan support 
              <p>  Get paid repeatedly with a single shareable link.</p>
              </p>
            </div>

            {/* Auth Card - Glassmorphism */}
            <div className="backdrop-blur-xl bg-slate-900/60 border border-slate-800/60 rounded-2xl p-8"
                 data-testid="auth-card">
              <Tabs defaultValue="login" onValueChange={() => setError("")}>
                <TabsList className="w-full bg-slate-800/50 mb-6">
                  <TabsTrigger value="login" className="flex-1 data-[state=active]:bg-slate-700"
                               data-testid="login-tab">
                    Sign In
                  </TabsTrigger>
                  <TabsTrigger value="register" className="flex-1 data-[state=active]:bg-slate-700"
                               data-testid="register-tab">
                    Create Account
                  </TabsTrigger>
                </TabsList>

                {/* Error display */}
                {error && (
                  <div className="mb-4 p-3 rounded-lg bg-rose-500/10 border border-rose-500/20 text-rose-400 text-sm"
                       data-testid="auth-error">
                    {error}
                  </div>
                )}

                {/* Login Form */}
                <TabsContent value="login">
                  <form onSubmit={handleLogin} className="space-y-4">
                    <div>
                      <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                        Email
                      </label>
                      <Input
                        type="email"
                        value={loginEmail}
                        onChange={(e) => setLoginEmail(e.target.value)}
                        placeholder="you@example.com"
                        required
                        data-testid="login-email-input"
                        className="bg-slate-800/50 border-slate-700 text-slate-50 placeholder:text-slate-600 focus:border-emerald-500/50 focus:ring-emerald-500/20"
                      />
                    </div>
                    <div>
                      <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                        Password
                      </label>
                      <Input
                        type="password"
                        value={loginPassword}
                        onChange={(e) => setLoginPassword(e.target.value)}
                        placeholder="Enter your password"
                        required
                        data-testid="login-password-input"
                        className="bg-slate-800/50 border-slate-700 text-slate-50 placeholder:text-slate-600 focus:border-emerald-500/50 focus:ring-emerald-500/20"
                      />
                    </div>
                    <Button
                      type="submit"
                      disabled={submitting}
                      data-testid="login-submit-button"
                      className="w-full bg-emerald-500 text-emerald-950 hover:bg-emerald-400 font-semibold h-11 transition-all duration-200 hover:-translate-y-0.5"
                    >
                      {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : "Sign In"}
                    </Button>
                  </form>
                </TabsContent>

                {/* Register Form */}
                <TabsContent value="register">
                  <form onSubmit={handleRegister} className="space-y-4">
                    <div>
                      <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                        Name
                      </label>
                      <Input
                        type="text"
                        value={regName}
                        onChange={(e) => setRegName(e.target.value)}
                        placeholder="Your name"
                        required
                        data-testid="register-name-input"
                        className="bg-slate-800/50 border-slate-700 text-slate-50 placeholder:text-slate-600 focus:border-emerald-500/50 focus:ring-emerald-500/20"
                      />
                    </div>
                    <div>
                      <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                        Email
                      </label>
                      <Input
                        type="email"
                        value={regEmail}
                        onChange={(e) => setRegEmail(e.target.value)}
                        placeholder="you@example.com"
                        required
                        data-testid="register-email-input"
                        className="bg-slate-800/50 border-slate-700 text-slate-50 placeholder:text-slate-600 focus:border-emerald-500/50 focus:ring-emerald-500/20"
                      />
                    </div>
                    <div>
                      <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                        Password
                      </label>
                      <Input
                        type="password"
                        value={regPassword}
                        onChange={(e) => setRegPassword(e.target.value)}
                        placeholder="Min 6 characters"
                        required
                        data-testid="register-password-input"
                        className="bg-slate-800/50 border-slate-700 text-slate-50 placeholder:text-slate-600 focus:border-emerald-500/50 focus:ring-emerald-500/20"
                      />
                    </div>
                    <Button
                      type="submit"
                      disabled={submitting}
                      data-testid="register-submit-button"
                      className="w-full bg-emerald-500 text-emerald-950 hover:bg-emerald-400 font-semibold h-11 transition-all duration-200 hover:-translate-y-0.5"
                    >
                      {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : "Create Account"}
                    </Button>
                  </form>
                </TabsContent>

                {/* Divider */}
                <div className="relative mt-6 mb-6">
                  <div className="absolute inset-0 flex items-center">
                    <div className="w-full border-t border-slate-800" />
                  </div>
                  <div className="relative flex justify-center text-xs">
                    <span className="bg-slate-900/60 px-3 text-slate-500">or continue with</span>
                  </div>
                </div>

                {/* Google OAuth Button */}
                <Button
                  type="button"
                  variant="outline"
                  onClick={handleGoogleLogin}
                  data-testid="google-login-button"
                  className="w-full border-slate-700 bg-slate-800/30 text-slate-300 hover:bg-slate-700 hover:text-slate-50 h-11 transition-all duration-200"
                >
                  <svg className="w-4 h-4 mr-2" viewBox="0 0 24 24">
                    <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 0 1-2.2 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z" />
                    <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
                    <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
                    <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
                  </svg>
                  Continue with Google
                </Button>
              </Tabs>
            </div>
          </div>

          {/* Right side: Hero content */}
          <div className="hidden lg:flex flex-col items-center justify-center text-center">
            {/* Floating coin graphic */}
            <div className="animate-float mb-12">
              <img
                src="https://static.prod-images.emergentagent.com/jobs/90231a3c-99ae-4bd4-b911-144f5c547d57/images/9ba9eb9ef64e5451a8f4a9fafcc350dde7234143e9c4b1952505bbef4743cd1d.png"
                alt="DrainLoop"
                className="w-72 h-72 object-contain glow-emerald"
                data-testid="hero-image"
              />
            </div>

            {/* Hero text */}
            <h2 className="text-4xl sm:text-5xl font-light tracking-tighter text-slate-50 font-[Outfit] mb-6">
              Programmable
              <br />
              <span className="text-emerald-400 font-semibold">Payment Loops</span>
            </h2>
            <p className="text-slate-400 text-base max-w-sm leading-relaxed">
              Create shareable Support links. 
             <p>Users pay repeatedly at their own pace. 
              You earn with every loop.</p> 
            </p>

            {/* Feature badges */}
            <div className="flex gap-4 mt-8">
              <div className="flex items-center gap-2 px-4 py-2 rounded-full border border-slate-800/60 bg-slate-900/30 text-slate-400 text-xs">
                <Shield className="w-3.5 h-3.5 text-emerald-500" />
                Card + Crypto
              </div>
              <div className="flex items-center gap-2 px-4 py-2 rounded-full border border-slate-800/60 bg-slate-900/30 text-slate-400 text-xs">
                <Zap className="w-3.5 h-3.5 text-emerald-500" />
                USDC Payouts
              </div>
              <div className="flex items-center gap-2 px-4 py-2 rounded-full border border-slate-800/60 bg-slate-900/30 text-slate-400 text-xs">
                <ArrowRight className="w-3.5 h-3.5 text-emerald-500" />
                Instant Loop
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
