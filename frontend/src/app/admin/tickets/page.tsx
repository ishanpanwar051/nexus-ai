"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Clock, LifeBuoy, ShieldCheck, UserCheck } from "lucide-react";
import { api } from "@/lib/api";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  LoadingSkeleton,
  Modal,
  Select,
  Textarea,
} from "@/components/ui";
import { useToast } from "@/components/ui/Toast";

interface Ticket {
  id: string;
  tenant_id: string;
  conversation_id: string;
  customer_email?: string;
  subject: string;
  status: "OPEN" | "IN_PROGRESS" | "RESOLVED" | "CLOSED";
  priority: "LOW" | "MEDIUM" | "HIGH" | "URGENT";
  assigned_to_user_id?: string;
  escalation_reason?: string;
  agent_notes?: string;
  created_at: string;
  updated_at: string;
}

export default function TicketsPage() {
  const { showToast } = useToast();
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [priorityFilter, setPriorityFilter] = useState<string>("ALL");
  const [selectedTicket, setSelectedTicket] = useState<Ticket | null>(null);
  const [editNotes, setEditNotes] = useState("");
  const [editStatus, setEditStatus] = useState<Ticket["status"]>("OPEN");
  const [editPriority, setEditPriority] = useState<Ticket["priority"]>("MEDIUM");
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [userRole, setUserRole] = useState<string>("store_owner");

  const fetchTickets = async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const s = statusFilter === "ALL" ? undefined : statusFilter;
      const p = priorityFilter === "ALL" ? undefined : priorityFilter;
      const res = await api.listTickets(s, p);
      setTickets(res.data || []);
    } catch (err: any) {
      setErrorMsg(err?.message || "Sign in to load support tickets.");
      setTickets([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    api.getMe().then((r) => setUserRole(r.data?.role || "store_owner")).catch(() => {});
  }, []);

  useEffect(() => {
    fetchTickets();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter, priorityFilter]);

  const openTicketModal = (ticket: Ticket) => {
    setSelectedTicket(ticket);
    setEditNotes(ticket.agent_notes || "");
    setEditStatus(ticket.status);
    setEditPriority(ticket.priority);
  };

  const handleUpdateTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTicket) return;
    setSaving(true);
    try {
      const res = await api.updateTicket(selectedTicket.id, {
        status: editStatus,
        priority: editPriority,
        agent_notes: editNotes,
      });
      const updated = res.data || {
        ...selectedTicket,
        status: editStatus,
        priority: editPriority,
        agent_notes: editNotes,
      };
      setTickets((prev) => prev.map((t) => (t.id === selectedTicket.id ? updated : t)));
      setSelectedTicket(null);
      showToast("Support ticket updated.", "success");
    } catch (err: any) {
      showToast(err?.message || "Failed to update support ticket.", "error");
    } finally {
      setSaving(false);
    }
  };

  const getStatusBadge = (status: Ticket["status"]) => {
    if (status === "RESOLVED" || status === "CLOSED") return "success";
    if (status === "IN_PROGRESS") return "blue";
    return "warning";
  };

  const getPriorityBadge = (priority: Ticket["priority"]) => {
    if (priority === "URGENT" || priority === "HIGH") return "danger";
    if (priority === "MEDIUM") return "indigo";
    return "neutral";
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Support Tickets</h1>
          <p className="text-sm text-slate-600 mt-1">
            Review escalated conversations requiring human assistance or follow-up.
          </p>
        </div>

        {(userRole === "store_owner" || userRole === "platform_admin") && (
          <Link
            href="/admin/approvals"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700 shadow-card"
          >
            <ShieldCheck className="w-4 h-4 text-indigo-950" />
            Manage Sensitive Approvals →
          </Link>
        )}
      </div>

      {/* Filters */}
      <Card className="p-4 flex flex-wrap items-center gap-4">
        <div className="w-48">
          <Select
            label="Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="ALL">All Statuses</option>
            <option value="OPEN">Open</option>
            <option value="IN_PROGRESS">In Progress</option>
            <option value="RESOLVED">Resolved</option>
            <option value="CLOSED">Closed</option>
          </Select>
        </div>
        <div className="w-48">
          <Select
            label="Priority"
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
          >
            <option value="ALL">All Priorities</option>
            <option value="URGENT">Urgent</option>
            <option value="HIGH">High</option>
            <option value="MEDIUM">Medium</option>
            <option value="LOW">Low</option>
          </Select>
        </div>
      </Card>

      {errorMsg && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs">
          {errorMsg}
        </div>
      )}

      {loading ? (
        <LoadingSkeleton rows={4} />
      ) : tickets.length === 0 ? (
        <EmptyState
          icon={<CheckCircle2 className="w-5 h-5 text-emerald-600" />}
          title="No pending support tickets"
          description="Escalated customer inquiries will appear here automatically for your team to triage."
        />
      ) : (
        <div className="space-y-3">
          {tickets.map((ticket) => (
            <Card
              key={ticket.id}
              onClick={() => openTicketModal(ticket)}
              className="p-5 hover:border-slate-300 cursor-pointer transition-colors"
            >
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div className="space-y-1.5 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <Badge variant={getStatusBadge(ticket.status)}>
                      {ticket.status.replace("_", " ")}
                    </Badge>
                    <Badge variant={getPriorityBadge(ticket.priority)}>{ticket.priority}</Badge>
                    <span className="text-xs text-slate-500">
                      {ticket.customer_email || "Guest Customer"}
                    </span>
                  </div>
                  <h3 className="text-sm font-semibold text-slate-900">{ticket.subject}</h3>
                  {ticket.escalation_reason && (
                    <p className="text-xs text-slate-600 line-clamp-1">{ticket.escalation_reason}</p>
                  )}
                </div>

                <div className="flex items-center gap-4 text-xs text-slate-500 shrink-0">
                  <span className="inline-flex items-center gap-1">
                    <UserCheck className="w-3.5 h-3.5" />
                    {ticket.assigned_to_user_id ? "Assigned" : "Unassigned"}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Clock className="w-3.5 h-3.5" />
                    {new Date(ticket.created_at).toLocaleDateString()}
                  </span>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Ticket Update Modal */}
      <Modal
        open={Boolean(selectedTicket)}
        onClose={() => setSelectedTicket(null)}
        title={selectedTicket?.subject || "Manage Ticket"}
        description={
          selectedTicket?.customer_email
            ? `Customer: ${selectedTicket.customer_email}`
            : undefined
        }
      >
        {selectedTicket && (
          <form onSubmit={handleUpdateTicket} className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <Select
                label="Status"
                value={editStatus}
                onChange={(e) => setEditStatus(e.target.value as Ticket["status"])}
              >
                <option value="OPEN">Open</option>
                <option value="IN_PROGRESS">In Progress</option>
                <option value="RESOLVED">Resolved</option>
                <option value="CLOSED">Closed</option>
              </Select>
              <Select
                label="Priority"
                value={editPriority}
                onChange={(e) => setEditPriority(e.target.value as Ticket["priority"])}
              >
                <option value="LOW">Low</option>
                <option value="MEDIUM">Medium</option>
                <option value="HIGH">High</option>
                <option value="URGENT">Urgent</option>
              </Select>
            </div>

            <Textarea
              label="Internal Staff Notes"
              rows={4}
              value={editNotes}
              onChange={(e) => setEditNotes(e.target.value)}
              placeholder="Document resolution details for the support team..."
            />

            <div className="flex items-center justify-between pt-2">
              {selectedTicket.conversation_id ? (
                <Link
                  href={`/admin/conversations?id=${selectedTicket.conversation_id}`}
                  className="text-xs font-medium text-blue-600 hover:underline inline-flex items-center gap-1"
                >
                  <LifeBuoy className="w-3.5 h-3.5" />
                  View Chat Transcript
                </Link>
              ) : (
                <span />
              )}
              <div className="flex gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setSelectedTicket(null)}
                >
                  Cancel
                </Button>
                <Button type="submit" size="sm" loading={saving}>
                  Save Changes
                </Button>
              </div>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
