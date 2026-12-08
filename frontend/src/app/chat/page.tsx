"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  HelpCircle,
  LifeBuoy,
  Package,
  RefreshCw,
  RotateCcw,
  Send,
  ShoppingBag,
  Star,
  Truck,
} from "lucide-react";
import { api } from "@/lib/api";
import { MarkdownContent } from "@/components/MarkdownContent";

interface ProductVariantView {
  title: string;
  price: string;
  available: boolean;
}

interface ProductCardView {
  title: string;
  price: string;
  image_url: string;
  available: boolean;
  description: string;
  variants: ProductVariantView[];
}

interface OrderCardView {
  order_number: string;
  status: string;
  carrier?: string;
  tracking_number?: string;
  tracking_url?: string;
  estimated_delivery?: string;
}

interface ChatMessage {
  id: string;
  role: "customer" | "assistant";
  content: string;
  citations?: Array<{ title: string; snippet: string }>;
  order_data?: OrderCardView;
  product_data?: ProductCardView;
  escalated?: boolean;
  approval_pending?: boolean;
  error?: boolean;
  retryText?: string;
  timestamp: string;
}

interface StorefrontConfig {
  tenant_name: string;
  tenant_slug: string;
  assistant_name: string;
  welcome_message: string;
  shopify_connected: boolean;
  shop_domain?: string | null;
}

const DEFAULT_STOREFRONT: StorefrontConfig = {
  tenant_name: "Velocita Bikes",
  tenant_slug: "store-alpha",
  assistant_name: "Aria",
  welcome_message: "Hi! I'm Aria, your Velocita Bikes assistant.",
  shopify_connected: false,
  shop_domain: null,
};

function getSessionKey(tenantSlugOrId?: string | null): string {
  return `nexus_chat_session_${tenantSlugOrId || "default"}`;
}

function formatCustomerOrderStep(status: string): number {
  const s = (status || "").toLowerCase();
  if (s.includes("deliver") || s.includes("fulfilled")) return 4;
  if (s.includes("transit") || s.includes("ship")) return 3;
  if (s.includes("process") || s.includes("paid")) return 2;
  return 1;
}

function humanizeStatus(status: string): string {
  const s = (status || "").toLowerCase();
  if (s.includes("deliver")) return "Delivered";
  if (s.includes("transit") || s.includes("ship")) return "Shipped • In Transit";
  if (s.includes("fulfilled")) return "Fulfilled";
  if (s.includes("unfulfilled") || s.includes("process")) return "Preparing Shipment";
  return status || "Confirmed";
}

