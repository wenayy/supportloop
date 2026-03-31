/**
 * SessionPage - The core payment loop experience
 * 
 * This is the MAIN interaction page where users repeatedly make payments.
 * 
 * Layout: Fullscreen immersive dark terminal-look experience
 * - Large total spent counter at top
 * - Payment amount selector
 * - Large PAY button (the core UX element)
 * - Stop session button (subdued)
 * 
 * Payment flow:
 * 1. User clicks PAY
 * 2. Frontend calls backend to create payment
 * 3. Backend calls Suby.fi API, returns checkout URL
 * 4. User is redirected to Suby checkout
 * 5. After payment, Suby redirects back here with ?payment=success
 * 6. Frontend refreshes session data
 * 7. User can pay again (loop continues)
 */
import { useState, useEffect, useCallback } from "react";
import { useParams, useSearchParams, useNavigate } from "react-router-dom";
import axios from "axios";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Loader2,
  Zap,
  DollarSign,
  Square,
  CheckCircle2,
  XCircle,
  AlertTriangle,
} from "lucide-react";
import { toast } from "sonner";
import { motion, AnimatePresence } from "framer-motion";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function SessionPage() {
  const { sessionId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(true);
  const [paying, setPaying] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [selectedAmount, setSelectedAmount] = useState(null);
  const [paymentSuccess, setPaymentSuccess] = useState(false);
  const [displayTotal, setDisplayTotal] = useState(0);

  /**
   * Fetch session data from backend.
   * Called on mount and after returning from payment.
   */
  const fetchSession = useCallback(async () => {
    try {
      const { data } = await axios.get(`${API}/sessions/${sessionId}`);
      setSession(data);
      setDisplayTotal(data.total_spent || 0);

      // Auto-select first amount if not yet selected
      if (!selectedAmount && data.amounts?.length > 0) {
        // In "random" mode, randomly pick an amount
        if (data.mode === "random") {
          const randomIdx = Math.floor(Math.random() * data.amounts.length);
          setSelectedAmount(data.amounts[randomIdx]);
        } else {
          setSelectedAmount(data.amounts[0]);
        }
      }
    } catch {
      setSession(null);
    } finally {
      setLoading(false);
    }
  }, [sessionId, selectedAmount]);

  // Initial load
  useEffect(() => {
    fetchSession();
  }, [fetchSession]);

  // Handle return from Suby payment
  // Start polling to pick up webhook updates (webhook may take a few seconds)
  useEffect(() => {
    const paymentStatus = searchParams.get("payment");
    if (paymentStatus === "success") {
      setPaymentSuccess(true);
      toast.success("Payment successful! Updating...");
      // Clear the query params
      setSearchParams({}, { replace: true });

      // Poll every 3 seconds for up to 30 seconds to catch webhook updates
      let pollCount = 0;
      const maxPolls = 10;
      const pollInterval = setInterval(async () => {
        pollCount++;
        try {
          const { data } = await axios.get(`${API}/sessions/${sessionId}`);
          setSession(data);
          setDisplayTotal(data.total_spent || 0);
          // Stop polling if we detect the payment was processed (total changed)
          if (data.payment_count > (session?.payment_count || 0)) {
            clearInterval(pollInterval);
            setPaymentSuccess(false);
            toast.success("Payment confirmed and recorded!");
          }
        } catch { /* ignore polling errors */ }
        if (pollCount >= maxPolls) {
          clearInterval(pollInterval);
          setPaymentSuccess(false);
          // One final fetch
          fetchSession();
        }
      }, 3000);

      return () => clearInterval(pollInterval);
    } else if (paymentStatus === "cancelled") {
      toast.error("Payment was cancelled.");
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, setSearchParams, fetchSession, sessionId, session?.payment_count]);

  /**
   * Handle PAY button click.
   * Creates a payment via backend, then redirects to Suby checkout.
   */
  const handlePay = async () => {
    if (!selectedAmount || !session) return;
    setPaying(true);

    try {
      const { data } = await axios.post(`${API}/payments/create`, {
        session_id: sessionId,
        amount: selectedAmount,
      });

      // Redirect to Suby.fi checkout page
      if (data.payment_url) {
        window.location.href = data.payment_url;
      } else {
        toast.error("Invalid payment response");
        setPaying(false);
      }
    } catch (e) {
      toast.error(e.response?.data?.detail || "Payment failed");
      setPaying(false);
    }
  };

  /**
   * Stop the session. No more payments can be made after this.
   */
  const handleStop = async () => {
    setStopping(true);
    try {
      await axios.post(`${API}/sessions/${sessionId}/stop`);
      toast.success("Session stopped");
      fetchSession();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Failed to stop session");
    } finally {
      setStopping(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-emerald-500 animate-spin" />
      </div>
    );
  }

  if (!session) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center">
        <div className="text-center">
          <h2 className="text-2xl font-semibold text-slate-50 font-[Outfit] mb-2">
            Session Not Found
          </h2>
          <p className="text-slate-400">This session doesn't exist or has been removed.</p>
        </div>
      </div>
    );
  }

  const isActive = session.status === "active";
  const isCompleted = session.status === "completed";
  const isStopped = session.status === "stopped";
  const maxReached = session.max_limit && session.total_spent >= session.max_limit;

  return (
    <div className="min-h-screen bg-slate-950 relative overflow-hidden" data-testid="session-page">
      {/* Scanline overlay for terminal look */}
      <div className="absolute inset-0 scanlines pointer-events-none opacity-50" />

      {/* Subtle emerald ambient glow at the bottom */}
      <div className="absolute bottom-0 left-1/2 -translate-x-1/2 w-[600px] h-[300px] bg-emerald-500/5 rounded-full blur-[120px] pointer-events-none" />

      {/* Content */}
      <div className="relative z-10 min-h-screen flex flex-col items-center justify-center px-6 py-12">
        {/* Header with brand + template name */}
        <div className="text-center mb-6">
          <div className="inline-flex items-center gap-2 mb-3 px-3 py-1 rounded-full border border-slate-800/60 bg-slate-900/30">
            <Zap className="w-3 h-3 text-emerald-500" />
            <span className="text-xs text-slate-500 font-medium">
              {session.template_name || "DrainLoop"}
            </span>
          </div>
          {session.creator_name && (
            <p className="text-xs text-slate-500 mt-1">by {session.creator_name}</p>
          )}
        </div>

        {/* Main session card - Terminal look */}
        <div className="w-full max-w-md">
          <div
            className="bg-slate-950 border border-emerald-500/20 rounded-2xl p-8 relative overflow-hidden"
            data-testid="session-card"
          >
            {/* Status indicator */}
            <div className="flex justify-center mb-8">
              {isActive && (
                <Badge className="bg-emerald-500/10 text-emerald-400 border-emerald-500/20 glow-pulse"
                       data-testid="session-status-active">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 mr-2 animate-pulse" />
                  Active Session
                </Badge>
              )}
              {isStopped && (
                <Badge className="bg-slate-500/10 text-slate-400 border-slate-500/20"
                       data-testid="session-status-stopped">
                  <Square className="w-3 h-3 mr-1.5" />
                  Session Stopped
                </Badge>
              )}
              {isCompleted && (
                <Badge className="bg-amber-500/10 text-amber-400 border-amber-500/20"
                       data-testid="session-status-completed">
                  <CheckCircle2 className="w-3 h-3 mr-1.5" />
                  Limit Reached
                </Badge>
              )}
            </div>

            {/* Total Spent Counter - The big number */}
            <div className="text-center mb-8">
              <p className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-3">
                Total Spent
              </p>
              <AnimatePresence mode="wait">
                <motion.div
                  key={displayTotal}
                  initial={{ y: 10, opacity: 0 }}
                  animate={{ y: 0, opacity: 1 }}
                  exit={{ y: -10, opacity: 0 }}
                  transition={{ duration: 0.3 }}
                  className="text-5xl sm:text-6xl font-light tracking-tighter text-slate-50 font-[Outfit] tabular-nums glow-emerald"
                  data-testid="total-spent-counter"
                >
                  <span className="text-emerald-400">$</span>
                  {displayTotal.toFixed(2)}
                </motion.div>
              </AnimatePresence>

              {/* Payment count */}
              <p className="text-sm text-slate-500 mt-3 tabular-nums">
                {session.payment_count || 0} payment{session.payment_count !== 1 ? "s" : ""} made
              </p>

              {/* Max limit indicator */}
              {session.max_limit && (
                <div className="mt-3">
                  <div className="w-full bg-slate-800 rounded-full h-1.5 mb-1">
                    <div
                      className="bg-emerald-500 h-1.5 rounded-full transition-all duration-500"
                      style={{ width: `${Math.min((session.total_spent / session.max_limit) * 100, 100)}%` }}
                    />
                  </div>
                  <p className="text-xs text-slate-600 tabular-nums">
                    ${session.total_spent.toFixed(2)} / ${session.max_limit.toFixed(2)} limit
                  </p>
                </div>
              )}
            </div>

            {/* Payment success flash */}
            <AnimatePresence>
              {paymentSuccess && (
                <motion.div
                  initial={{ opacity: 0, scale: 0.8 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.8 }}
                  className="flex items-center justify-center gap-2 mb-6 p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20"
                  data-testid="payment-success-flash"
                >
                  <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                  <span className="text-emerald-400 text-sm font-medium">Payment confirmed!</span>
                </motion.div>
              )}
            </AnimatePresence>

            {/* Amount selector (if multiple amounts and active) */}
            {isActive && session.amounts && session.amounts.length > 1 && session.mode !== "random" && (
              <div className="mb-6">
                <p className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-3 text-center">
                  Select Amount
                </p>
                <div className="flex flex-wrap justify-center gap-2">
                  {session.amounts.map((amt) => (
                    <button
                      key={amt}
                      onClick={() => setSelectedAmount(amt)}
                      data-testid={`select-amount-${amt}`}
                      className={`px-5 py-2.5 rounded-xl text-sm font-medium tabular-nums transition-all duration-200 ${
                        selectedAmount === amt
                          ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/40 shadow-lg shadow-emerald-500/10"
                          : "bg-slate-800/50 text-slate-400 border border-slate-700 hover:border-slate-600 hover:text-slate-300"
                      }`}
                    >
                      ${amt}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Random mode indicator */}
            {isActive && session.mode === "random" && (
              <div className="text-center mb-6">
                <p className="text-xs text-slate-500">
                  Random mode: <span className="text-emerald-400 font-medium tabular-nums">${selectedAmount}</span> selected
                </p>
              </div>
            )}

            {/* PAY BUTTON - The core interaction */}
            {isActive && !maxReached && (
              <motion.div whileTap={{ scale: 0.95 }}>
                <Button
                  onClick={handlePay}
                  disabled={paying || !selectedAmount}
                  data-testid="pay-button"
                  className="w-full h-16 bg-emerald-500 text-emerald-950 hover:bg-emerald-400 font-bold text-xl rounded-2xl transition-all duration-200 hover:-translate-y-0.5 hover:shadow-xl hover:shadow-emerald-500/20 disabled:opacity-50 disabled:hover:translate-y-0"
                >
                  {paying ? (
                    <div className="flex items-center gap-3">
                      <Loader2 className="w-6 h-6 animate-spin" />
                      <span>Processing...</span>
                    </div>
                  ) : (
                    <div className="flex items-center gap-3">
                      <DollarSign className="w-6 h-6" />
                      <span>PAY ${selectedAmount}</span>
                    </div>
                  )}
                </Button>
              </motion.div>
            )}

            {/* Session ended states */}
            {(isStopped || isCompleted || maxReached) && (
              <div className="text-center py-4">
                <p className="text-slate-400 text-sm">
                  {isCompleted || maxReached
                    ? "Session limit reached. Thank you!"
                    : "This session has been stopped."}
                </p>
              </div>
            )}

            {/* Stop button (subdued, only for active sessions) */}
            {isActive && (
              <div className="mt-6 text-center">
                <Button
                  onClick={handleStop}
                  disabled={stopping}
                  variant="ghost"
                  data-testid="stop-session-button"
                  className="text-slate-500 hover:text-rose-400 hover:bg-rose-500/5 text-sm"
                >
                  {stopping ? (
                    <Loader2 className="w-4 h-4 animate-spin mr-2" />
                  ) : (
                    <Square className="w-3.5 h-3.5 mr-2" />
                  )}
                  Stop Session
                </Button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
