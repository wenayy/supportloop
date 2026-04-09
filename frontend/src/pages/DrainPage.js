/**
 * DrainPage - Public drain entry page
 * 
 * Accessed via shareable link: /drain/:slug
 * 
 * Shows:
 * - Creator name
 * - Drain template details (amounts, mode, limit)
 * - "Start Session" button
 * 
 * No authentication required.
 */
import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import axios from "axios";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Loader2, Zap, DollarSign, Infinity, Play } from "lucide-react";
import { toast } from "sonner";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function DrainPage() {
  const { slug } = useParams();
  const navigate = useNavigate();
  const [template, setTemplate] = useState(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [payerName, setPayerName] = useState("");
  const [payerEmail, setPayerEmail] = useState("");

  // Fetch drain template by slug
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchTemplate = async () => {
      try {
        const { data } = await axios.get(`${API}/drains/${slug}`);
        setTemplate(data);
      } catch (err) {
        setTemplate(null);
        setError(err.message || "Failed to connect to API");
        console.error("API Connection Error:", err);
      } finally {
        setLoading(false);
      }
    };
    fetchTemplate();
  }, [slug]);

  /**
   * Start a new payment session.
   * Creates a session in the backend and redirects to the session page.
   */
  const handleStartSession = async () => {
    setStarting(true);
    try {
      const { data } = await axios.post(`${API}/sessions`, {
        template_slug: slug,
        payer_name: payerName || null,
        payer_email: payerEmail || null,
      });
      // Navigate to the session page
      navigate(`/session/${data.session_id}`);
    } catch (e) {
      toast.error(e.response?.data?.detail || "Failed to start session");
      setStarting(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-emerald-500 animate-spin" />
      </div>
    );
  }

  if (!template) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center">
        <div className="text-center px-6">
          <div className="inline-flex items-center gap-2 mb-4 px-3 py-1 rounded-full border border-red-500/30 bg-red-500/5">
            <span className="text-xs font-bold text-red-400">Connection Error</span>
          </div>
          <h2 className="text-2xl font-semibold text-slate-50 font-[Outfit] mb-2" data-testid="error-title">
            Drain Not Found
          </h2>
          <p className="text-slate-400 max-w-sm mb-6">
            We couldn't connect to the backend to find this drain link.
          </p>
          <div className="p-4 rounded-lg bg-slate-900/80 border border-slate-800 text-left font-mono text-xs text-red-300">
            <strong>Diagnostic Error:</strong><br />
            {error || "Unknown Error"}
          </div>
        </div>
      </div>
    );
  }

  if (!template.active) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center">
        <div className="text-center">
          <h2 className="text-2xl font-semibold text-slate-50 font-[Outfit] mb-2">
            Drain Inactive
          </h2>
          <p className="text-slate-400">This drain has been deactivated by the creator.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 relative overflow-hidden">
      {/* Background */}
      <div
        className="absolute inset-0 bg-cover bg-center opacity-20"
        style={{
          backgroundImage: `url(https://static.prod-images.emergentagent.com/jobs/90231a3c-99ae-4bd4-b911-144f5c547d57/images/6a4297982bf6ee46ba67255f37ae75f6a5f3a3dfa921919fc0cebd2ebb18b606.png)`,
        }}
      />
      <div className="absolute inset-0 bg-slate-950/80" />

      {/* Content - Centered bento box */}
      <div className="relative z-10 min-h-screen flex items-center justify-center px-6">
        <div className="w-full max-w-lg" data-testid="drain-page">
          {/* Brand header */}
          <div className="text-center mb-8">
            <div className="inline-flex items-center gap-2 mb-6 px-4 py-1.5 rounded-full border border-slate-800/60 bg-slate-900/30">
              <Zap className="w-3.5 h-3.5 text-emerald-500" />
              <span className="text-xs text-slate-400 font-medium">Support Loop</span>
            </div>
          </div>

          {/* Main card */}
          <div className="backdrop-blur-xl bg-slate-900/50 border border-slate-800/60 rounded-2xl p-8 space-y-8">
            {/* Template info */}
            <div className="text-center">
              <p className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-3">
                Created by {template.creator_name || "Creator"}
              </p>
              <h1 className="text-3xl sm:text-4xl font-light tracking-tighter text-slate-50 font-[Outfit] mb-4"
                  data-testid="drain-name">
                {template.name}
              </h1>

              {/* Amount badges */}
              <div className="flex flex-wrap justify-center gap-2 mb-4">
                {template.amounts.map((amt) => (
                  <Badge
                    key={amt}
                    variant="outline"
                    className="border-emerald-500/30 text-emerald-400 bg-emerald-500/5 px-4 py-1.5 text-sm tabular-nums"
                    data-testid={`amount-badge-${amt}`}
                  >
                    <DollarSign className="w-3.5 h-3.5 mr-1" />
                    {amt}
                  </Badge>
                ))}
              </div>

              {/* Mode and limit info */}
              <div className="flex justify-center gap-4 text-xs text-slate-500">
                <span>
                  Mode: <span className="text-slate-300 capitalize">{template.mode}</span>
                </span>
                {template.max_limit && (
                  <span>
                    Limit: <span className="text-slate-300 tabular-nums">${template.max_limit}</span>
                  </span>
                )}
                {!template.max_limit && (
                  <span className="flex items-center gap-1">
                    <Infinity className="w-3.5 h-3.5" /> No limit
                  </span>
                )}
              </div>
            </div>

            {/* Optional payer info */}
            <div className="space-y-3">
              <Input
                type="text"
                value={payerName}
                onChange={(e) => setPayerName(e.target.value)}
                placeholder="Your name (optional)"
                data-testid="payer-name-input"
                className="bg-slate-800/50 border-slate-700 text-slate-50 placeholder:text-slate-600 focus:border-emerald-500/50"
              />
              <Input
                type="email"
                value={payerEmail}
                onChange={(e) => setPayerEmail(e.target.value)}
                placeholder="Your email (optional, for receipt)"
                data-testid="payer-email-input"
                className="bg-slate-800/50 border-slate-700 text-slate-50 placeholder:text-slate-600 focus:border-emerald-500/50"
              />
            </div>

            {/* Start Session CTA - The only vibrant element */}
            <Button
              onClick={handleStartSession}
              disabled={starting}
              data-testid="start-session-button"
              className="w-full h-14 bg-emerald-500 text-emerald-950 hover:bg-emerald-400 font-bold text-lg rounded-xl transition-all duration-200 hover:-translate-y-0.5 hover:shadow-lg hover:shadow-emerald-500/20"
            >
              {starting ? (
                <Loader2 className="w-5 h-5 animate-spin" />
              ) : (
                <>
                  <Play className="w-5 h-5 mr-2" />
                  Start Supporting
                </>
              )}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
