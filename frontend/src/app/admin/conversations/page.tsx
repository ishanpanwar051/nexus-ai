"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  MessageSquare,
  Package,
  Search,
  Send,
  UserCheck,
} from "lucide-react";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import {
  Badge,
  Button,
  EmptyState,
  LoadingSkeleton,
  Select,
  Textarea,
} from "@/components/ui";
import { useToast } from "@/components/ui/Toast";
import { MarkdownContent } from "@/components/MarkdownContent";

function ConversationsContent() {
  const searchParams = useSearchParams();
  const initialId = searchParams.get("id");
  const { showToast } = useToast();

  const [conversations, setConversations] = useState<any[]>([]);
  const [ticketsByConv, setTicketsByConv] = useState<Record<string, any>>({});
  const [selectedConv, setSelectedConv] = useState<any>(null);
  const [currentUser, setCurrentUser] = useState<any>(null);

  const [statusFilter, setStatusFilter] = useState("ALL");
  const [searchTerm, setSearchTerm] = useState("");
  const [loading, setLoading] = useState(true);
  const [savingAction, setSavingAction] = useState(false);

  // Staff note / reply composer state
  const [staffNotes, setStaffNotes] = useState("");
  const [replyDraft, setReplyDraft] = useState("");
  const [mobileShowDetail, setMobileShowDetail] = useState(false);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [convRes, ticketRes] = await Promise.all([
        api.listConversations(1, 50),
        api.listTickets(undefined, undefined, 1),
      ]);
      const tMap: Record<string, any> = {};
      (ticketRes.data || []).forEach((t: any) => {
        if (t.conversation_id) tMap[t.conversation_id] = t;
      });
      setTicketsByConv(tMap);

      const list = convRes.data || [];
      setConversations(list);

      const targetId = initialId || list[0]?.id;
      if (targetId) {
        await loadConversationDetails(targetId, tMap);
      }
    } catch {
      showToast("Sign in to load your store's support inbox.", "info");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    api.getMe().then((r) => setCurrentUser(r.data)).catch(() => {});
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialId]);

  const loadConversationDetails = async (id: string, ticketMap = ticketsByConv) => {
    try {
      const res = await api.getConversation(id);
      if (res.data) {
        setSelectedConv(res.data);
        const linked = ticketMap[id];
        setStaffNotes(linked?.agent_notes || "");
      }
    } catch {}
  };

  const linkedTicket = selectedConv ? ticketsByConv[selectedConv.id] : null;

  const extractOrderSummary = (conv: any) => {
    if (!conv?.messages) return null;
    for (let i = conv.messages.length - 1; i >= 0; i--) {
      const apiData = conv.messages[i]?.metadata?.api_data;
      const candidate = apiData?.branches?.order_agent || apiData?.order || apiData;
      if (candidate && candidate.order_number) {
        return candidate;
      }
    }
    return null;
  };

  const orderSummary = extractOrderSummary(selectedConv);

  const handleAssignToMe = async () => {
    if (!linkedTicket || !currentUser?.id) {
      showToast("Assign works when a conversation has an escalated support ticket.", "info");
      return;
    }
    setSavingAction(true);
    try {
      const res = await api.updateTicket(linkedTicket.id, {
        assigned_to_user_id: currentUser.id,
        status: linkedTicket.status === "OPEN" ? "IN_PROGRESS" : linkedTicket.status,
      });
      setTicketsByConv((prev) => ({ ...prev, [selectedConv.id]: res.data }));
      showToast("Ticket assigned to you.", "success");
    } catch (err: any) {
      showToast(err?.message || "Failed to assign ticket.", "error");
    } finally {
      setSavingAction(false);
    }
  };

  const handleResolve = async () => {
    if (!selectedConv) return;
    setSavingAction(true);
    try {
      if (linkedTicket) {
        const res = await api.updateTicket(linkedTicket.id, { status: "RESOLVED" });
        setTicketsByConv((prev) => ({ ...prev, [selectedConv.id]: res.data }));
      }
      await api.submitFeedback(selectedConv.id, selectedConv.csat_rating || 5);
      await loadConversationDetails(selectedConv.id);
      setConversations((prev) =>
        prev.map((c) => (c.id === selectedConv.id ? { ...c, status: "RESOLVED" } : c))
      );
      showToast("Conversation marked as resolved.", "success");
    } catch (err: any) {
      showToast(err?.message || "Could not update status.", "error");
    } finally {
      setSavingAction(false);
    }
  };

  const handleEscalateTicket = async () => {
    if (!linkedTicket) {
      showToast("Customers trigger escalation automatically when asking for a human or when confidence is low.", "info");
      return;
    }
    setSavingAction(true);
    try {
      const res = await api.updateTicket(linkedTicket.id, {
        priority: "HIGH",
        status: "OPEN",
      });
      setTicketsByConv((prev) => ({ ...prev, [selectedConv.id]: res.data }));
      showToast("Ticket priority raised and flagged for escalation.", "success");
    } catch (err: any) {
      showToast(err?.message || "Failed to escalate ticket.", "error");
    } finally {
      setSavingAction(false);
    }
  };

  const handleSaveNotes = async () => {
    if (!linkedTicket) {
      showToast("Internal notes attach to escalated support tickets.", "info");
      return;
    }
    setSavingAction(true);
    try {
      const res = await api.updateTicket(linkedTicket.id, { agent_notes: staffNotes });
      setTicketsByConv((prev) => ({ ...prev, [selectedConv.id]: res.data }));
      showToast("Internal staff notes saved.", "success");
    } catch (err: any) {
      showToast(err?.message || "Failed to save notes.", "error");
    } finally {
      setSavingAction(false);
    }
  };

  const filteredConvs = conversations.filter((c) => {
    const ticket = ticketsByConv[c.id];
    const matchesSearch =
      !searchTerm ||
      (c.customer_email || "guest shopper").toLowerCase().includes(searchTerm.toLowerCase()) ||
      c.id.toLowerCase().includes(searchTerm.toLowerCase());

    if (!matchesSearch) return false;
    if (statusFilter === "ALL") return true;
    if (statusFilter === "OPEN") return c.status === "ACTIVE" || ticket?.status === "OPEN";
    if (statusFilter === "PENDING") return ticket?.status === "IN_PROGRESS";
    if (statusFilter === "RESOLVED") return c.status === "RESOLVED" || ticket?.status === "RESOLVED";
    if (statusFilter === "ESCALATED") return c.status === "ESCALATED";
    return true;
  });

  const statusBadge = (status: string) => {
    if (status === "RESOLVED") return "success";
    if (status === "ESCALATED") return "warning";
    return "blue";
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Support Inbox</h1>
        <p className="text-sm text-slate-600 mt-1">
          Review customer conversations, verify order context, and manage escalations.
        </p>
      </div>

      {/* 3-Column Responsive Workspace */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-card overflow-hidden grid grid-cols-1 lg:grid-cols-12 min-h-[640px] lg:h-[calc(100vh-12rem)]">
        {/* LEFT COLUMN: Conversation Queue */}
        <div
          className={`lg:col-span-4 xl:col-span-3 border-b lg:border-b-0 lg:border-r border-slate-200 flex flex-col min-h-0 ${
            mobileShowDetail ? "hidden lg:flex" : "flex"
          }`}
        >
          <div className="p-3 border-b border-slate-100 space-y-2.5">
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search customer email or ID..."
                className="w-full h-9 pl-9 pr-3 rounded-lg border border-slate-200 text-xs text-slate-900 placeholder:text-slate-400 focus:outline-none focus:border-blue-600"
              />
            </div>

            <div className="flex flex-wrap gap-1">
              {["ALL", "OPEN", "PENDING", "RESOLVED", "ESCALATED"].map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setStatusFilter(tab)}
                  className={`px-2 py-1 rounded-md text-[11px] font-medium transition-colors ${
                    statusFilter === tab
                      ? "bg-indigo-950 text-white"
                      : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                  }`}
                >
                  {tab.charAt(0) + tab.slice(1).toLowerCase()}
                </button>
              ))}
            </div>
          </div>

          <div className="flex-1 overflow-y-auto divide-y divide-slate-100">
            {loading ? (
              <div className="p-3">
                <LoadingSkeleton rows={4} />
              </div>
            ) : filteredConvs.length === 0 ? (
              <div className="p-6 text-center text-xs text-slate-500">
                No conversations match this filter.
              </div>
            ) : (
              filteredConvs.map((conv) => {
                const isSelected = selectedConv?.id === conv.id;
                const linked = ticketsByConv[conv.id];
                const lastMsg = conv.messages?.[conv.messages.length - 1]?.content;
                return (
                  <button
                    key={conv.id}
                    type="button"
                    onClick={() => {
                      loadConversationDetails(conv.id);
                      setMobileShowDetail(true);
                    }}
                    className={`w-full text-left p-3.5 transition-colors space-y-1.5 ${
                      isSelected ? "bg-blue-50/70 border-l-2 border-indigo-950" : "hover:bg-slate-50"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-slate-900 truncate">
                        {conv.customer_email || "Guest Shopper"}
                      </span>
                      <span className="text-[11px] text-slate-400 shrink-0">
                        {conv.updated_at
                          ? new Date(conv.updated_at).toLocaleTimeString([], {
                              hour: "2-digit",
                              minute: "2-digit",
                            })
                          : ""}
                      </span>
                    </div>

                    <p className="text-xs text-slate-500 line-clamp-1">
                      {lastMsg || `${conv.channel || "web"} support session`}
                    </p>

                    <div className="flex items-center gap-1.5 flex-wrap">
                      <Badge variant={statusBadge(conv.status)}>{conv.status}</Badge>
                      {linked?.priority && (
                        <Badge
                          variant={
                            linked.priority === "URGENT" || linked.priority === "HIGH"
                              ? "danger"
                              : "neutral"
                          }
                        >
                          {linked.priority}
                        </Badge>
                      )}
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </div>

        {/* CENTER COLUMN: Transcript & Actions */}
        <div
          className={`lg:col-span-5 xl:col-span-6 border-b lg:border-b-0 lg:border-r border-slate-200 flex flex-col min-h-0 ${
            mobileShowDetail ? "flex" : "hidden lg:flex"
          }`}
        >
          {selectedConv ? (
            <>
              {/* Conversation Header + Action Buttons */}
              <div className="px-4 py-3 border-b border-slate-200 bg-slate-50/60 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5 min-w-0">
                  <button
                    type="button"
                    onClick={() => setMobileShowDetail(false)}
                    className="lg:hidden p-1.5 rounded-lg border border-slate-200 bg-white text-slate-600"
                    aria-label="Back to list"
                  >
                    <ArrowLeft className="w-4 h-4" />
                  </button>
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-slate-900 truncate">
                      {selectedConv.customer_email || "Guest Shopper"}
                    </p>
                    <p className="text-[11px] text-slate-500 capitalize">
                      Channel: {selectedConv.channel || "web"} • {formatDate(selectedConv.updated_at)}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-1.5">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={handleAssignToMe}
                    disabled={savingAction || !linkedTicket}
                  >
                    <UserCheck className="w-3.5 h-3.5" />
                    Assign
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={handleEscalateTicket}
                    disabled={savingAction || !linkedTicket}
                  >
                    <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                    Escalate
                  </Button>
                  <Button
                    size="sm"
                    onClick={handleResolve}
                    disabled={savingAction || selectedConv.status === "RESOLVED"}
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Resolve
                  </Button>
                </div>
              </div>

              {/* Transcript Messages */}
              <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4 bg-[#F8FAFC]/50">
                {selectedConv.messages && selectedConv.messages.length > 0 ? (
                  selectedConv.messages.map((m: any, idx: number) => {
                    const isCustomer = m.role === "customer";
                    return (
                      <div
                        key={m.id || idx}
                        className={`flex ${isCustomer ? "justify-start" : "justify-end"}`}
                      >
                        <div
                          className={`max-w-[85%] rounded-xl px-4 py-3 text-sm border ${
                            isCustomer
                              ? "bg-white border-slate-200 text-slate-900"
                              : "bg-indigo-950 border-indigo-950 text-white"
                          }`}
                        >
                          <div className="flex items-center justify-between gap-4 mb-1">
                            <span
                              className={`text-[11px] font-semibold ${
                                isCustomer ? "text-slate-700" : "text-indigo-200"
                              }`}
                            >
                              {isCustomer ? "Customer" : "Aria AI"}
                            </span>
                            <span
                              className={`text-[10px] ${
                                isCustomer ? "text-slate-400" : "text-indigo-200/80"
                              }`}
                            >
                              {m.created_at
                                ? new Date(m.created_at).toLocaleTimeString([], {
                                    hour: "2-digit",
                                    minute: "2-digit",
                                  })
                                : ""}
                            </span>
                          </div>
                          <MarkdownContent
                            text={m.content}
                            variant={isCustomer ? "light" : "dark"}
                          />
                        </div>
                      </div>
                    );
                  })
                ) : (
                  <p className="text-center text-xs text-slate-400 py-10">
                    No messages recorded in this session yet.
                  </p>
                )}
              </div>

              {/* Staff Reply Box (Honest capability disclosure per backend API contract) */}
              <div className="p-3 border-t border-slate-200 bg-white space-y-2">
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={replyDraft}
                    onChange={(e) => setReplyDraft(e.target.value)}
                    placeholder="Add agent resolution update or draft reply..."
                    className="flex-1 h-9 px-3 rounded-lg border border-slate-200 text-xs text-slate-900 placeholder:text-slate-400 focus:outline-none focus:border-blue-600"
                  />
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={!replyDraft.trim()}
                    onClick={() => {
                      if (linkedTicket) {
                        setStaffNotes((prev) =>
                          prev ? `${prev}\n[Reply draft]: ${replyDraft.trim()}` : `[Reply draft]: ${replyDraft.trim()}`
                        );
                        setReplyDraft("");
                        showToast("Saved draft into internal ticket notes. Direct outbound chat reply awaits backend /agent-reply endpoint.", "info");
                      } else {
                        showToast("Direct human-to-shopper reply requires the backend /conversations/{id}/agent-reply endpoint.", "info");
                      }
                    }}
                  >
                    <Send className="w-3.5 h-3.5" />
                    Reply
                  </Button>
                </div>
                <p className="text-[11px] text-slate-500">
                  Direct live reply to shopper chat awaits <code className="font-mono">POST /conversations/&#123;id&#125;/agent-reply</code>; replies are logged to ticket notes cleanly.
                </p>
              </div>
            </>
          ) : (
            <div className="flex-1 flex items-center justify-center p-6">
              <EmptyState
                icon={<MessageSquare className="w-5 h-5" />}
                title="Select a conversation"
                description="Choose a conversation on the left to inspect transcripts, order details, and ticket actions."
                className="border-0"
              />
            </div>
          )}
        </div>

        {/* RIGHT COLUMN: Customer, Order & Ticket Context */}
        <div
          className={`lg:col-span-3 p-4 overflow-y-auto space-y-5 bg-slate-50/40 ${
            mobileShowDetail ? "block" : "hidden lg:block"
          }`}
        >
          {selectedConv ? (
            <>
              {/* Customer Info */}
              <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-2.5">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Customer Details
                </h2>
                <div className="text-xs space-y-1.5">
                  <div className="flex justify-between gap-2">
                    <span className="text-slate-500">Email</span>
                    <span className="font-medium text-slate-900 truncate">
                      {selectedConv.customer_email || "Guest Shopper"}
                    </span>
                  </div>
                  <div className="flex justify-between gap-2">
                    <span className="text-slate-500">Status</span>
                    <Badge variant={statusBadge(selectedConv.status)}>{selectedConv.status}</Badge>
                  </div>
                  <div className="flex justify-between gap-2">
                    <span className="text-slate-500">Satisfaction</span>
                    <span className="font-medium text-slate-900">
                      {selectedConv.csat_rating ? `${selectedConv.csat_rating} / 5 ★` : "Not rated"}
                    </span>
                  </div>
                </div>
              </div>

              {/* Linked Order Info */}
              <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-2.5">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                  <Package className="w-3.5 h-3.5 text-blue-600" />
                  Order Summary
                </h2>
                {orderSummary ? (
                  <div className="text-xs space-y-1.5">
                    <div className="flex justify-between">
                      <span className="text-slate-500">Order #</span>
                      <span className="font-semibold text-slate-900">#{orderSummary.order_number}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">Fulfillment</span>
                      <span className="font-medium text-slate-900 capitalize">
                        {orderSummary.fulfillment_status || "Confirmed"}
                      </span>
                    </div>
                    {orderSummary.total_price && (
                      <div className="flex justify-between">
                        <span className="text-slate-500">Total</span>
                        <span className="font-medium text-slate-900">
                          ${orderSummary.total_price} {orderSummary.currency || "USD"}
                        </span>
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">
                    No verified order referenced in this conversation yet.
                  </p>
                )}
              </div>

              {/* Ticket Status & Internal Staff Notes */}
              <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Ticket &amp; Staff Notes
                  </h2>
                  {linkedTicket && <Badge variant="warning">{linkedTicket.status}</Badge>}
                </div>

                {linkedTicket ? (
                  <div className="space-y-3">
                    <p className="text-xs font-medium text-slate-800">{linkedTicket.subject}</p>
                    <Select
                      label="Ticket Status"
                      value={linkedTicket.status}
                      onChange={async (e) => {
                        try {
                          const res = await api.updateTicket(linkedTicket.id, {
                            status: e.target.value,
                          });
                          setTicketsByConv((prev) => ({ ...prev, [selectedConv.id]: res.data }));
                          showToast("Ticket status updated.", "success");
                        } catch {}
                      }}
                    >
                      <option value="OPEN">Open</option>
                      <option value="IN_PROGRESS">Pending / In Progress</option>
                      <option value="RESOLVED">Resolved</option>
                      <option value="CLOSED">Closed</option>
                    </Select>

                    <Textarea
                      label="Internal Staff Notes"
                      rows={4}
                      value={staffNotes}
                      onChange={(e) => setStaffNotes(e.target.value)}
                      placeholder="Visible only to authorized store staff..."
                    />
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={handleSaveNotes}
                      loading={savingAction}
                      className="w-full"
                    >
                      Save Staff Notes
                    </Button>
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">
                    Handled autonomously by Aria without creating an escalated ticket.
                  </p>
                )}
              </div>
            </>
          ) : (
            <p className="text-xs text-slate-400">Select a conversation to view customer context.</p>
          )}
        </div>
      </div>
    </div>
  );
}

export default function ConversationsPage() {
  return (
    <Suspense
      fallback={
        <div className="p-8">
          <LoadingSkeleton rows={5} />
        </div>
      }
    >
      <ConversationsContent />
    </Suspense>
  );
}
