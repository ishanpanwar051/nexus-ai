"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Bot,
  CheckCircle2,
  ExternalLink,
  MessageSquare,
  Send,
  Store,
  Upload,
} from "lucide-react";
import { api } from "@/lib/api";
import { Badge, Button, Card, Input, Select, Textarea } from "@/components/ui";
import { useToast } from "@/components/ui/Toast";

const STEPS = [
  { id: 1, label: "Create Account", short: "Account" },
  { id: 2, label: "Store Details", short: "Store" },
  { id: 3, label: "Connect Shopify", short: "Shopify" },
  { id: 4, label: "Upload Docs", short: "Knowledge" },
  { id: 5, label: "Configure Aria", short: "Assistant" },
  { id: 6, label: "Test Assistant", short: "Test" },
  { id: 7, label: "Complete Setup", short: "Launch" },
];

export default function OnboardingPage() {
  const router = useRouter();
  const { showToast } = useToast();

  const [step, setStep] = useState<number>(1);
  const [authenticated, setAuthenticated] = useState(false);

  // Step 1: Account fields (shown if signed out)
  const [brandName, setBrandName] = useState("");
  const [slug, setSlug] = useState("");
  const [domain, setDomain] = useState("");
  const [adminName, setAdminName] = useState("");
  const [adminEmail, setAdminEmail] = useState("");
  const [adminPassword, setAdminPassword] = useState("");

  // Step 2 & 3: Store & Shopify
  const [existingSettings, setExistingSettings] = useState<Record<string, any>>({});
  const [demoMode, setDemoMode] = useState(true);
  const [shopifyConnected, setShopifyConnected] = useState(false);

  // Step 4: Knowledge upload
  const [docFile, setDocFile] = useState<File | null>(null);
  const [docTitle, setDocTitle] = useState("");
  const [quickPolicyText, setQuickPolicyText] = useState("");
  const [uploadedCount, setUploadedCount] = useState(0);

  // Step 5: Configure Aria
  const [assistantName, setAssistantName] = useState("Aria");
  const [welcomeMessage, setWelcomeMessage] = useState(
    "Hi! I'm Aria, your store assistant. How can I help you today?"
  );
  const [tone, setTone] = useState("friendly_professional");

  // Step 6: Test Aria
  const [testPrompt, setTestPrompt] = useState("What is your return policy?");
  const [testReply, setTestReply] = useState<string | null>(null);
  const [testing, setTesting] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    async function checkAuth() {
      const token =
        typeof window !== "undefined" ? localStorage.getItem("nexus_access_token") : null;
      if (!token) {
        setAuthenticated(false);
        return;
      }
      try {
        const tenantRes = await api.getCurrentTenant();
        if (tenantRes.data) {
          setAuthenticated(true);
          setBrandName(tenantRes.data.name || "");
          setSlug(tenantRes.data.slug || "");
          setDomain(tenantRes.data.primary_domain || "");
          const s = tenantRes.data.settings || {};
          setExistingSettings(s);
          if (typeof s.demo_mode === "boolean") setDemoMode(s.demo_mode);
          if (typeof s.assistant_name === "string") setAssistantName(s.assistant_name);
          if (typeof s.welcome_message === "string") setWelcomeMessage(s.welcome_message);
          if (typeof s.bot_tone === "string") setTone(s.bot_tone);
          setStep(2);
        }
      } catch {
        setAuthenticated(false);
      }

      try {
        const shopRes = await api.getShopifyStatus();
        if (shopRes.data?.connected) setShopifyConnected(true);
      } catch {}

      try {
        const docsRes = await api.listDocuments(1, 5);
        if (docsRes.data) setUploadedCount(docsRes.pagination?.total ?? docsRes.data.length);
      } catch {}
    }
    checkAuth();
  }, []);

  const handleStep1CreateAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.registerTenant({
        name: brandName.trim(),
        slug: (slug || brandName).toLowerCase().replace(/[^a-z0-9-]/g, "-"),
        primary_domain: domain.trim(),
        plan: "growth",
        admin_name: adminName.trim(),
        admin_email: adminEmail.trim(),
        admin_password: adminPassword,
      });
      await api.login({ email: adminEmail.trim(), password: adminPassword });
      setAuthenticated(true);
      showToast("Store account created cleanly.", "success");
      setStep(2);
    } catch (err: any) {
      showToast(err?.message || "Account creation failed.", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleStep2SaveStore = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.updateCurrentTenant({
        name: brandName.trim(),
        primary_domain: domain.trim(),
      });
      showToast("Store profile updated.", "success");
      setStep(3);
    } catch (err: any) {
      showToast(err?.message || "Could not update store details.", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleConnectShopify = async () => {
    if (!domain.trim()) {
      showToast("Enter your Shopify domain first.", "error");
      return;
    }
    setSaving(true);
    try {
      await api.connectShopifyStore(domain.trim());
      setShopifyConnected(true);
      setDemoMode(false);
      await api.updateCurrentTenant({
        settings: { ...existingSettings, demo_mode: false },
      });
      showToast("Shopify store connected successfully!", "success");
      setStep(4);
    } catch (err: any) {
      showToast(err?.message || "Direct Shopify connection failed. You can use Demo Mode for now.", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleEnableDemoMode = async () => {
    setSaving(true);
    try {
      const nextSettings = { ...existingSettings, demo_mode: true };
      await api.updateCurrentTenant({ settings: nextSettings });
      setExistingSettings(nextSettings);
      setDemoMode(true);
      showToast("Demo Mode enabled with sample catalog and orders.", "success");
      setStep(4);
    } catch (err: any) {
      showToast(err?.message || "Could not update demo mode setting.", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleUploadDoc = async () => {
    if (!docFile && !quickPolicyText.trim()) {
      setStep(5);
      return;
    }
    setSaving(true);
    try {
      if (docFile) {
        const fd = new FormData();
        fd.append("file", docFile);
        if (docTitle.trim()) fd.append("title", docTitle.trim());
        await api.uploadDocument(fd);
      } else {
        await api.ingestText({
          title: docTitle.trim() || "Store Policy Guide",
          content: quickPolicyText.trim(),
          file_type: "txt",
        });
      }
      setUploadedCount((c) => c + 1);
      setDocFile(null);
      setDocTitle("");
      setQuickPolicyText("");
      showToast("Document added to Aria's Knowledge Base!", "success");
      setStep(5);
    } catch (err: any) {
      showToast(err?.message || "Upload failed.", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleSaveAssistant = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const nextSettings = {
        ...existingSettings,
        assistant_name: assistantName.trim() || "Aria",
        welcome_message: welcomeMessage.trim(),
        bot_tone: tone,
      };
      await api.updateCurrentTenant({ settings: nextSettings });
      setExistingSettings(nextSettings);
      showToast("Assistant configuration saved.", "success");
      setStep(6);
    } catch (err: any) {
      showToast(err?.message || "Failed to save assistant configuration.", "error");
    } finally {
      setSaving(false);
    }
  };

  const handleTestAssistant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!testPrompt.trim()) return;
    setTesting(true);
    setTestReply(null);
    try {
      const convRes = await api.createConversation(undefined, slug || null);
      const convId = convRes.data?.id;
      if (convId) {
        const msgRes = await api.sendMessage(convId, testPrompt.trim(), undefined, slug || null);
        setTestReply(msgRes.data?.content || "Aria responded cleanly.");
      }
    } catch (err: any) {
      showToast(err?.message || "Could not reach live chat API.", "error");
    } finally {
      setTesting(false);
    }
  };

  const handleCompleteSetup = async () => {
    setSaving(true);
    try {
      await api.updateCurrentTenant({
        settings: { ...existingSettings, onboarding_completed: true },
      });
    } catch {}
    setSaving(false);
    router.push("/admin/overview");
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC] py-8 px-4">
      <div className="max-w-3xl mx-auto space-y-6">
        {/* Top Bar */}
        <div className="flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-indigo-950 text-white flex items-center justify-center font-bold text-sm">
              N
            </div>
            <div>
              <span className="font-semibold text-slate-900 text-sm block">Nexus AI Setup</span>
              <span className="text-xs text-slate-500">Step {step} of {STEPS.length}</span>
            </div>
          </Link>

          <Link href="/admin/overview" className="text-xs font-medium text-slate-600 hover:text-slate-900">
            Exit to Dashboard
          </Link>
        </div>

        {/* 7-Step Progress Bar */}
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-card">
          <div className="grid grid-cols-7 gap-1.5">
            {STEPS.map((s) => {
              const done = s.id < step;
              const current = s.id === step;
              return (
                <button
                  key={s.id}
                  type="button"
                  disabled={s.id > 1 && !authenticated}
                  onClick={() => {
                    if (authenticated || s.id === 1) setStep(s.id);
                  }}
                  className="text-left group disabled:opacity-50"
                >
                  <div
                    className={`h-1.5 rounded-full mb-2 transition-colors ${
                      done
                        ? "bg-emerald-500"
                        : current
                        ? "bg-indigo-950"
                        : "bg-slate-200"
                    }`}
                  />
                  <span
                    className={`block text-[11px] font-medium truncate ${
                      current ? "text-slate-900" : done ? "text-emerald-700" : "text-slate-400"
                    }`}
                  >
                    {s.id}. {s.short}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Step Body */}
        <Card className="p-6 sm:p-8 shadow-elevated">
          {step === 1 && (
            <div className="space-y-5">
              <div>
                <Badge variant="indigo">Step 1 of 7</Badge>
                <h1 className="text-xl font-bold text-slate-900 mt-2">
                  {authenticated ? "Account verified" : "Create your merchant account"}
                </h1>
                <p className="text-sm text-slate-600 mt-1">
                  Start with your store workspace credentials so your customer data stays completely private.
                </p>
              </div>

              {authenticated ? (
                <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5 text-sm text-emerald-800">
                    <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
                    <span>Signed in cleanly for workspace <strong>{brandName || slug}</strong>.</span>
                  </div>
                  <Button onClick={() => setStep(2)}>
                    Continue
                    <ArrowRight className="w-4 h-4" />
                  </Button>
                </div>
              ) : (
                <form onSubmit={handleStep1CreateAccount} className="space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <Input
                      label="Store Name"
                      required
                      value={brandName}
                      onChange={(e) => {
                        setBrandName(e.target.value);
                        if (!slug) setSlug(e.target.value.toLowerCase().replace(/\s+/g, "-"));
                      }}
                      placeholder="Velocita Bikes"
                    />
                    <Input
                      label="Workspace Slug"
                      required
                      value={slug}
                      onChange={(e) => setSlug(e.target.value)}
                      placeholder="velocita-bikes"
                    />
                  </div>
                  <Input
                    label="Shopify Domain"
                    required
                    value={domain}
                    onChange={(e) => setDomain(e.target.value)}
                    placeholder="velocita-bikes.myshopify.com"
                  />
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <Input
                      label="Full Name"
                      required
                      value={adminName}
                      onChange={(e) => setAdminName(e.target.value)}
                      placeholder="Alex Morgan"
                    />
                    <Input
                      label="Work Email"
                      type="email"
                      required
                      value={adminEmail}
                      onChange={(e) => setAdminEmail(e.target.value)}
                      placeholder="owner@store.com"
                    />
                    <Input
                      label="Password"
                      type="password"
                      required
                      minLength={8}
                      value={adminPassword}
                      onChange={(e) => setAdminPassword(e.target.value)}
                      placeholder="8+ chars"
                    />
                  </div>
                  <div className="flex items-center justify-between pt-2">
                    <Link href="/login" className="text-xs font-medium text-blue-600 hover:text-blue-700">
                      Already have an account? Sign in
                    </Link>
                    <Button type="submit" loading={saving}>
                      Create &amp; Continue
                      <ArrowRight className="w-4 h-4" />
                    </Button>
                  </div>
                </form>
              )}
            </div>
          )}

          {step === 2 && (
            <form onSubmit={handleStep2SaveStore} className="space-y-5">
              <div>
                <Badge variant="indigo">Step 2 of 7</Badge>
                <h1 className="text-xl font-bold text-slate-900 mt-2">Confirm your store details</h1>
                <p className="text-sm text-slate-600 mt-1">
                  This helps Aria introduce your brand accurately to customers.
                </p>
              </div>
              <Input
                label="Store Brand Name"
                required
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                placeholder="Velocita Bikes"
              />
              <Input
                label="Primary Shopify Domain"
                required
                value={domain}
                onChange={(e) => setDomain(e.target.value)}
                placeholder="yourstore.myshopify.com"
              />
              <div className="flex justify-between pt-2">
                <Button type="button" variant="outline" onClick={() => setStep(1)}>
                  <ArrowLeft className="w-4 h-4" /> Back
                </Button>
                <Button type="submit" loading={saving}>
                  Save &amp; Continue
                  <ArrowRight className="w-4 h-4" />
                </Button>
              </div>
            </form>
          )}

          {step === 3 && (
            <div className="space-y-5">
              <div>
                <Badge variant="indigo">Step 3 of 7</Badge>
                <h1 className="text-xl font-bold text-slate-900 mt-2">
                  Connect Shopify or start in Demo Mode
                </h1>
                <p className="text-sm text-slate-600 mt-1">
                  Connect your real Shopify storefront to sync orders and inventory, or test with built-in sample data first.
                </p>
              </div>

              <div className="p-4 rounded-xl border border-slate-200 bg-slate-50 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                    <Store className="w-4 h-4 text-blue-600" />
                    <span>{domain || "yourstore.myshopify.com"}</span>
                  </div>
                  <Badge variant={shopifyConnected ? "success" : "neutral"}>
                    {shopifyConnected ? "Connected" : demoMode ? "Demo Mode Active" : "Not Connected"}
                  </Badge>
                </div>
                <div className="flex flex-wrap gap-2.5">
                  <Button type="button" onClick={handleConnectShopify} loading={saving}>
                    Connect Live Shopify Store
                  </Button>
                  <Button type="button" variant="outline" onClick={handleEnableDemoMode} loading={saving}>
                    Use Demo Store Data
                  </Button>
                </div>
              </div>

              <div className="flex justify-between pt-2">
                <Button type="button" variant="outline" onClick={() => setStep(2)}>
                  <ArrowLeft className="w-4 h-4" /> Back
                </Button>
                <Button type="button" variant="ghost" onClick={() => setStep(4)}>
                  Skip for now →
                </Button>
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="space-y-5">
              <div>
                <Badge variant="indigo">Step 4 of 7</Badge>
                <h1 className="text-xl font-bold text-slate-900 mt-2">
                  Upload store guides &amp; policies
                </h1>
                <p className="text-sm text-slate-600 mt-1">
                  Add return rules, shipping timelines, or FAQs (PDF, DOCX, TXT, CSV, HTML, Markdown).
                  {uploadedCount > 0 ? ` (${uploadedCount} document(s) already ready)` : ""}
                </p>
              </div>

              <Input
                label="Document Title"
                value={docTitle}
                onChange={(e) => setDocTitle(e.target.value)}
                placeholder="e.g. Shipping & Return Policy"
              />

              <div className="border-2 border-dashed border-slate-200 rounded-xl p-5 text-center bg-slate-50">
                <BookOpen className="w-6 h-6 text-slate-400 mx-auto mb-2" />
                <input
                  type="file"
                  accept=".pdf,.docx,.txt,.csv,.html,.md"
                  onChange={(e) => setDocFile(e.target.files?.[0] || null)}
                  className="text-xs text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border file:border-slate-200 file:bg-white file:text-slate-700 file:font-medium"
                />
              </div>

              <Textarea
                label="Or paste quick policy text"
                rows={3}
                value={quickPolicyText}
                onChange={(e) => setQuickPolicyText(e.target.value)}
                placeholder="Example: Returns are accepted within 30 days of delivery..."
              />

              <div className="flex justify-between pt-2">
                <Button type="button" variant="outline" onClick={() => setStep(3)}>
                  <ArrowLeft className="w-4 h-4" /> Back
                </Button>
                <div className="flex gap-2">
                  <Button type="button" variant="ghost" onClick={() => setStep(5)}>
                    Skip
                  </Button>
                  <Button type="button" onClick={handleUploadDoc} loading={saving}>
                    <Upload className="w-4 h-4" /> Save &amp; Continue
                  </Button>
                </div>
              </div>
            </div>
          )}

          {step === 5 && (
            <form onSubmit={handleSaveAssistant} className="space-y-5">
              <div>
                <Badge variant="indigo">Step 5 of 7</Badge>
                <h1 className="text-xl font-bold text-slate-900 mt-2">Configure Aria</h1>
                <p className="text-sm text-slate-600 mt-1">
                  Personalize how your assistant greets shoppers and responds across your storefront.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Input
                  label="Assistant Name"
                  value={assistantName}
                  onChange={(e) => setAssistantName(e.target.value)}
                />
                <Select label="Response Tone" value={tone} onChange={(e) => setTone(e.target.value)}>
                  <option value="friendly_professional">Friendly &amp; Professional</option>
                  <option value="concise_direct">Concise &amp; Direct</option>
                  <option value="technical_advisor">Detailed Product Specialist</option>
                </Select>
              </div>

              <Textarea
                label="Welcome Greeting"
                rows={3}
                value={welcomeMessage}
                onChange={(e) => setWelcomeMessage(e.target.value)}
              />

              <div className="flex justify-between pt-2">
                <Button type="button" variant="outline" onClick={() => setStep(4)}>
                  <ArrowLeft className="w-4 h-4" /> Back
                </Button>
                <Button type="submit" loading={saving}>
                  Save &amp; Test Aria
                  <ArrowRight className="w-4 h-4" />
                </Button>
              </div>
            </form>
          )}

          {step === 6 && (
            <div className="space-y-5">
              <div>
                <Badge variant="indigo">Step 6 of 7</Badge>
                <h1 className="text-xl font-bold text-slate-900 mt-2">Test your AI assistant</h1>
                <p className="text-sm text-slate-600 mt-1">
                  Send a sample customer question to verify Aria answers accurately from your store knowledge base.
                </p>
              </div>

              <form onSubmit={handleTestAssistant} className="flex gap-2">
                <Input
                  value={testPrompt}
                  onChange={(e) => setTestPrompt(e.target.value)}
                  placeholder="Ask Aria a customer question..."
                />
                <Button type="submit" loading={testing}>
                  <Send className="w-4 h-4" /> Ask Aria
                </Button>
              </form>

              {testReply && (
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
                  <div className="flex items-center gap-2 text-xs font-semibold text-indigo-950">
                    <Bot className="w-4 h-4 text-blue-600" />
                    <span>{assistantName} replied:</span>
                  </div>
                  <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">{testReply}</p>
                </div>
              )}

              <div className="flex justify-between pt-2">
                <Button type="button" variant="outline" onClick={() => setStep(5)}>
                  <ArrowLeft className="w-4 h-4" /> Back
                </Button>
                <Button type="button" onClick={() => setStep(7)}>
                  Finish Setup
                  <ArrowRight className="w-4 h-4" />
                </Button>
              </div>
            </div>
          )}

          {step === 7 && (
            <div className="text-center py-4 space-y-5">
              <div className="w-14 h-14 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-600 flex items-center justify-center mx-auto">
                <CheckCircle2 className="w-7 h-7" />
              </div>
              <div>
                <Badge variant="success">Step 7 of 7 • Complete</Badge>
                <h1 className="text-2xl font-bold text-slate-900 mt-2">
                  Your support workspace is ready
                </h1>
                <p className="text-sm text-slate-600 max-w-md mx-auto mt-1.5">
                  {assistantName} is ready to assist shoppers on {domain || "your Shopify store"}. Head to your dashboard to monitor conversations or try the live storefront.
                </p>
              </div>

              <div className="flex flex-col sm:flex-row justify-center gap-3 pt-2">
                <Button onClick={handleCompleteSetup} loading={saving}>
                  Go to Store Dashboard
                  <ArrowRight className="w-4 h-4" />
                </Button>
                <Link
                  href="/chat"
                  className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-sm font-medium text-slate-700"
                >
                  <MessageSquare className="w-4 h-4 text-blue-600" />
                  Open Customer Chat
                </Link>
                <a
                  href="/demo.html"
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-sm font-medium text-slate-700"
                >
                  Storefront Demo
                  <ExternalLink className="w-3.5 h-3.5 text-slate-400" />
                </a>
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