export default function CustomerChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [convId, setConvId] = useState<string | null>(null);
  const [tenantParam, setTenantParam] = useState<string | null>(null);
  const [isEmbedded, setIsEmbedded] = useState(false);
  const [showHelp, setShowHelp] = useState(false);
  const [storeConfig, setStoreConfig] = useState<StorefrontConfig>(DEFAULT_STOREFRONT);

  // CSAT Rating state
  const [rating, setRating] = useState<number>(0);
  const [feedbackSubmitted, setFeedbackSubmitted] = useState(false);
  const [expandedCitations, setExpandedCitations] = useState<Record<string, boolean>>({});

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const handleSendRef = useRef<(text?: string) => void>(() => {});

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const startNewSession = async (tenantSlugOrId?: string | null): Promise<string | null> => {
    try {
      const res = await api.createConversation(undefined, tenantSlugOrId);
      if (res.data?.id) {
        setConvId(res.data.id);
        if (typeof window !== "undefined") {
          localStorage.setItem(getSessionKey(tenantSlugOrId), res.data.id);
        }
        return res.data.id;
      }
    } catch {
      return null;
    }
    return null;
  };

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const tenantFromUrl = params.get("tenant");
    const embedFlag = params.get("embed") === "1" || window.self !== window.top;
    setTenantParam(tenantFromUrl);
    setIsEmbedded(embedFlag);

    api
      .getStorefrontConfig(tenantFromUrl)
      .then((res) => {
        if (res.data) {
          setStoreConfig({
            tenant_name: res.data.tenant_name || DEFAULT_STOREFRONT.tenant_name,
            tenant_slug: res.data.tenant_slug || DEFAULT_STOREFRONT.tenant_slug,
            assistant_name: res.data.assistant_name || DEFAULT_STOREFRONT.assistant_name,
            welcome_message:
              res.data.welcome_message ||
              `Hi! I'm ${res.data.assistant_name || "Aria"}, your ${res.data.tenant_name || "store"} assistant.`,
            shopify_connected: Boolean(res.data.shopify_connected),
            shop_domain: res.data.shop_domain || null,
          });
        }
      })
      .catch(() => {});

    const restoreOrInitSession = async () => {
      const storageKey = getSessionKey(tenantFromUrl);
      const savedId = typeof window !== "undefined" ? localStorage.getItem(storageKey) : null;
      if (savedId) {
        try {
          const convRes = await api.getConversation(savedId, tenantFromUrl);
          if (convRes.data?.id) {
            setConvId(convRes.data.id);
            const rawMsgs = Array.isArray(convRes.data.messages) ? convRes.data.messages : [];
            if (rawMsgs.length > 0) {
              const hydrated: ChatMessage[] = rawMsgs.map((m: any) => {
                const isAsst = m.role !== "customer";
                const extracted = isAsst ? extractOrderAndProduct(m) : {};
                const normCits = Array.isArray(m.citations)
                  ? m.citations
                      .filter((c: any) => c.document_title || c.title)
                      .map((c: any) => ({
                        title: c.document_title || c.title,
                        snippet: c.snippet || "",
                      }))
                  : undefined;
                return {
                  id: m.id,
                  role: isAsst ? "assistant" : "customer",
                  content: m.content,
                  citations: normCits && normCits.length > 0 ? normCits : undefined,
                  order_data: extracted.orderData,
                  product_data: extracted.productData,
                  escalated: Boolean(m.metadata?.escalated),
                  approval_pending: Boolean(m.metadata?.approval_required),
                  timestamp: m.created_at
                    ? new Date(m.created_at).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                      })
                    : "",
                };
              });
              setMessages(hydrated);
            }
            if (typeof convRes.data.csat_rating === "number" && convRes.data.csat_rating > 0) {
              setRating(convRes.data.csat_rating);
              setFeedbackSubmitted(true);
            }
            return;
          }
        } catch {
          if (typeof window !== "undefined") {
            localStorage.removeItem(storageKey);
          }
        }
      }
      await startNewSession(tenantFromUrl);
    };

    restoreOrInitSession().then(() => {
      if (window.parent && window.parent !== window) {
        window.parent.postMessage({ type: "NEXUS_CHAT_READY" }, window.location.origin);
      }
    });

    const onWindowMessage = (event: MessageEvent) => {
      if (event.origin !== window.location.origin) return;
      if (event.data?.type === "NEXUS_SEND_QUERY" && typeof event.data?.query === "string") {
        handleSendRef.current(event.data.query);
      }
    };
    window.addEventListener("message", onWindowMessage);
    return () => window.removeEventListener("message", onWindowMessage);
  }, []);

  const handleResetChat = () => {
    setMessages([]);
    setRating(0);
    setFeedbackSubmitted(false);
    setExpandedCitations({});
    setConvId(null);
    if (typeof window !== "undefined") {
      localStorage.removeItem(getSessionKey(tenantParam));
    }
    startNewSession(tenantParam);
  };

  const extractOrderAndProduct = (reply: any): { orderData?: OrderCardView; productData?: ProductCardView } => {
    let orderData: OrderCardView | undefined;
    let productData: ProductCardView | undefined;

    const apiData = reply?.metadata?.api_data;
    const branches = apiData?.branches;

    const rawOrder =
      branches?.order_agent ||
      apiData?.order ||
      (apiData && !Array.isArray(apiData) && apiData.order_number ? apiData : null);

    if (rawOrder && rawOrder.order_number) {
      const f = rawOrder.fulfillments?.[0];
      orderData = {
        order_number: String(rawOrder.order_number),
        status: rawOrder.fulfillment_status || f?.status || "Confirmed",
        carrier: f?.tracking_company || undefined,
        tracking_number: f?.tracking_number || undefined,
        tracking_url: f?.tracking_url || undefined,
        estimated_delivery: f?.status === "delivered" ? "Delivered" : "Standard transit active",
      };
    }

    const rawProductList = Array.isArray(branches?.product_agent)
      ? branches.product_agent
      : Array.isArray(apiData)
      ? apiData
      : apiData && !apiData.order_number && !apiData.branches && apiData.title
      ? [apiData]
      : null;

    if (rawProductList && rawProductList[0]) {
      const p = rawProductList[0];
      const variants: ProductVariantView[] = (p.variants || []).slice(0, 4).map((v: any) => ({
        title: v.title || "Standard",
        price: v.price ? `$${v.price}` : "",
        available: typeof v.available === "boolean" ? v.available : (v.inventory_quantity ?? 0) > 0,
      }));
      const anyAvailable = variants.length > 0 ? variants.some((v) => v.available) : true;
      productData = {
        title: p.title,
        price: variants[0]?.price ? `${variants[0].price} USD` : "",
        image_url:
          p.images?.[0] ||
          "https://images.unsplash.com/photo-1532298229144-0ec0c57515c7?auto=format&fit=crop&w=600&q=80",
        available: anyAvailable,
        description: p.description || "",
        variants,
      };
    }

    return { orderData, productData };
  };

  const sendMessageContent = async (textToSend: string, appendUserBubble = true) => {
    const text = textToSend.trim();
    if (!text || sending) return;

    const nowTime = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    if (appendUserBubble) {
      setMessages((prev) => [
        ...prev,
        {
          id: "msg_user_" + Date.now(),
          role: "customer",
          content: text,
          timestamp: nowTime,
        },
      ]);
      setInput("");
    }

    setSending(true);
    try {
      let activeConvId = convId || (await startNewSession(tenantParam));
      if (!activeConvId) {
        throw new Error("Unable to start support session.");
      }

      let res: any;
      try {
        res = await api.sendMessage(activeConvId, text, undefined, tenantParam);
      } catch (firstErr: any) {
        // Recover seamlessly if stored session expired or became invalid
        if (
          typeof firstErr?.message === "string" &&
          firstErr.message.toLowerCase().includes("not found")
        ) {
          if (typeof window !== "undefined") {
            localStorage.removeItem(getSessionKey(tenantParam));
          }
          activeConvId = await startNewSession(tenantParam);
          if (!activeConvId) throw firstErr;
          res = await api.sendMessage(activeConvId, text, undefined, tenantParam);
        } else {
          throw firstErr;
        }
      }
      const reply = res.data;
      const { orderData, productData } = extractOrderAndProduct(reply);

      const normalizedCitations = Array.isArray(reply.citations)
        ? reply.citations
            .filter((c: any) => c.document_title || c.title)
            .map((c: any) => ({
              title: c.document_title || c.title,
              snippet: c.snippet || "",
            }))
        : undefined;

      const assistantMsg: ChatMessage = {
        id: reply.id || "msg_asst_" + Date.now(),
        role: "assistant",
        content: reply.content,
        citations: normalizedCitations && normalizedCitations.length > 0 ? normalizedCitations : undefined,
        order_data: orderData,
        product_data: productData,
        escalated: Boolean(reply.escalated || reply.metadata?.escalated),
        approval_pending: Boolean(reply.metadata?.approval_required),
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };

      setMessages((prev) => [...prev.filter((m) => !m.error), assistantMsg]);
    } catch {
      setMessages((prev) => [
        ...prev.filter((m) => !m.error),
        {
          id: "msg_err_" + Date.now(),
          role: "assistant",
          content: "I'm having trouble connecting right now. Please try sending your message again.",
          error: true,
          retryText: text,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  handleSendRef.current = (q?: string) => {
    if (q) sendMessageContent(q, true);
  };

  const handleCSATSubmit = async (star: number) => {
    setRating(star);
    setFeedbackSubmitted(true);
    if (convId) {
      try {
        await api.submitFeedback(convId, star, tenantParam);
      } catch {}
    }
  };

  const toggleCitation = (id: string) => {
    setExpandedCitations((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const hasConversationStarted = messages.length > 0;
  const hasAssistantReply = messages.some((m) => m.role === "assistant" && !m.error);
  const storeInitial = (storeConfig.tenant_name || "S").charAt(0).toUpperCase();
  const assistantInitial = (storeConfig.assistant_name || "A").charAt(0).toUpperCase();

  const suggestedActions = [
    {
      id: "track",
      title: "Track My Order",
      subtitle: "Check delivery status & tracking",
      icon: Package,
      query: storeConfig.shopify_connected
        ? "I would like to track my order."
        : "Where is my order #1001? My email is alice@example.com.",
    },
    {
      id: "products",
      title: "Product Information",
      subtitle: "Compare products, options & stock",
      icon: ShoppingBag,
      query: storeConfig.shopify_connected
        ? "What popular products do you currently have available?"
        : "Tell me about the Apex Carbon Fiber Road Bike options and availability.",
    },
    {
      id: "shipping",
      title: "Shipping & Delivery",
      subtitle: "Delivery speeds & rates",
      icon: Truck,
      query: "How long does standard and express shipping take?",
    },
    {
      id: "returns",
      title: "Returns & Refunds",
      subtitle: "30-day return & exchange rules",
      icon: RotateCcw,
      query: "What is your return and refund policy?",
    },
  ];

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-slate-900 flex flex-col overflow-x-hidden">
      {/* Clean Light Header */}
      <header className="sticky top-0 z-30 bg-white border-b border-slate-200 px-4 sm:px-6 h-16 flex items-center justify-between gap-3 shrink-0">
        <div className="flex items-center gap-3 min-w-0">
          {!isEmbedded && (
            <Link
              href="/"
              aria-label="Back to home"
              className="p-2 -ml-1 rounded-lg text-slate-500 hover:text-slate-900 hover:bg-slate-100 transition-colors"
            >
              <ArrowLeft className="w-4 h-4" />
            </Link>
          )}
          <div className="h-9 w-9 rounded-xl bg-indigo-950 text-white flex items-center justify-center font-bold text-sm shrink-0">
            {storeInitial}
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-sm text-slate-900 truncate">
                {storeConfig.tenant_name}
              </span>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-700 text-[11px] font-medium shrink-0">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-600" />
                Online
              </span>
            </div>
            <p className="text-xs text-slate-500 truncate">{storeConfig.assistant_name} AI Assistant</p>
          </div>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          {hasConversationStarted && (
            <button
              type="button"
              onClick={handleResetChat}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700 transition-colors"
            >
              <RefreshCw className="w-3.5 h-3.5 text-slate-500" />
              <span className="hidden sm:inline">New Chat</span>
            </button>
          )}
          <button
            type="button"
            onClick={() => setShowHelp((h) => !h)}
            aria-expanded={showHelp}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg hover:bg-slate-100 text-xs font-medium text-slate-600 transition-colors"
          >
            <HelpCircle className="w-4 h-4 text-slate-500" />
            <span className="hidden sm:inline">Help</span>
          </button>
        </div>
      </header>

      {/* Expandable Simple Help Banner */}
      {showHelp && (
        <div className="bg-blue-50 border-b border-blue-100 px-4 py-3 text-xs text-slate-700">
          <div className="max-w-3xl mx-auto flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <p>
              <strong>Tips:</strong> To check an order, include your order number (like <code className="bg-white px-1 py-0.5 rounded border border-blue-200">#1001</code>) and your email address. Never share sensitive card numbers in chat.
            </p>
            <button
              type="button"
              onClick={() => setShowHelp(false)}
              className="text-blue-700 font-medium hover:underline self-start sm:self-auto shrink-0"
            >
              Got it
            </button>
          </div>
        </div>
      )}

      {/* Main Conversation Area */}
      <main className="flex-1 w-full max-w-3xl mx-auto flex flex-col px-3 sm:px-6 pt-4 pb-28 sm:pb-6">
        {!hasConversationStarted ? (
          /* Clean Welcome Screen */
          <div className="flex-1 flex flex-col justify-center py-8 sm:py-12 space-y-8">
            <div className="bg-white border border-slate-200 rounded-2xl p-6 sm:p-8 shadow-card space-y-4">
              <div className="w-11 h-11 rounded-xl bg-indigo-50 text-indigo-950 border border-indigo-100 flex items-center justify-center font-bold text-base">
                {assistantInitial}
              </div>
              <div className="space-y-2">
                <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900">
                  {storeConfig.welcome_message}
                </h1>
                <p className="text-sm text-slate-600">How can I help you today?</p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
                {suggestedActions.map((act) => {
                  const Icon = act.icon;
                  return (
                    <button
                      key={act.id}
                      type="button"
                      onClick={() => sendMessageContent(act.query, true)}
                      className="flex items-start gap-3 p-3.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 hover:border-slate-300 text-left transition-all active:scale-[0.99]"
                    >
                      <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center shrink-0">
                        <Icon className="w-4 h-4" />
                      </div>
                      <div className="min-w-0">
                        <span className="text-sm font-medium text-slate-900 block">
                          {act.title}
                        </span>
                        <span className="text-xs text-slate-500 block mt-0.5">
                          {act.subtitle}
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        ) : (
          /* Message Feed */
          <div className="flex-1 space-y-5 py-2">
            {messages.map((msg, msgIdx) => {
              const isCustomer = msg.role === "customer";
              const isLatestAssistant = !isCustomer && !msg.error && msgIdx === messages.length - 1;
              const orderStep = msg.order_data
                ? formatCustomerOrderStep(msg.order_data.status)
                : 0;

              const followUpChips: string[] = [];
              if (isLatestAssistant && !sending) {
                if (msg.order_data) {
                  followUpChips.push(`Request a refund for Order #${msg.order_data.order_number}`);
                  followUpChips.push("What is your return & exchange policy?");
                } else if (msg.product_data) {
                  followUpChips.push(`What colors and sizes are available for ${msg.product_data.title}?`);
                  followUpChips.push("How fast is shipping?");
                } else if (
                  msg.content.toLowerCase().includes("order #") &&
                  msg.content.toLowerCase().includes("verify")
                ) {
                  followUpChips.push("What if I lost my order number?");
                }
              }

              return (
                <div
                  key={msg.id}
                  className={`flex gap-3 ${isCustomer ? "justify-end" : "justify-start"}`}
                >
                  {!isCustomer && (
                    <div className="w-8 h-8 rounded-full bg-indigo-950 text-white flex items-center justify-center text-xs font-semibold shrink-0 mt-0.5">
                      {assistantInitial}
                    </div>
                  )}

                  <div
                    className={`max-w-[88%] sm:max-w-[78%] space-y-2.5 ${
                      isCustomer ? "items-end" : "items-start"
                    }`}
                  >
                    <div
                      className={`rounded-2xl px-4 py-3 text-sm ${
                        isCustomer
                          ? "bg-indigo-950 text-white rounded-tr-sm shadow-card"
                          : msg.error
                          ? "bg-rose-50 border border-rose-200 text-rose-800 rounded-tl-sm"
                          : "bg-white border border-slate-200 text-slate-800 rounded-tl-sm shadow-card"
                      }`}
                    >
                      {msg.error ? (
                        <div className="space-y-2.5">
                          <div className="flex items-start gap-2">
                            <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
                            <span>{msg.content}</span>
                          </div>
                          {msg.retryText && (
                            <button
                              type="button"
                              onClick={() => sendMessageContent(msg.retryText!, false)}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-rose-200 text-rose-700 hover:bg-rose-100 text-xs font-medium"
                            >
                              <RefreshCw className="w-3.5 h-3.5" />
                              Retry
                            </button>
                          )}
                        </div>
                      ) : (
                        <MarkdownContent
                          text={msg.content}
                          variant={isCustomer ? "dark" : "light"}
                        />
                      )}
                    </div>

                    {/* Customer-Friendly Order Progress Card */}
                    {msg.order_data && (
                      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-card space-y-3">
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <Package className="w-4 h-4 text-indigo-950" />
                            <span className="text-sm font-semibold text-slate-900">
                              Order #{msg.order_data.order_number}
                            </span>
                          </div>
                          <span className="px-2.5 py-0.5 rounded-full bg-blue-50 border border-blue-200 text-blue-700 text-xs font-medium">
                            {humanizeStatus(msg.order_data.status)}
                          </span>
                        </div>

                        {/* 4-Step Progress Indicator */}
                        <div className="space-y-1.5">
                          <div className="grid grid-cols-4 gap-1.5">
                            {["Confirmed", "Processing", "Shipped", "Delivered"].map(
                              (label, idx) => (
                                <div key={label} className="space-y-1">
                                  <div
                                    className={`h-1.5 rounded-full ${
                                      idx + 1 <= orderStep ? "bg-indigo-950" : "bg-slate-200"
                                    }`}
                                  />
                                  <span className="block text-[10px] text-slate-500 text-center">
                                    {label}
                                  </span>
                                </div>
                              )
                            )}
                          </div>
                        </div>

                        {(msg.order_data.carrier || msg.order_data.tracking_number || msg.order_data.order_number) && (
                          <div className="pt-2 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
                            <span>
                              {msg.order_data.tracking_number ? (
                                <>
                                  {msg.order_data.carrier ? `${msg.order_data.carrier} • ` : ""}
                                  Tracking:{" "}
                                  <span className="font-mono text-slate-900">
                                    {msg.order_data.tracking_number}
                                  </span>
                                </>
                              ) : (
                                "Preparing shipment from fulfillment center"
                              )}
                            </span>
                            <div className="flex items-center gap-3">
                              <button
                                type="button"
                                onClick={() =>
                                  sendMessageContent(
                                    `I would like a return or replacement for Order #${msg.order_data!.order_number}`,
                                    true
                                  )
                                }
                                className="text-slate-600 hover:text-slate-900 font-medium"
                              >
                                Return / Replace
                              </button>
                              {msg.order_data.tracking_url && (
                                <a
                                  href={msg.order_data.tracking_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-1 text-blue-600 hover:text-blue-700 font-medium"
                                >
                                  Track Package
                                  <ExternalLink className="w-3 h-3" />
                                </a>
                              )}
                            </div>
                          </div>
                        )}
                      </div>
                    )}

                    {/* Clean Product Recommendation Card */}
                    {msg.product_data && (
                      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-card">
                        <div className="flex flex-col sm:flex-row">
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img
                            src={msg.product_data.image_url}
                            alt={msg.product_data.title}
                            className="w-full sm:w-32 h-36 sm:h-auto object-cover bg-slate-100 shrink-0"
                          />
                          <div className="p-4 flex-1 space-y-2.5">
                            <div className="flex items-start justify-between gap-2">
                              <div>
                                <h3 className="text-sm font-semibold text-slate-900">
                                  {msg.product_data.title}
                                </h3>
                                {msg.product_data.price && (
                                  <p className="text-xs font-medium text-slate-700 mt-0.5">
                                    {msg.product_data.price}
                                  </p>
                                )}
                              </div>
                              <span
                                className={`px-2 py-0.5 rounded-full text-[11px] font-medium border shrink-0 ${
                                  msg.product_data.available
                                    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                                    : "bg-amber-50 text-amber-700 border-amber-200"
                                }`}
                              >
                                {msg.product_data.available ? "Available" : "Limited / Out"}
                              </span>
                            </div>

                            {msg.product_data.variants.length > 0 && (
                              <div className="flex flex-wrap gap-1.5">
                                {msg.product_data.variants.map((v, i) => (
                                  <button
                                    key={i}
                                    type="button"
                                    onClick={() =>
                                      sendMessageContent(
                                        `Check exact price and stock for ${msg.product_data!.title} in ${v.title}`,
                                        true
                                      )
                                    }
                                    className={`text-[11px] px-2 py-0.5 rounded-md border transition-colors ${
                                      v.available
                                        ? "bg-slate-50 border-slate-200 text-slate-700 hover:bg-blue-50 hover:border-blue-200 hover:text-blue-700"
                                        : "bg-slate-50 border-slate-200 text-slate-400 line-through hover:text-slate-600"
                                    }`}
                                  >
                                    {v.title} {v.price ? `(${v.price})` : ""}
                                  </button>
                                ))}
                              </div>
                            )}

                            <div className="pt-1 flex items-center gap-3">
                              <button
                                type="button"
                                onClick={() =>
                                  sendMessageContent(
                                    `What sizes or colors are available for ${msg.product_data!.title}?`,
                                    true
                                  )
                                }
                                className="text-xs font-medium text-blue-600 hover:text-blue-700"
                              >
                                Check options &amp; sizing →
                              </button>
                              {!isEmbedded && (
                                <a
                                  href={
                                    storeConfig.shop_domain
                                      ? `https://${storeConfig.shop_domain}`
                                      : "/demo.html"
                                  }
                                  target="_blank"
                                  rel="noreferrer"
                                  className="text-xs text-slate-500 hover:text-slate-700 inline-flex items-center gap-1"
                                >
                                  View in store <ExternalLink className="w-3 h-3" />
                                </a>
                              )}
                            </div>
                          </div>
                        </div>
                      </div>
                    )}

                    {/* Approval Pending Friendly Notice */}
                    {msg.approval_pending && (
                      <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs flex items-start gap-2">
                        <CheckCircle2 className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                        <span>
                          Your request has been forwarded to a {storeConfig.tenant_name} team member for confirmation. We will update you by email shortly.
                        </span>
                      </div>
                    )}

                    {/* Friendly Human Support Escalation Banner */}
                    {msg.escalated && !msg.approval_pending && (
                      <div className="p-3 rounded-xl bg-blue-50 border border-blue-200 text-blue-800 text-xs flex items-start gap-2">
                        <LifeBuoy className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
                        <span>
                          A support specialist has received your request and will follow up with you soon.
                        </span>
                      </div>
                    )}

                    {/* Compact Expandable Sources */}
                    {msg.citations && msg.citations.length > 0 && (
                      <div>
                        <button
                          type="button"
                          onClick={() => toggleCitation(msg.id)}
                          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-800 transition-colors"
                        >
                          <BookOpen className="w-3.5 h-3.5" />
                          <span>Sources ({msg.citations.length})</span>
                          {expandedCitations[msg.id] ? (
                            <ChevronUp className="w-3.5 h-3.5" />
                          ) : (
                            <ChevronDown className="w-3.5 h-3.5" />
                          )}
                        </button>

                        {expandedCitations[msg.id] && (
                          <div className="mt-2 space-y-1.5">
                            {msg.citations.map((c, idx) => (
                              <div
                                key={idx}
                                className="p-2.5 rounded-lg bg-white border border-slate-200 text-xs text-slate-600"
                              >
                                <span className="font-medium text-slate-800 block">
                                  {c.title}
                                </span>
                                {c.snippet && (
                                  <p className="text-slate-500 mt-0.5 line-clamp-2">
                                    &ldquo;{c.snippet}&rdquo;
                                  </p>
                                )}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}

                    {/* Contextual Follow-up Suggestions */}
                    {followUpChips.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-0.5">
                        {followUpChips.map((chip) => (
                          <button
                            key={chip}
                            type="button"
                            onClick={() => sendMessageContent(chip, true)}
                            className="px-2.5 py-1 rounded-full bg-slate-100 hover:bg-blue-50 border border-slate-200 hover:border-blue-200 text-[11px] font-medium text-slate-700 hover:text-blue-700 transition-colors"
                          >
                            {chip}
                          </button>
                        ))}
                      </div>
                    )}

                    {/* Clean Timestamp Only (Zero Technical Leaks) */}
                    <p
                      className={`text-[11px] text-slate-400 ${
                        isCustomer ? "text-right" : "text-left"
                      }`}
                    >
                      {msg.timestamp}
                    </p>
                  </div>
                </div>
              );
            })}

            {/* Typing Indicator */}
            {sending && (
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-full bg-indigo-950 text-white flex items-center justify-center text-xs font-semibold shrink-0">
                  {assistantInitial}
                </div>
                <div className="bg-white border border-slate-200 rounded-2xl rounded-tl-sm px-4 py-2.5 shadow-card flex items-center gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-slate-400 animate-bounce" />
                  <span className="w-1.5 h-1.5 rounded-full bg-slate-400 animate-bounce [animation-delay:150ms]" />
                  <span className="w-1.5 h-1.5 rounded-full bg-slate-400 animate-bounce [animation-delay:300ms]" />
                  <span className="text-xs text-slate-500 ml-1">{storeConfig.assistant_name} is typing...</span>
                </div>
              </div>
            )}

            {/* Simple "Was this helpful?" 1-5 CSAT Bar */}
            {hasAssistantReply && !sending && (
              <div className="bg-white border border-slate-200 rounded-xl px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 shadow-card">
                <span className="text-xs font-medium text-slate-700">
                  {feedbackSubmitted ? "Thank you for your feedback!" : "Was this helpful?"}
                </span>
                {!feedbackSubmitted ? (
                  <div className="flex items-center gap-1">
                    {[1, 2, 3, 4, 5].map((star) => (
                      <button
                        key={star}
                        type="button"
                        onClick={() => handleCSATSubmit(star)}
                        aria-label={`Rate ${star} out of 5`}
                        className="p-1.5 rounded-lg hover:bg-slate-100 transition-colors"
                      >
                        <Star
                          className={`w-4 h-4 ${
                            star <= rating
                              ? "fill-amber-400 text-amber-400"
                              : "text-slate-300 hover:text-amber-400"
                          }`}
                        />
                      </button>
                    ))}
                  </div>
                ) : (
                  <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
                    <CheckCircle2 className="w-3.5 h-3.5" /> Rated {rating}/5
                  </span>
                )}
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>
        )}
      </main>

      {/* Fixed Touch-Friendly Message Composer */}
      <div className="fixed sm:sticky bottom-0 left-0 right-0 z-20 bg-white/95 backdrop-blur-sm border-t border-slate-200 px-3 sm:px-6 py-3">
        <div className="max-w-3xl mx-auto">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessageContent(input, true);
            }}
            className="flex items-center gap-2 bg-white border border-slate-200 rounded-xl p-1.5 shadow-card focus-within:border-blue-600 focus-within:ring-2 focus-within:ring-blue-600/10"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={`Ask ${storeConfig.assistant_name} about orders, products, shipping, or returns...`}
              className="flex-1 min-w-0 bg-transparent px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none"
            />
            <button
              type="submit"
              disabled={!input.trim() || sending}
              aria-label="Send message"
              className="h-10 px-4 rounded-lg bg-indigo-950 hover:bg-indigo-900 disabled:opacity-40 text-white text-xs font-medium inline-flex items-center gap-1.5 shrink-0 transition-colors"
            >
              <Send className="w-3.5 h-3.5" />
              <span>Send</span>
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
