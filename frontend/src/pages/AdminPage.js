/**
 * AdminPage - Platform admin dashboard for managing withdrawals
 * 
 * Only accessible by users with role="admin".
 * 
 * Features:
 * - Platform stats (total volume, revenue, pending withdrawals)
 * - List of all pending/completed withdrawals
 * - Mark withdrawals as completed (with optional tx hash)
 * - Reject withdrawals (returns funds to creator)
 */
import { useState, useEffect, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import axios from "axios";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Zap,
  Loader2,
  DollarSign,
  TrendingUp,
  Users,
  Wallet,
  LogOut,
  CheckCircle2,
  XCircle,
  Copy,
  Shield,
  AlertTriangle,
} from "lucide-react";
import { toast } from "sonner";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const authApi = axios.create({
  baseURL: API,
  withCredentials: true,
});

export default function AdminPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [stats, setStats] = useState(null);
  const [withdrawals, setWithdrawals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("pending"); // pending, completed, rejected, all

  // Complete dialog state
  const [completeOpen, setCompleteOpen] = useState(false);
  const [selectedWd, setSelectedWd] = useState(null);
  const [txHash, setTxHash] = useState("");
  const [processing, setProcessing] = useState(false);

  const fetchData = useCallback(async () => {
    try {
      const [statsRes, wdRes] = await Promise.all([
        authApi.get("/admin/stats"),
        authApi.get(`/admin/withdrawals${filter !== "all" ? `?status=${filter}` : ""}`),
      ]);
      setStats(statsRes.data);
      setWithdrawals(wdRes.data);
    } catch (e) {
      if (e.response?.status === 401) {
        try {
          await authApi.post("/auth/refresh");
          const [statsRes, wdRes] = await Promise.all([
            authApi.get("/admin/stats"),
            authApi.get(`/admin/withdrawals${filter !== "all" ? `?status=${filter}` : ""}`),
          ]);
          setStats(statsRes.data);
          setWithdrawals(wdRes.data);
        } catch {
          navigate("/", { replace: true });
        }
      } else if (e.response?.status === 403) {
        toast.error("Admin access required");
        navigate("/dashboard", { replace: true });
      }
    } finally {
      setLoading(false);
    }
  }, [navigate, filter]);

  useEffect(() => { fetchData(); }, [fetchData]);

  // Auto-refresh every 30s
  useEffect(() => {
    const interval = setInterval(() => fetchData(), 30000);
    return () => clearInterval(interval);
  }, [fetchData]);

  /**
   * Mark withdrawal as completed
   */
  const handleComplete = async () => {
    if (!selectedWd) return;
    setProcessing(true);
    try {
      await authApi.put(`/admin/withdrawals/${selectedWd.withdrawal_id}`, {
        status: "completed",
        tx_hash: txHash || null,
      });
      toast.success(`Withdrawal ${selectedWd.withdrawal_id} marked as completed`);
      setCompleteOpen(false);
      setSelectedWd(null);
      setTxHash("");
      fetchData();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Failed to update");
    } finally {
      setProcessing(false);
    }
  };

  /**
   * Reject a withdrawal (returns funds to creator)
   */
  const handleReject = async (wd) => {
    if (!window.confirm(`Reject withdrawal of $${wd.amount.toFixed(2)} for ${wd.creator_email}? Funds will be returned to their balance.`)) return;
    try {
      await authApi.put(`/admin/withdrawals/${wd.withdrawal_id}`, {
        status: "rejected",
      });
      toast.success("Withdrawal rejected, funds returned to creator");
      fetchData();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Failed to reject");
    }
  };

  const copyAddress = (addr) => {
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(addr).then(() => toast.success("Address copied"));
    } else {
      const ta = document.createElement("textarea");
      ta.value = addr;
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
      toast.success("Address copied");
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/", { replace: true });
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-emerald-500 animate-spin" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950" data-testid="admin-page">
      {/* Top Nav */}
      <header className="sticky top-0 z-50 backdrop-blur-xl bg-slate-950/60 border-b border-slate-800/50">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-emerald-500 flex items-center justify-center">
              <Shield className="w-4 h-4 text-slate-950" />
            </div>
            <span className="text-lg font-semibold tracking-tight text-slate-50 font-[Outfit]">
              DrainLoop Admin
            </span>
          </div>
          <div className="flex items-center gap-4">
            <Button onClick={() => navigate("/dashboard")} variant="ghost" size="sm" className="text-slate-400 hover:text-slate-50">
              Creator Dashboard
            </Button>
            <Button onClick={handleLogout} variant="ghost" size="sm" data-testid="admin-logout" className="text-slate-400 hover:text-slate-50">
              <LogOut className="w-4 h-4" />
            </Button>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-8">
        <h1 className="text-3xl sm:text-4xl font-light tracking-tighter text-slate-50 font-[Outfit] mb-2">
          Admin Panel
        </h1>
        <p className="text-slate-500 text-sm mb-8">Manage platform operations and process withdrawals</p>

        {/* Platform Stats */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          <StatCard
            label="Platform Revenue"
            value={`$${(stats?.platform_revenue || 0).toFixed(2)}`}
            icon={<TrendingUp className="w-4 h-4" />}
            accent
            testId="admin-stat-revenue"
          />
          <StatCard
            label="Total Volume"
            value={`$${(stats?.total_volume || 0).toFixed(2)}`}
            icon={<DollarSign className="w-4 h-4" />}
            testId="admin-stat-volume"
          />
          <StatCard
            label="Total Users"
            value={stats?.total_users || 0}
            icon={<Users className="w-4 h-4" />}
            testId="admin-stat-users"
          />
          <StatCard
            label="Pending Payouts"
            value={`$${(stats?.pending_withdrawals_amount || 0).toFixed(2)} (${stats?.pending_withdrawals_count || 0})`}
            icon={<Wallet className="w-4 h-4" />}
            testId="admin-stat-pending"
          />
        </div>

        {/* Filter tabs */}
        <div className="flex items-center gap-2 mb-6">
          <span className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mr-2">Filter:</span>
          {["pending", "completed", "rejected", "all"].map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              data-testid={`filter-${f}`}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium capitalize transition-all ${
                filter === f
                  ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                  : "bg-slate-800/50 text-slate-400 border border-slate-700 hover:border-slate-600"
              }`}
            >
              {f}
            </button>
          ))}
        </div>

        {/* Withdrawals Table */}
        {withdrawals.length === 0 ? (
          <div className="border border-slate-800/60 rounded-xl p-12 text-center">
            <Wallet className="w-10 h-10 text-slate-700 mx-auto mb-4" />
            <p className="text-slate-400">No {filter !== "all" ? filter : ""} withdrawals</p>
          </div>
        ) : (
          <div className="border border-slate-800/60 rounded-xl overflow-hidden">
            <Table>
              <TableHeader>
                <TableRow className="border-slate-800/60 hover:bg-transparent">
                  <TableHead className="text-slate-500 text-xs uppercase tracking-wider">Date</TableHead>
                  <TableHead className="text-slate-500 text-xs uppercase tracking-wider">Creator</TableHead>
                  <TableHead className="text-slate-500 text-xs uppercase tracking-wider">Amount</TableHead>
                  <TableHead className="text-slate-500 text-xs uppercase tracking-wider">Wallet</TableHead>
                  <TableHead className="text-slate-500 text-xs uppercase tracking-wider">Network</TableHead>
                  <TableHead className="text-slate-500 text-xs uppercase tracking-wider">Status</TableHead>
                  <TableHead className="text-slate-500 text-xs uppercase tracking-wider text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {withdrawals.map((wd) => (
                  <TableRow key={wd.withdrawal_id} className="border-slate-800/40 hover:bg-slate-900/50" data-testid={`admin-wd-${wd.withdrawal_id}`}>
                    <TableCell className="text-slate-400 text-sm">
                      {new Date(wd.created_at).toLocaleDateString()}
                    </TableCell>
                    <TableCell>
                      <div>
                        <p className="text-slate-50 text-sm">{wd.creator_name || "N/A"}</p>
                        <p className="text-slate-500 text-xs">{wd.creator_email}</p>
                      </div>
                    </TableCell>
                    <TableCell className="text-emerald-400 font-medium tabular-nums text-lg">
                      ${wd.amount.toFixed(2)}
                    </TableCell>
                    <TableCell>
                      {wd.wallet_address ? (
                        <div className="flex items-center gap-1.5">
                          <span className="text-slate-300 text-xs font-mono max-w-[160px] truncate">
                            {wd.wallet_address}
                          </span>
                          <button
                            onClick={() => copyAddress(wd.wallet_address)}
                            className="text-slate-500 hover:text-emerald-400 transition-colors"
                            data-testid={`copy-addr-${wd.withdrawal_id}`}
                          >
                            <Copy className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      ) : (
                        <span className="text-slate-600 text-xs">Not provided</span>
                      )}
                    </TableCell>
                    <TableCell>
                      <Badge variant="outline" className="border-slate-700 text-slate-400 text-xs">
                        {wd.wallet_network || "N/A"}
                      </Badge>
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant="outline"
                        className={`capitalize text-xs ${
                          wd.status === "completed"
                            ? "border-emerald-500/20 text-emerald-400 bg-emerald-500/5"
                            : wd.status === "rejected"
                            ? "border-rose-500/20 text-rose-400 bg-rose-500/5"
                            : "border-amber-500/20 text-amber-400 bg-amber-500/5"
                        }`}
                      >
                        {wd.status}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right">
                      {wd.status === "pending" && (
                        <div className="flex justify-end gap-2">
                          <Button
                            onClick={() => { setSelectedWd(wd); setCompleteOpen(true); }}
                            size="sm"
                            data-testid={`mark-paid-${wd.withdrawal_id}`}
                            className="bg-emerald-500 text-emerald-950 hover:bg-emerald-400 text-xs h-8"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                            Mark Paid
                          </Button>
                          <Button
                            onClick={() => handleReject(wd)}
                            size="sm"
                            variant="ghost"
                            data-testid={`reject-${wd.withdrawal_id}`}
                            className="text-rose-400 hover:text-rose-300 hover:bg-rose-500/10 text-xs h-8"
                          >
                            <XCircle className="w-3.5 h-3.5 mr-1" />
                            Reject
                          </Button>
                        </div>
                      )}
                      {wd.status === "completed" && wd.tx_hash && (
                        <span className="text-emerald-400/60 text-xs font-mono">{wd.tx_hash.slice(0, 10)}...</span>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </main>

      {/* Mark as Completed Dialog */}
      <Dialog open={completeOpen} onOpenChange={setCompleteOpen}>
        <DialogContent className="bg-slate-900 border-slate-800 text-slate-50 sm:max-w-md" data-testid="complete-dialog">
          <DialogHeader>
            <DialogTitle className="text-slate-50 font-[Outfit]">
              Mark Withdrawal as Paid
            </DialogTitle>
            <DialogDescription className="text-slate-400">
              Confirm you've sent USDC to this creator
            </DialogDescription>
          </DialogHeader>

          {selectedWd && (
            <div className="space-y-4 py-2">
              {/* Summary */}
              <div className="p-4 rounded-lg border border-slate-800/60 bg-slate-800/20 space-y-2">
                <div className="flex justify-between">
                  <span className="text-slate-500 text-xs">Creator</span>
                  <span className="text-slate-300 text-sm">{selectedWd.creator_email}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500 text-xs">Amount</span>
                  <span className="text-emerald-400 font-medium tabular-nums">${selectedWd.amount.toFixed(2)} USDC</span>
                </div>
                <div className="flex justify-between items-start">
                  <span className="text-slate-500 text-xs">Wallet</span>
                  <span className="text-slate-300 text-xs font-mono max-w-[250px] text-right break-all">
                    {selectedWd.wallet_address || "Not provided"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500 text-xs">Network</span>
                  <span className="text-slate-300 text-sm">{selectedWd.wallet_network || "N/A"}</span>
                </div>
              </div>

              {/* TX Hash (optional proof) */}
              <div>
                <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                  Transaction Hash (optional)
                </label>
                <Input
                  type="text"
                  value={txHash}
                  onChange={(e) => setTxHash(e.target.value)}
                  placeholder="0x... on-chain tx hash as proof"
                  data-testid="tx-hash-input"
                  className="bg-slate-800/50 border-slate-700 text-slate-50 placeholder:text-slate-600 focus:border-emerald-500/50 font-mono text-sm"
                />
              </div>
            </div>
          )}

          <DialogFooter>
            <Button
              onClick={handleComplete}
              disabled={processing}
              data-testid="confirm-complete-button"
              className="w-full bg-emerald-500 text-emerald-950 hover:bg-emerald-400 font-semibold"
            >
              {processing ? <Loader2 className="w-4 h-4 animate-spin" /> : (
                <><CheckCircle2 className="w-4 h-4 mr-2" /> Confirm Payment Sent</>
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function StatCard({ label, value, icon, accent, testId }) {
  return (
    <div
      className={`border rounded-xl p-5 transition-all duration-300 ${
        accent ? "border-emerald-500/20 hover:border-emerald-500/40" : "border-slate-800/60 hover:border-slate-700"
      }`}
      data-testid={testId}
    >
      <div className="flex items-center gap-2 mb-3">
        <span className={accent ? "text-emerald-500" : "text-slate-500"}>{icon}</span>
        <span className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500">{label}</span>
      </div>
      <p className={`text-2xl font-semibold tracking-tight font-[Outfit] tabular-nums ${accent ? "text-emerald-400" : "text-slate-50"}`}>
        {value}
      </p>
    </div>
  );
}
