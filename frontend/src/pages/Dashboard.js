/**
 * Dashboard - Creator's main control panel
 * 
 * Layout: Top nav + tabbed content
 * 
 * Tabs:
 * 1. Overview - Stats cards + recent transactions
 * 2. My Drains - Create and manage drain templates
 * 3. Earnings - Balance, ledger, withdrawals
 * 
 * All data is fetched from authenticated endpoints.
 */
import { useState, useEffect, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import axios from "axios";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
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
  Plus,
  Copy,
  Trash2,
  Loader2,
  DollarSign,
  TrendingUp,
  Users,
  Wallet,
  LogOut,
  ArrowDownToLine,
  ExternalLink,
  MoreVertical,
  CircleDot,
  CheckCircle2,
  AlertTriangle,
  Settings,
  Shield,
} from "lucide-react";
import { toast } from "sonner";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

// Helper: Make authenticated API calls with cookie credentials
const authApi = axios.create({
  baseURL: API,
  withCredentials: true,
});

export default function Dashboard() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  // Dashboard data state
  const [stats, setStats] = useState(null);
  const [balance, setBalance] = useState(null);
  const [ledger, setLedger] = useState([]);
  const [withdrawals, setWithdrawals] = useState([]);
  const [loadingStats, setLoadingStats] = useState(true);

  // Create drain form state
  const [createOpen, setCreateOpen] = useState(false);
  const [drainName, setDrainName] = useState("");
  const [drainAmounts, setDrainAmounts] = useState("5, 10, 50");
  const [drainMode, setDrainMode] = useState("fixed");
  const [drainMaxLimit, setDrainMaxLimit] = useState("");
  const [creating, setCreating] = useState(false);

  // Withdrawal state
  const [withdrawOpen, setWithdrawOpen] = useState(false);
  const [withdrawAmount, setWithdrawAmount] = useState("");
  const [withdrawWallet, setWithdrawWallet] = useState("");
  const [withdrawNetwork, setWithdrawNetwork] = useState("EVM");
  const [withdrawing, setWithdrawing] = useState(false);

  // Wallet settings state
  const [walletSettingsOpen, setWalletSettingsOpen] = useState(false);
  const [savedWallet, setSavedWallet] = useState("");
  const [savedNetwork, setSavedNetwork] = useState("EVM");
  const [savingWallet, setSavingWallet] = useState(false);

  /**
   * Fetch all dashboard data from backend.
   * Each API call is independent - if one fails, others still update.
   * Also handles JWT token refresh automatically.
   */
  const fetchDashboard = useCallback(async (isRefresh = false) => {
    // Helper: makes an API call with automatic token refresh on 401
    const fetchWithRefresh = async (url) => {
      try {
        const res = await authApi.get(url);
        return res.data;
      } catch (e) {
        if (e.response?.status === 401) {
          // Try refreshing the JWT access token
          try {
            await authApi.post("/auth/refresh");
            const res = await authApi.get(url);
            return res.data;
          } catch {
            // Both token and refresh failed - redirect to login
            if (!isRefresh) navigate("/", { replace: true });
            return null;
          }
        }
        return null;
      }
    };

    // Fetch all data independently (one failure doesn't block others)
    const [statsData, balanceData, ledgerData, wdData, walletData] = await Promise.all([
      fetchWithRefresh("/dashboard/stats"),
      fetchWithRefresh("/balance"),
      fetchWithRefresh("/ledger"),
      fetchWithRefresh("/withdrawals"),
      fetchWithRefresh("/profile/wallet"),
    ]);

    if (statsData) setStats(statsData);
    if (balanceData) setBalance(balanceData);
    if (ledgerData) setLedger(ledgerData);
    if (wdData) setWithdrawals(wdData);
    if (walletData) {
      setSavedWallet(walletData.wallet_address || "");
      setSavedNetwork(walletData.wallet_network || "EVM");
      // Pre-fill withdrawal form with saved wallet
      if (walletData.wallet_address) {
        setWithdrawWallet(walletData.wallet_address);
        setWithdrawNetwork(walletData.wallet_network || "EVM");
      }
    }

    setLoadingStats(false);
  }, [navigate]);

  // Initial load
  useEffect(() => {
    fetchDashboard();
  }, [fetchDashboard]);

  // Auto-refresh dashboard every 15 seconds to pick up new payments
  useEffect(() => {
    const interval = setInterval(() => {
      fetchDashboard(true);
    }, 15000);
    return () => clearInterval(interval);
  }, [fetchDashboard]);

  /**
   * Create a new drain template.
   * Parses the amounts string into an array of numbers.
   */
  const handleCreateDrain = async () => {
    // Parse comma-separated amounts
    const amounts = drainAmounts
      .split(",")
      .map((s) => parseFloat(s.trim()))
      .filter((n) => !isNaN(n) && n > 0);

    if (!drainName.trim()) {
      toast.error("Please enter a drain name");
      return;
    }
    if (amounts.length === 0) {
      toast.error("Please enter at least one valid amount");
      return;
    }

    setCreating(true);
    try {
      const { data } = await authApi.post("/drains", {
        name: drainName.trim(),
        amounts,
        mode: drainMode,
        max_limit: drainMaxLimit ? parseFloat(drainMaxLimit) : null,
      });

      toast.success("Drain template created!");

      // Show Suby.fi setup warning if products weren't created
      if (data.suby_warnings && data.suby_warnings.length > 0) {
        toast.warning(
          "Drain created but Suby.fi products need setup. Check your Suby merchant dashboard for: " +
          data.suby_warnings[0],
          { duration: 8000 }
        );
      }

      setCreateOpen(false);
      setDrainName("");
      setDrainAmounts("5, 10, 50");
      setDrainMode("fixed");
      setDrainMaxLimit("");
      fetchDashboard();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Failed to create drain");
    } finally {
      setCreating(false);
    }
  };

  /**
   * Delete (deactivate) a drain template
   */
  const handleDeleteDrain = async (templateId) => {
    try {
      await authApi.delete(`/drains/${templateId}`);
      toast.success("Drain deactivated");
      fetchDashboard();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Failed to delete drain");
    }
  };

  /**
   * Copy the drain share URL to clipboard with fallback
   */
  const handleCopyLink = (shareUrl) => {
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(shareUrl).then(() => {
        toast.success("Link copied to clipboard!");
      }).catch(() => {
        fallbackCopy(shareUrl);
      });
    } else {
      fallbackCopy(shareUrl);
    }
  };

  const fallbackCopy = (text) => {
    const textArea = document.createElement("textarea");
    textArea.value = text;
    textArea.style.position = "fixed";
    textArea.style.left = "-9999px";
    document.body.appendChild(textArea);
    textArea.select();
    try {
      document.execCommand("copy");
      toast.success("Link copied to clipboard!");
    } catch {
      toast.info(`Share link: ${text}`);
    }
    document.body.removeChild(textArea);
  };

  /**
   * Request a withdrawal with wallet address
   */
  const handleWithdraw = async () => {
    const amount = parseFloat(withdrawAmount);
    if (!amount || amount <= 0) {
      toast.error("Enter a valid amount");
      return;
    }
    if (!withdrawWallet || withdrawWallet.trim().length < 10) {
      toast.error("Enter a valid wallet address");
      return;
    }
    setWithdrawing(true);
    try {
      await authApi.post("/withdrawals", {
        amount,
        wallet_address: withdrawWallet.trim(),
        wallet_network: withdrawNetwork,
      });
      toast.success("Withdrawal requested! Processing takes 3-5 business days.");
      setWithdrawOpen(false);
      setWithdrawAmount("");
      fetchDashboard();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Withdrawal failed");
    } finally {
      setWithdrawing(false);
    }
  };

  /**
   * Save wallet address to profile
   */
  const handleSaveWallet = async () => {
    if (!savedWallet || savedWallet.trim().length < 10) {
      toast.error("Enter a valid wallet address");
      return;
    }
    setSavingWallet(true);
    try {
      await authApi.put("/profile/wallet", {
        wallet_address: savedWallet.trim(),
        wallet_network: savedNetwork,
      });
      toast.success("Wallet address saved!");
      setWalletSettingsOpen(false);
      setWithdrawWallet(savedWallet.trim());
      setWithdrawNetwork(savedNetwork);
    } catch (e) {
      toast.error(e.response?.data?.detail || "Failed to save wallet");
    } finally {
      setSavingWallet(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/", { replace: true });
  };

  if (loadingStats) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-emerald-500 animate-spin" />
      </div>
    );
  }

  const templates = stats?.templates?.filter((t) => t.active) || [];

  return (
    <div className="min-h-screen bg-slate-950" data-testid="creator-dashboard">
      {/* Top Navigation Bar - Glassmorphism */}
      <header className="sticky top-0 z-50 backdrop-blur-xl bg-slate-950/60 border-b border-slate-800/50">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-emerald-500 flex items-center justify-center">
              <Zap className="w-4 h-4 text-slate-950" />
            </div>
            <span className="text-lg font-semibold tracking-tight text-slate-50 font-[Outfit]">
             SupportLoop
            </span>
          </div>

          <div className="flex items-center gap-4">
            {user?.role === "admin" && (
              <Button
                onClick={() => navigate("/admin")}
                variant="ghost"
                size="sm"
                data-testid="admin-link"
                className="text-amber-400/80 hover:text-amber-400 hover:bg-amber-400/5"
              >
                <Shield className="w-4 h-4 mr-1.5" />
                Admin
              </Button>
            )}
            <span className="text-sm text-slate-400 hidden sm:block">
              {user?.name || user?.email}
            </span>
            <Button
              onClick={handleLogout}
              variant="ghost"
              size="sm"
              data-testid="logout-button"
              className="text-slate-400 hover:text-slate-50"
            >
              <LogOut className="w-4 h-4" />
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        {/* Page Title */}
        <div className="mb-8">
          <h1 className="text-3xl sm:text-4xl font-light tracking-tighter text-slate-50 font-[Outfit]">
            Dashboard
          </h1>
          <p className="text-slate-500 text-sm mt-1">
            Manage your support links and track earnings
          </p>
        </div>

        {/* Stats Cards Row */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          <StatCard
            label="Available Balance"
            value={`$${(balance?.balance || 0).toFixed(2)}`}
            icon={<Wallet className="w-4 h-4" />}
            accent
            testId="stat-balance"
          />
          <StatCard
            label="Total Earned"
            value={`$${(balance?.total_earned || 0).toFixed(2)}`}
            icon={<TrendingUp className="w-4 h-4" />}
            testId="stat-total-earned"
          />
          <StatCard
            label="Total Payments"
            value={balance?.total_payments || 0}
            icon={<DollarSign className="w-4 h-4" />}
            testId="stat-total-payments"
          />
          <StatCard
            label="Active Sessions"
            value={stats?.active_sessions || 0}
            icon={<Users className="w-4 h-4" />}
            testId="stat-active-sessions"
          />
        </div>

        {/* Tabbed Content */}
        <Tabs defaultValue="drains" className="space-y-6">
          <TabsList className="bg-slate-900/50 border border-slate-800/60">
            <TabsTrigger
              value="drains"
              data-testid="tab-drains"
              className="data-[state=active]:bg-slate-700 data-[state=active]:text-slate-50"
            >
              My Links
            </TabsTrigger>
            <TabsTrigger
              value="ledger"
              data-testid="tab-ledger"
              className="data-[state=active]:bg-slate-700 data-[state=active]:text-slate-50"
            >
              Ledger
            </TabsTrigger>
            <TabsTrigger
              value="withdrawals"
              data-testid="tab-withdrawals"
              className="data-[state=active]:bg-slate-700 data-[state=active]:text-slate-50"
            >
              Withdrawals
            </TabsTrigger>
          </TabsList>

          {/* My Drains Tab */}
          <TabsContent value="drains">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-xl font-medium tracking-tight text-slate-50 font-[Outfit]">
                Support Templates
              </h2>
              <Button
                onClick={() => setCreateOpen(true)}
                data-testid="create-drain-button"
                className="bg-emerald-500 text-emerald-950 hover:bg-emerald-400 font-medium transition-all duration-200 hover:-translate-y-0.5"
              >
                <Plus className="w-2 h-4 mr-1" />
                 New Link
              </Button>
            </div>

            {templates.length === 0 ? (
              <div className="border border-slate-800/60 rounded-xl p-12 text-center">
                <Zap className="w-10 h-10 text-slate-700 mx-auto mb-4" />
                <p className="text-slate-400 mb-2">No support templates yet</p>
                <p className="text-slate-600 text-sm mb-6">
                  Create your first drain link to start earning
                </p>
                <Button
                  onClick={() => setCreateOpen(true)}
                  data-testid="create-first-drain-button"
                  className="bg-emerald-500 text-emerald-950 hover:bg-emerald-400"
                >
                  <Plus className="w-4 h-4 mr-2" />
                  Create Support
                </Button>
              </div>
            ) : (
              <div className="space-y-3">
                {templates.map((t, i) => (
                  <div
                    key={t.template_id}
                    className="border border-slate-800/60 rounded-xl p-5 hover:border-slate-700 transition-all duration-300 animate-fade-in-up"
                    style={{ animationDelay: `${i * 50}ms` }}
                    data-testid={`drain-template-${t.template_id}`}
                  >
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-3 mb-2">
                          <h3 className="text-base font-medium text-slate-50">
                            {t.name}
                          </h3>
                          <Badge
                            variant="outline"
                            className="border-slate-700 text-slate-400 text-xs capitalize"
                          >
                            {t.mode}
                          </Badge>
                        </div>

                        {/* Amount chips */}
                        <div className="flex flex-wrap gap-1.5 mb-3">
                          {t.amounts.map((amt) => (
                            <span
                              key={amt}
                              className="px-2.5 py-0.5 rounded-md bg-slate-800/50 text-slate-300 text-xs tabular-nums border border-slate-800"
                            >
                              ${amt}
                            </span>
                          ))}
                          {t.max_limit && (
                            <span className="px-2.5 py-0.5 rounded-md bg-amber-500/5 text-amber-400/80 text-xs tabular-nums border border-amber-500/10">
                              limit: ${t.max_limit}
                            </span>
                          )}
                        </div>

                        {/* Stats row */}
                        <div className="flex gap-4 text-xs text-slate-500">
                          <span>{t.total_sessions || 0} sessions</span>
                          <span className="tabular-nums">
                            ${(t.total_earned || 0).toFixed(2)} earned
                          </span>
                        </div>
                      </div>

                      {/* Actions */}
                      <div className="flex items-center gap-2 ml-4">
                        <Button
                          onClick={() => handleCopyLink(t.share_url)}
                          variant="ghost"
                          size="sm"
                          data-testid={`copy-link-${t.template_id}`}
                          className="text-slate-400 hover:text-emerald-400"
                        >
                          <Copy className="w-4 h-4" />
                        </Button>
                        <Button
                          onClick={() => window.open(t.share_url, "_blank")}
                          variant="ghost"
                          size="sm"
                          data-testid={`open-link-${t.template_id}`}
                          className="text-slate-400 hover:text-slate-50"
                        >
                          <ExternalLink className="w-4 h-4" />
                        </Button>
                        <DropdownMenu>
                          <DropdownMenuTrigger asChild>
                            <Button
                              variant="ghost"
                              size="sm"
                              className="text-slate-400 hover:text-slate-50"
                              data-testid={`drain-menu-${t.template_id}`}
                            >
                              <MoreVertical className="w-4 h-4" />
                            </Button>
                          </DropdownMenuTrigger>
                          <DropdownMenuContent
                            align="end"
                            className="bg-slate-900 border-slate-800"
                          >
                            <DropdownMenuItem
                              onClick={() => handleDeleteDrain(t.template_id)}
                              className="text-rose-400 hover:text-rose-300 focus:text-rose-300 focus:bg-rose-500/10"
                              data-testid={`delete-drain-${t.template_id}`}
                            >
                              <Trash2 className="w-4 h-4 mr-2" />
                              Deactivate
                            </DropdownMenuItem>
                          </DropdownMenuContent>
                        </DropdownMenu>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </TabsContent>

          {/* Ledger Tab */}
          <TabsContent value="ledger">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-xl font-medium tracking-tight text-slate-50 font-[Outfit]">
                Transaction Ledger
              </h2>
              <p className="text-xs text-slate-500">Source of truth for all payments</p>
            </div>

            {ledger.length === 0 ? (
              <div className="border border-slate-800/60 rounded-xl p-12 text-center">
                <DollarSign className="w-10 h-10 text-slate-700 mx-auto mb-4" />
                <p className="text-slate-400">No transactions yet</p>
                <p className="text-slate-600 text-sm mt-1">
                  Payments will appear here once users start paying
                </p>
              </div>
            ) : (
              <div className="border border-slate-800/60 rounded-xl overflow-hidden">
                <Table>
                  <TableHeader>
                    <TableRow className="border-slate-800/60 hover:bg-transparent">
                      <TableHead className="text-slate-500 text-xs uppercase tracking-wider">
                        Date
                      </TableHead>
                      <TableHead className="text-slate-500 text-xs uppercase tracking-wider">
                        Amount
                      </TableHead>
                      <TableHead className="text-slate-500 text-xs uppercase tracking-wider">
                        Your Earning
                      </TableHead>
                      <TableHead className="text-slate-500 text-xs uppercase tracking-wider">
                        Platform Fee
                      </TableHead>
                      <TableHead className="text-slate-500 text-xs uppercase tracking-wider">
                        Source
                      </TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {ledger.map((entry, i) => (
                      <TableRow
                        key={entry.ledger_id}
                        className="border-slate-800/40 hover:bg-slate-900/50"
                        data-testid={`ledger-row-${i}`}
                      >
                        <TableCell className="text-slate-400 text-sm">
                          {new Date(entry.created_at).toLocaleDateString()}
                        </TableCell>
                        <TableCell className="text-slate-50 font-medium tabular-nums">
                          ${entry.amount.toFixed(2)}
                        </TableCell>
                        <TableCell className="text-emerald-400 tabular-nums">
                          +${entry.creator_earning.toFixed(2)}
                        </TableCell>
                        <TableCell className="text-slate-500 tabular-nums">
                          ${entry.platform_fee.toFixed(2)}
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant="outline"
                            className="border-slate-700 text-slate-400 text-xs"
                          >
                            {entry.payment_source || "N/A"}
                          </Badge>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}
          </TabsContent>

          {/* Withdrawals Tab */}
          <TabsContent value="withdrawals">
            <div className="flex items-center justify-between mb-6">
              <div>
                <h2 className="text-xl font-medium tracking-tight text-slate-50 font-[Outfit]">
                  Withdrawals
                </h2>
                <p className="text-xs text-slate-500 mt-1">
                  Available: <span className="text-emerald-400 tabular-nums">${(balance?.balance || 0).toFixed(2)}</span>
                  {" | "}Processing: 3-5 business days
                </p>
              </div>
              <div className="flex gap-2">
                <Button
                  onClick={() => setWalletSettingsOpen(true)}
                  variant="outline"
                  data-testid="wallet-settings-button"
                  className="border-slate-700 text-slate-300 hover:bg-slate-800"
                >
                  <Wallet className="w-4 h-4 mr-2" />
                  {savedWallet ? "Wallet Set" : "Set Wallet"}
                </Button>
                <Button
                  onClick={() => setWithdrawOpen(true)}
                  disabled={!balance?.balance || balance.balance <= 0}
                  data-testid="request-withdrawal-button"
                  className="bg-emerald-500 text-emerald-950 hover:bg-emerald-400 font-medium transition-all duration-200 hover:-translate-y-0.5"
                >
                  <ArrowDownToLine className="w-4 h-4 mr-2" />
                  Withdraw
                </Button>
              </div>
            </div>

            {/* Saved wallet display */}
            {savedWallet && (
              <div className="mb-4 p-4 border border-slate-800/60 rounded-xl bg-slate-900/30">
                <p className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-1">Default Payout Wallet</p>
                <p className="text-sm text-slate-300 font-mono break-all">{savedWallet}</p>
                <p className="text-xs text-slate-500 mt-1">Network: {savedNetwork}</p>
              </div>
            )}

            {withdrawals.length === 0 ? (
              <div className="border border-slate-800/60 rounded-xl p-12 text-center">
                <Wallet className="w-10 h-10 text-slate-700 mx-auto mb-4" />
                <p className="text-slate-400">No withdrawals yet</p>
                <p className="text-slate-600 text-sm mt-1">
                  Request a withdrawal when you have available balance
                </p>
              </div>
            ) : (
              <div className="space-y-3">
                {withdrawals.map((wd, i) => (
                  <div
                    key={wd.withdrawal_id}
                    className="border border-slate-800/60 rounded-xl p-5 animate-fade-in-up"
                    style={{ animationDelay: `${i * 50}ms` }}
                    data-testid={`withdrawal-${wd.withdrawal_id}`}
                  >
                    <div className="flex items-start justify-between">
                      <div>
                        <p className="text-slate-50 font-medium tabular-nums text-lg">
                          ${wd.amount.toFixed(2)} USDC
                        </p>
                        {wd.wallet_address && (
                          <p className="text-xs text-slate-500 font-mono mt-1 break-all max-w-xs">
                            To: {wd.wallet_address}
                          </p>
                        )}
                        <p className="text-xs text-slate-600 mt-1">
                          {new Date(wd.created_at).toLocaleDateString()} at{" "}
                          {new Date(wd.created_at).toLocaleTimeString()}
                          {wd.wallet_network && <span className="ml-2">({wd.wallet_network})</span>}
                        </p>
                        {wd.tx_hash && (
                          <p className="text-xs text-emerald-400/70 font-mono mt-1">
                            TX: {wd.tx_hash}
                          </p>
                        )}
                      </div>
                      <Badge
                        variant="outline"
                        className={`capitalize text-xs ${
                          wd.status === "completed"
                            ? "border-emerald-500/20 text-emerald-400 bg-emerald-500/5"
                            : wd.status === "rejected"
                            ? "border-rose-500/20 text-rose-400 bg-rose-500/5"
                            : "border-amber-500/20 text-amber-400 bg-amber-500/5"
                        }`}
                        data-testid={`withdrawal-status-${wd.withdrawal_id}`}
                      >
                        {wd.status === "completed" && <CheckCircle2 className="w-3 h-3 mr-1" />}
                        {wd.status === "pending" && <CircleDot className="w-3 h-3 mr-1" />}
                        {wd.status}
                      </Badge>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </TabsContent>
        </Tabs>
      </main>

      {/* Create Drain Dialog */}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent className="bg-slate-900 border-slate-800 text-slate-50 sm:max-w-md"
                       data-testid="create-drain-dialog">
          <DialogHeader>
            <DialogTitle className="text-slate-50 font-[Outfit]">
              Create New Drain
            </DialogTitle>
            <DialogDescription className="text-slate-400">
              Set up a payment loop that users can interact with via a shareable link.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-4 py-2">
            {/* Drain name */}
            <div>
              <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                Drain Name
              </label>
              <Input
                value={drainName}
                onChange={(e) => setDrainName(e.target.value)}
                placeholder="e.g. Support My Project"
                data-testid="drain-name-input"
                className="bg-slate-800/50 border-slate-700 text-slate-50 placeholder:text-slate-600 focus:border-emerald-500/50"
              />
            </div>

            {/* Amount options */}
            <div>
              <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                Amount Options (comma-separated, in USD)
              </label>
              <Input
                value={drainAmounts}
                onChange={(e) => setDrainAmounts(e.target.value)}
                placeholder="5, 10, 50"
                data-testid="drain-amounts-input"
                className="bg-slate-800/50 border-slate-700 text-slate-50 placeholder:text-slate-600 focus:border-emerald-500/50"
              />
              <p className="text-xs text-slate-600 mt-1">
                Each amount creates a separate payment option
              </p>
            </div>

            {/* Mode selector */}
            <div>
              <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                Mode
              </label>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setDrainMode("fixed")}
                  data-testid="mode-fixed-button"
                  className={`flex-1 py-2.5 px-4 rounded-lg text-sm font-medium transition-all ${
                    drainMode === "fixed"
                      ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                      : "bg-slate-800/50 text-slate-400 border border-slate-700 hover:border-slate-600"
                  }`}
                >
                  Fixed
                  <span className="block text-xs text-slate-500 mt-0.5">User picks amount</span>
                </button>
                <button
                  type="button"
                  onClick={() => setDrainMode("random")}
                  data-testid="mode-random-button"
                  className={`flex-1 py-2.5 px-4 rounded-lg text-sm font-medium transition-all ${
                    drainMode === "random"
                      ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                      : "bg-slate-800/50 text-slate-400 border border-slate-700 hover:border-slate-600"
                  }`}
                >
                  Random
                  <span className="block text-xs text-slate-500 mt-0.5">Random from list</span>
                </button>
              </div>
            </div>

            {/* Max limit (optional) */}
            <div>
              <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                Max Limit per Session (optional)
              </label>
              <Input
                type="number"
                value={drainMaxLimit}
                onChange={(e) => setDrainMaxLimit(e.target.value)}
                placeholder="No limit"
                data-testid="drain-max-limit-input"
                className="bg-slate-800/50 border-slate-700 text-slate-50 placeholder:text-slate-600 focus:border-emerald-500/50"
              />
              <p className="text-xs text-slate-600 mt-1">
                Session stops automatically when limit is reached
              </p>
            </div>
          </div>

          <DialogFooter>
            <Button
              onClick={handleCreateDrain}
              disabled={creating}
              data-testid="confirm-create-drain-button"
              className="w-full bg-emerald-500 text-emerald-950 hover:bg-emerald-400 font-semibold"
            >
              {creating ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <>
                  <Plus className="w-4 h-4 mr-2" />
                  Create Drain Template
                </>
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Withdraw Dialog - with wallet address + warnings */}
      <Dialog open={withdrawOpen} onOpenChange={setWithdrawOpen}>
        <DialogContent className="bg-slate-900 border-slate-800 text-slate-50 sm:max-w-md"
                       data-testid="withdraw-dialog">
          <DialogHeader>
            <DialogTitle className="text-slate-50 font-[Outfit]">
              Request Withdrawal
            </DialogTitle>
            <DialogDescription className="text-slate-400">
              Available: <span className="text-emerald-400 tabular-nums font-medium">${(balance?.balance || 0).toFixed(2)}</span>
              {" | "}Paid out in USDC
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-4 py-2">
            {/* Amount */}
            <div>
              <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                Amount (USD)
              </label>
              <Input
                type="number"
                step="0.01"
                value={withdrawAmount}
                onChange={(e) => setWithdrawAmount(e.target.value)}
                placeholder="Enter amount"
                data-testid="withdraw-amount-input"
                className="bg-slate-800/50 border-slate-700 text-slate-50 placeholder:text-slate-600 focus:border-emerald-500/50"
              />
            </div>

            {/* Wallet address */}
            <div>
              <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                Payout Wallet Address
              </label>
              <Input
                type="text"
                value={withdrawWallet}
                onChange={(e) => setWithdrawWallet(e.target.value)}
                placeholder="0x... or your Solana address"
                data-testid="withdraw-wallet-input"
                className="bg-slate-800/50 border-slate-700 text-slate-50 placeholder:text-slate-600 focus:border-emerald-500/50 font-mono text-sm"
              />
            </div>

            {/* Network selector */}
            <div>
              <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                Network
              </label>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setWithdrawNetwork("EVM")}
                  data-testid="network-evm-button"
                  className={`flex-1 py-2 px-3 rounded-lg text-sm font-medium transition-all ${
                    withdrawNetwork === "EVM"
                      ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                      : "bg-slate-800/50 text-slate-400 border border-slate-700 hover:border-slate-600"
                  }`}
                >
                  EVM (Ethereum/BSC/Polygon)
                </button>
                <button
                  type="button"
                  onClick={() => setWithdrawNetwork("SOL")}
                  data-testid="network-sol-button"
                  className={`flex-1 py-2 px-3 rounded-lg text-sm font-medium transition-all ${
                    withdrawNetwork === "SOL"
                      ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                      : "bg-slate-800/50 text-slate-400 border border-slate-700 hover:border-slate-600"
                  }`}
                >
                  Solana
                </button>
              </div>
            </div>

            {/* WARNING - Double check address */}
            <div className="p-3 rounded-lg bg-amber-500/5 border border-amber-500/20">
              <div className="flex gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-400 flex-shrink-0 mt-0.5" />
                <div>
                  <p className="text-amber-400 text-xs font-semibold mb-1">
                    Double-check your wallet address
                  </p>
                  <p className="text-amber-400/60 text-xs leading-relaxed">
                    If the address is incorrect, your funds will not reach you and cannot be recovered. 
                    Withdrawals are processed within 3-5 business days.
                  </p>
                </div>
              </div>
            </div>
          </div>

          <DialogFooter>
            <Button
              onClick={handleWithdraw}
              disabled={withdrawing || !withdrawWallet}
              data-testid="confirm-withdraw-button"
              className="w-full bg-emerald-500 text-emerald-950 hover:bg-emerald-400 font-semibold"
            >
              {withdrawing ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <>
                  <ArrowDownToLine className="w-4 h-4 mr-2" />
                  Request Withdrawal
                </>
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Wallet Settings Dialog */}
      <Dialog open={walletSettingsOpen} onOpenChange={setWalletSettingsOpen}>
        <DialogContent className="bg-slate-900 border-slate-800 text-slate-50 sm:max-w-md"
                       data-testid="wallet-settings-dialog">
          <DialogHeader>
            <DialogTitle className="text-slate-50 font-[Outfit]">
              Payout Wallet Settings
            </DialogTitle>
            <DialogDescription className="text-slate-400">
              Set your default wallet address for USDC withdrawals
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-4 py-2">
            <div>
              <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                Wallet Address
              </label>
              <Input
                type="text"
                value={savedWallet}
                onChange={(e) => setSavedWallet(e.target.value)}
                placeholder="0x... or your Solana address"
                data-testid="saved-wallet-input"
                className="bg-slate-800/50 border-slate-700 text-slate-50 placeholder:text-slate-600 focus:border-emerald-500/50 font-mono text-sm"
              />
            </div>

            <div>
              <label className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500 mb-2 block">
                Network
              </label>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setSavedNetwork("EVM")}
                  data-testid="settings-network-evm"
                  className={`flex-1 py-2 px-3 rounded-lg text-sm font-medium transition-all ${
                    savedNetwork === "EVM"
                      ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                      : "bg-slate-800/50 text-slate-400 border border-slate-700"
                  }`}
                >
                  EVM
                </button>
                <button
                  type="button"
                  onClick={() => setSavedNetwork("SOL")}
                  data-testid="settings-network-sol"
                  className={`flex-1 py-2 px-3 rounded-lg text-sm font-medium transition-all ${
                    savedNetwork === "SOL"
                      ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30"
                      : "bg-slate-800/50 text-slate-400 border border-slate-700"
                  }`}
                >
                  Solana
                </button>
              </div>
            </div>

            <div className="p-3 rounded-lg bg-amber-500/5 border border-amber-500/20">
              <p className="text-amber-400/60 text-xs leading-relaxed">
                This address will be pre-filled when you request withdrawals.
                Always double-check before confirming.
              </p>
            </div>
          </div>

          <DialogFooter>
            <Button
              onClick={handleSaveWallet}
              disabled={savingWallet}
              data-testid="save-wallet-button"
              className="w-full bg-emerald-500 text-emerald-950 hover:bg-emerald-400 font-semibold"
            >
              {savingWallet ? <Loader2 className="w-4 h-4 animate-spin" /> : "Save Wallet Address"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

/**
 * StatCard - Reusable stats display card
 * Uses the "Technical Grid Border" look from design guidelines.
 */
function StatCard({ label, value, icon, accent, testId }) {
  return (
    <div
      className={`border rounded-xl p-5 transition-all duration-300 hover:shadow-2xl ${
        accent
          ? "border-emerald-500/20 hover:border-emerald-500/40"
          : "border-slate-800/60 hover:border-slate-700"
      }`}
      data-testid={testId}
    >
      <div className="flex items-center gap-2 mb-3">
        <span className={accent ? "text-emerald-500" : "text-slate-500"}>
          {icon}
        </span>
        <span className="text-xs uppercase tracking-[0.2em] font-bold text-slate-500">
          {label}
        </span>
      </div>
      <p
        className={`text-2xl font-semibold tracking-tight font-[Outfit] tabular-nums ${
          accent ? "text-emerald-400" : "text-slate-50"
        }`}
      >
        {value}
      </p>
    </div>
  );
}
