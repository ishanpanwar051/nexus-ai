"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Bell,
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  Key,
  LifeBuoy,
  RefreshCw,
  Save,
  ShieldCheck,
  Store,
  Users,
} from "lucide-react";
import { api } from "@/lib/api";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Input,
  Select,
  Textarea,
} from "@/components/ui";
import { useToast } from "@/components/ui/Toast";

type SettingsTab =
  | "store"
  | "shopify"
  | "assistant"
  | "support"
  | "team"
  | "notifications"
  | "security";

const TABS: Array<{ id: SettingsTab; label: string; icon: any }> = [
  { id: "store", label: "Store Profile", icon: Store },
  { id: "shopify", label: "Shopify Connection", icon: RefreshCw },
  { id: "assistant", label: "AI Assistant", icon: Bot },
  { id: "support", label: "Support Preferences", icon: LifeBuoy },
  { id: "team", label: "Team Members", icon: Users },
  { id: "notifications", label: "Notifications", icon: Bell },
  { id: "security", label: "Security", icon: ShieldCheck },
];

export default function SettingsPage() {
  const { showToast } = useToast();
  const [activeTab, setActiveTab] = useState<SettingsTab>("store");

  // Store Profile
  const [tenantName, setTenantName] = useState("");
  const [tenantSlug, setTenantSlug] = useState("store-alpha");
  const [domain, setDomain] = useState("");
  const [plan, setPlan] = useState("growth");
  const [existingSettings, setExistingSettings] = useState<Record<string, any>>({});

  // Shopify Connection
  const [shopifyConnected, setShopifyConnected] = useState(false);
  const [connectedShopDomain, setConnectedShopDomain] = useState<string | null>(null);
  const [installedAt, setInstalledAt] = useState<string | null>(null);
  const [demoMode, setDemoMode] = useState(false);
  const [connecting, setConnecting] = useState(false);

  // AI Assistant
  const [assistantName, setAssistantName] = useState("Aria");
  const [welcomeMessage, setWelcomeMessage] = useState(
    "Hi! I'm Aria, your store assistant. How can I help you today?"
  );
  const [languages, setLanguages] = useState("English, Hindi, Hinglish");
  const [tone, setTone] = useState("friendly_professional");
  const [autoEscalate, setAutoEscalate] = useState(true);
  const [showAdvancedAI, setShowAdvancedAI] = useState(false);
  const [confidenceThreshold, setConfidenceThreshold] = useState(0.72);
  const [maxLoops, setMaxLoops] = useState(3);

  // Support Preferences & Approvals
  const [requireRefundApproval, setRequireRefundApproval] = useState(true);
  const [requireCancelApproval, setRequireCancelApproval] = useState(true);
  const [requireReplaceApproval, setRequireReplaceApproval] = useState(true);

  // Notifications
  const [notifyEscalations, setNotifyEscalations] = useState(true);
  const [notifyApprovals, setNotifyApprovals] = useState(true);

  // Team & Security
  const [currentUser, setCurrentUser] = useState<any>(null);
  const [piiScrubbing, setPiiScrubbing] = useState(true);
  const [saving, setSaving] = useState(false);

  const embedCode = `<script src="http://localhost:3000/widget.js" data-tenant="${tenantSlug}" defer></script>`;

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("shopify") === "connected") {
      showToast(`Shopify store "${params.get("shop") || ""}" connected successfully!`, "success");
    }

    async function loadAll() {
      try {
        const res = await api.getCurrentTenant();
        if (res.data) {
          setTenantName(res.data.name || "");
          setTenantSlug(res.data.slug || "store-alpha");
          setDomain(res.data.primary_domain || "");
          setPlan(res.data.plan || "growth");
          const s = res.data.settings || {};
          setExistingSettings(s);
          if (typeof s.demo_mode === "boolean") setDemoMode(s.demo_mode);
          if (typeof s.assistant_name === "string") setAssistantName(s.assistant_name);
          if (typeof s.welcome_message === "string") setWelcomeMessage(s.welcome_message);
          if (typeof s.supported_languages === "string") setLanguages(s.supported_languages);
          if (typeof s.bot_tone === "string") setTone(s.bot_tone);
          if (typeof s.auto_escalate_low_confidence === "boolean")
            setAutoEscalate(s.auto_escalate_low_confidence);
          if (typeof s.confidence_threshold === "number")
            setConfidenceThreshold(s.confidence_threshold);
          if (typeof s.max_agent_loops === "number") setMaxLoops(s.max_agent_loops);
          if (typeof s.pii_scrubbing_enabled === "boolean") setPiiScrubbing(s.pii_scrubbing_enabled);
          if (Array.isArray(s.sensitive_actions)) {
            setRequireRefundApproval(s.sensitive_actions.includes("REFUND"));
            setRequireCancelApproval(s.sensitive_actions.includes("CANCEL_ORDER"));
            setRequireReplaceApproval(s.sensitive_actions.includes("REPLACEMENT"));
          }
          if (s.notifications) {
            setNotifyEscalations(Boolean(s.notifications.escalations ?? true));
            setNotifyApprovals(Boolean(s.notifications.approvals ?? true));
          }
        }
      } catch {}

      try {
        const shopRes = await api.getShopifyStatus();
        if (shopRes.data) {
          setShopifyConnected(Boolean(shopRes.data.connected));
          setConnectedShopDomain(shopRes.data.shop_domain || null);
          setInstalledAt(shopRes.data.installed_at || null);
        }
      } catch {}

      try {
        const meRes = await api.getMe();
        if (meRes.data) setCurrentUser(meRes.data);
      } catch {}
    }
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSaveSettings = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setSaving(true);
    const sensitiveActions: string[] = [];
    if (requireRefundApproval) sensitiveActions.push("REFUND");
    if (requireCancelApproval) sensitiveActions.push("CANCEL_ORDER");
    if (requireReplaceApproval) sensitiveActions.push("REPLACEMENT");

    const mergedSettings = {
      ...existingSettings,
      demo_mode: demoMode,
      assistant_name: assistantName.trim() || "Aria",
      welcome_message: welcomeMessage.trim(),
      supported_languages: languages.trim(),
      bot_tone: tone,
      auto_escalate_low_confidence: autoEscalate,
      confidence_threshold: confidenceThreshold,
      max_agent_loops: maxLoops,
      pii_scrubbing_enabled: piiScrubbing,
      sensitive_actions: sensitiveActions,
      notifications: {
        escalations: notifyEscalations,
        approvals: notifyApprovals,
      },
    };

    try {
      await api.updateCurrentTenant({
        name: tenantName.trim() || undefined,
        primary_domain: domain.trim() || undefined,
        plan,
        settings: mergedSettings,
      });
      setExistingSettings(mergedSettings);
      showToast("Settings saved cleanly.", "success");
    } catch (err: any) {
      showToast(err?.message || "Failed to save settings (store owner session required).", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleConnectDirect = async () => {
    if (!domain.trim()) return;
    setConnecting(true);
    try {
      const res = await api.connectShopifyStore(domain.trim());
      setShopifyConnected(true);
      setConnectedShopDomain(res.data?.shop_domain || domain.trim());
      showToast("Shopify store connected cleanly.", "success");
    } catch (err: any) {
      showToast(err?.message || "Could not connect Shopify store.", "error");
    } finally {
      setConnecting(false);
    }
  };

  const handleOAuthInstall = async () => {
    if (!domain.trim()) return;
    setConnecting(true);
    try {
      const res = await api.getShopifyAuthUrl(domain.trim());
      if (res.data) window.location.href = res.data;
    } catch (err: any) {
      showToast(err?.message || "Could not start Shopify OAuth flow.", "error");
      setConnecting(false);
    }
  };

  const copyText = (value: string, label: string) => {
    navigator.clipboard.writeText(value);
    showToast(`${label} copied to clipboard.`, "success");
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Settings</h1>
          <p className="text-sm text-slate-600 mt-1">
            Manage your store profile, Shopify connection, Aria assistant preferences, and security.
          </p>
        </div>

        <Button onClick={() => handleSaveSettings()} loading={saving}>
          <Save className="w-4 h-4" /> Save Changes
        </Button>
      </div>

      {/* Horizontal Settings Sections Nav + Content */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Navigation Pills */}
        <Card className="lg:col-span-3 p-2 space-y-0.5">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-sm font-medium text-left ${
                  active
                    ? "bg-indigo-950 text-white"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                <Icon className={`w-4 h-4 shrink-0 ${active ? "text-white" : "text-slate-400"}`} />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </Card>

        {/* Right Section Panel */}
        <div className="lg:col-span-9 space-y-6">
          {activeTab === "store" && (
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Store Profile</CardTitle>
                  <CardDescription>Basic information about your store brand and workspace</CardDescription>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <Input
                    label="Store Brand Name"
                    value={tenantName}
                    onChange={(e) => setTenantName(e.target.value)}
                    placeholder="Velocita Bikes"
                  />
                  <Input
                    label="Workspace Identifier"
                    value={tenantSlug}
                    disabled
                    hint="Used when embedding the customer chat widget"
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <Input
                    label="Primary Domain"
                    value={domain}
                    onChange={(e) => setDomain(e.target.value)}
                    placeholder="velocita-bikes.myshopify.com"
                  />
                  <Select label="Plan" value={plan} onChange={(e) => setPlan(e.target.value)}>
                    <option value="starter">Starter</option>
                    <option value="growth">Growth</option>
                    <option value="enterprise">Enterprise</option>
                  </Select>
                </div>

                <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                  <span>Need a guided walkthrough of setup steps?</span>
                  <Link href="/onboarding" className="font-medium text-blue-600 hover:underline">
                    Open Setup Wizard →
                  </Link>
                </div>
              </CardContent>
            </Card>
          )}

          {activeTab === "shopify" && (
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Shopify Connection</CardTitle>
                  <CardDescription>
                    Synchronize orders, fulfillment tracking, and catalog availability
                  </CardDescription>
                </div>
                <Badge variant={shopifyConnected ? "success" : "neutral"}>
                  {shopifyConnected ? "Connected" : "Disconnected"}
                </Badge>
              </CardHeader>
              <CardContent className="space-y-5">
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
                  <div>
                    <span className="text-slate-500 block">Connection Status</span>
                    <strong className="text-slate-900 mt-0.5 block">
                      {shopifyConnected ? "Connected" : "Not Connected"}
                    </strong>
                  </div>
                  <div>
                    <span className="text-slate-500 block">Store Domain</span>
                    <strong className="text-slate-900 mt-0.5 block font-mono truncate">
                      {connectedShopDomain || domain || "—"}
                    </strong>
                  </div>
                  <div>
                    <span className="text-slate-500 block">Last Synchronization</span>
                    <strong className="text-slate-900 mt-0.5 block">
                      {installedAt ? new Date(installedAt).toLocaleString() : "Not synced yet"}
                    </strong>
                  </div>
                </div>

                <Input
                  label="Shopify Store Domain"
                  value={domain}
                  onChange={(e) => setDomain(e.target.value)}
                  placeholder="your-store.myshopify.com"
                />

                <div className="flex flex-wrap gap-2.5">
                  <Button type="button" onClick={handleConnectDirect} loading={connecting}>
                    <RefreshCw className="w-4 h-4" />
                    {shopifyConnected ? "Reconnect Store" : "Connect Store"}
                  </Button>
                  <Button type="button" variant="outline" onClick={handleOAuthInstall} loading={connecting}>
                    Browser OAuth Authorize
                  </Button>
                </div>

                <label className="flex items-start gap-3 p-3.5 rounded-xl border border-slate-200 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={demoMode}
                    onChange={(e) => setDemoMode(e.target.checked)}
                    className="mt-0.5 rounded border-slate-300 text-indigo-950"
                  />
                  <div className="text-xs">
                    <span className="font-semibold text-slate-900 block">
                      Allow Demo Mode when store is disconnected
                    </span>
                    <span className="text-slate-500">
                      Live stores never fall back to demo catalog or sample orders unless explicitly enabled here.
                    </span>
                  </div>
                </label>
              </CardContent>
            </Card>
          )}

          {activeTab === "assistant" && (
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>AI Assistant Settings</CardTitle>
                  <CardDescription>
                    Customize Aria&apos;s name, greeting, languages, and escalation behavior
                  </CardDescription>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <Input
                    label="Assistant Name"
                    value={assistantName}
                    onChange={(e) => setAssistantName(e.target.value)}
                  />
                  <Select
                    label="Response Behavior"
                    value={tone}
                    onChange={(e) => setTone(e.target.value)}
                  >
                    <option value="friendly_professional">Warm &amp; Helpful (Recommended)</option>
                    <option value="concise_direct">Brief &amp; Direct</option>
                    <option value="technical_advisor">Detailed Product Specialist</option>
                  </Select>
                </div>

                <Input
                  label="Supported Languages"
                  value={languages}
                  onChange={(e) => setLanguages(e.target.value)}
                  hint="Aria replies naturally in the shopper's preferred language."
                />

                <Textarea
                  label="Welcome Message"
                  rows={3}
                  value={welcomeMessage}
                  onChange={(e) => setWelcomeMessage(e.target.value)}
                />

                <label className="flex items-start gap-3 p-3.5 rounded-xl border border-slate-200 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={autoEscalate}
                    onChange={(e) => setAutoEscalate(e.target.checked)}
                    className="mt-0.5 rounded border-slate-300 text-indigo-950"
                  />
                  <div className="text-xs">
                    <span className="font-semibold text-slate-900 block">
                      Escalate uncertain questions to a human agent
                    </span>
                    <span className="text-slate-500">
                      Instead of guessing when policy coverage is unclear, Aria creates a support ticket for your team.
                    </span>
                  </div>
                </label>

                {/* Optional Collapsed Technical Controls */}
                <div className="border border-slate-200 rounded-xl overflow-hidden">
                  <button
                    type="button"
                    onClick={() => setShowAdvancedAI((v) => !v)}
                    className="w-full px-4 py-3 bg-slate-50 flex items-center justify-between text-xs font-medium text-slate-700"
                  >
                    <span>Advanced Assistant Thresholds</span>
                    {showAdvancedAI ? (
                      <ChevronUp className="w-4 h-4" />
                    ) : (
                      <ChevronDown className="w-4 h-4" />
                    )}
                  </button>
                  {showAdvancedAI && (
                    <div className="p-4 space-y-4 text-xs">
                      <div>
                        <div className="flex justify-between mb-1">
                          <span className="font-medium text-slate-700">Minimum Grounding Confidence</span>
                          <span className="font-mono text-indigo-950 font-semibold">
                            {Math.round(confidenceThreshold * 100)}%
                          </span>
                        </div>
                        <input
                          type="range"
                          min={0.4}
                          max={0.95}
                          step={0.01}
                          value={confidenceThreshold}
                          onChange={(e) => setConfidenceThreshold(parseFloat(e.target.value))}
                          className="w-full accent-indigo-950"
                        />
                      </div>
                      <Input
                        label="Maximum Reasoning Steps"
                        type="number"
                        min={1}
                        max={4}
                        value={maxLoops}
                        onChange={(e) => setMaxLoops(Number(e.target.value) || 3)}
                      />
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>
          )}

          {activeTab === "support" && (
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Support Preferences</CardTitle>
                  <CardDescription>
                    Choose which sensitive order operations require human approval before execution
                  </CardDescription>
                </div>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                {[
                  {
                    label: "Require manager approval before initiating a refund",
                    checked: requireRefundApproval,
                    onChange: setRequireRefundApproval,
                  },
                  {
                    label: "Require manager approval before canceling an order",
                    checked: requireCancelApproval,
                    onChange: setRequireCancelApproval,
                  },
                  {
                    label: "Require manager approval before creating a replacement",
                    checked: requireReplaceApproval,
                    onChange: setRequireReplaceApproval,
                  },
                ].map((opt, idx) => (
                  <label
                    key={idx}
                    className="flex items-center gap-3 p-3.5 rounded-xl border border-slate-200 cursor-pointer"
                  >
                    <input
                      type="checkbox"
                      checked={opt.checked}
                      onChange={(e) => opt.onChange(e.target.checked)}
                      className="rounded border-slate-300 text-indigo-950"
                    />
                    <span className="font-medium text-slate-800">{opt.label}</span>
                  </label>
                ))}
              </CardContent>
            </Card>
          )}

          {activeTab === "team" && (
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Team Members</CardTitle>
                  <CardDescription>Staff members with access to this workspace</CardDescription>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                {currentUser ? (
                  <div className="border border-slate-200 rounded-xl divide-y divide-slate-100">
                    <div className="p-4 flex items-center justify-between text-xs">
                      <div>
                        <p className="font-semibold text-slate-900">
                          {currentUser.full_name || "Store Owner"}
                        </p>
                        <p className="text-slate-500">{currentUser.email}</p>
                      </div>
                      <Badge variant="indigo">{currentUser.role}</Badge>
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">Sign in to view active account permissions.</p>
                )}

                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-600">
                  Team directory listing &amp; member invitations await backend endpoints{" "}
                  <code className="font-mono text-slate-800">GET /api/v1/tenants/users</code> and{" "}
                  <code className="font-mono text-slate-800">POST /api/v1/tenants/users/invite</code>.
                </div>
              </CardContent>
            </Card>
          )}

          {activeTab === "notifications" && (
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Notifications</CardTitle>
                  <CardDescription>Stay informed when customers need human help</CardDescription>
                </div>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <label className="flex items-center gap-3 p-3.5 rounded-xl border border-slate-200 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={notifyEscalations}
                    onChange={(e) => setNotifyEscalations(e.target.checked)}
                    className="rounded border-slate-300 text-indigo-950"
                  />
                  <span className="font-medium text-slate-800">
                    Notify support team when a conversation escalates to a ticket
                  </span>
                </label>

                <label className="flex items-center gap-3 p-3.5 rounded-xl border border-slate-200 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={notifyApprovals}
                    onChange={(e) => setNotifyApprovals(e.target.checked)}
                    className="rounded border-slate-300 text-indigo-950"
                  />
                  <span className="font-medium text-slate-800">
                    Alert store owner when a refund or cancellation awaits approval
                  </span>
                </label>
              </CardContent>
            </Card>
          )}

          {activeTab === "security" && (
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Security &amp; Storefront Integration</CardTitle>
                  <CardDescription>
                    Privacy safeguards and verified storefront widget script
                  </CardDescription>
                </div>
              </CardHeader>
              <CardContent className="space-y-5">
                <label className="flex items-start gap-3 p-3.5 rounded-xl border border-slate-200 cursor-pointer text-xs">
                  <input
                    type="checkbox"
                    checked={piiScrubbing}
                    onChange={(e) => setPiiScrubbing(e.target.checked)}
                    className="mt-0.5 rounded border-slate-300 text-indigo-950"
                  />
                  <div>
                    <span className="font-semibold text-slate-900 block">
                      Automatic Payment Card &amp; SSN Redaction
                    </span>
                    <span className="text-slate-500">
                      Masks sensitive numbers before storage or assistant responses.
                    </span>
                  </div>
                </label>

                <div className="space-y-1.5">
                  <label className="block text-xs font-medium text-slate-700">
                    Storefront Chat Widget Embed Code
                  </label>
                  <div className="flex items-center gap-2">
                    <code className="flex-1 p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-xs font-mono text-slate-700 overflow-x-auto">
                      {embedCode}
                    </code>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => copyText(embedCode, "Widget script")}
                    >
                      <Copy className="w-3.5 h-3.5" /> Copy
                    </Button>
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label className="block text-xs font-medium text-slate-700">
                    Verified Shopify Webhook Endpoint
                  </label>
                  <div className="flex items-center gap-2">
                    <code className="flex-1 p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-xs font-mono text-slate-700">
                      http://localhost:8000/api/v1/shopify/webhooks
                    </code>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        copyText("http://localhost:8000/api/v1/shopify/webhooks", "Webhook URL")
                      }
                    >
                      <Key className="w-3.5 h-3.5" /> Copy
                    </Button>
                  </div>
                  <p className="text-[11px] text-slate-500 flex items-center gap-1 pt-1">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                    Shopify API secrets remain encrypted on the server and are never exposed in client UI.
                  </p>
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
