"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  CheckCircle2,
  CheckSquare,
  Clock,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { api } from "@/lib/api";
import { Badge, Button, Card, EmptyState, LoadingSkeleton, Modal, Textarea } from "@/components/ui";
import { useToast } from "@/components/ui/Toast";

interface ApprovalItem {
  id: string;
  requested_action: string;
  status: "PENDING" | "APPROVED" | "REJECTED" | "EXECUTED" | "CANCELLED";
  order_number?: string;
  customer_email?: string;
  amount?: string;
  currency: string;
  reason: string;
  rejection_reason?: string;
  idempotency_key: string;
  execution_result?: Record<string, any>;
  audit_trail?: Array<{ timestamp: string; actor: string; event: string; note: string }>;
  created_at: string;
}

export default function ApprovalsPage() {
  const { showToast } = useToast();
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [rejectModalId, setRejectModalId] = useState<string | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [actingId, setActingId] = useState<string | null>(null);
  const [userRole, setUserRole] = useState<string>("store_owner");

  const loadApprovals = async (filter: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listApprovals(filter);
      setApprovals(res.data || []);
    } catch (err: any) {
      setError(err?.message || "Sign in as store owner to manage sensitive operation approvals.");
      setApprovals([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    api.getMe().then((r) => setUserRole(r.data?.role || "store_owner")).catch(() => {});
  }, []);

  useEffect(() => {
    loadApprovals(statusFilter);
  }, [statusFilter]);

  const canReview = userRole === "store_owner" || userRole === "platform_admin";

  const handleApprove = async (item: ApprovalItem) => {
    setActingId(item.id);
    try {
      const res = await api.approveRequest(item.id, "Approved via Merchant Portal");
      showToast(res.message || `Approved ${item.requested_action}`, "success");
      await loadApprovals(statusFilter);
    } catch (err: any) {
      showToast(err?.message || "Approval requires Store Owner authorization.", "error");
    } finally {
      setActingId(null);
    }
  };

  const handleRejectSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!rejectModalId || rejectReason.trim().length < 3) return;
    setActingId(rejectModalId);
    try {
      await api.rejectRequest(rejectModalId, rejectReason.trim());
      showToast("Approval request rejected and logged.", "success");
      setRejectModalId(null);
      setRejectReason("");
      await loadApprovals(statusFilter);
    } catch (err: any) {
      showToast(err?.message || "Failed to reject approval request.", "error");
    } finally {
      setActingId(null);
    }
  };

  const badgeVariant = (status: string) => {
    if (status === "PENDING") return "warning";
    if (status === "EXECUTED" || status === "APPROVED") return "success";
    return "danger";
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <Link
            href="/admin/tickets"
            className="text-xs font-medium text-slate-500 hover:text-slate-900 inline-flex items-center gap-1 mb-2"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Support Tickets
          </Link>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 flex items-center gap-2">
            <CheckSquare className="w-6 h-6 text-indigo-950" />
            Human-in-the-Loop Approvals
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Review customer refund, cancellation, or replacement requests before any store action executes.
          </p>
        </div>

        <Button variant="outline" size="sm" onClick={() => loadApprovals(statusFilter)} loading={loading}>
          <RefreshCw className="w-3.5 h-3.5" /> Refresh Queue
        </Button>
      </div>

      <div className="p-4 rounded-xl bg-blue-50 border border-blue-200 flex items-start gap-3 text-xs text-slate-700">
        <ShieldCheck className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
        <span>
          Refunds and cancellations require verified owner sign-off. Each action enforces single-execution protection so duplicate clicks never double-refund.
        </span>
      </div>

      {/* Filter Pills */}
      <div className="flex flex-wrap gap-2">
        {["ALL", "PENDING", "EXECUTED", "REJECTED"].map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => setStatusFilter(tab)}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
              statusFilter === tab
                ? "bg-indigo-950 border-indigo-950 text-white"
                : "bg-white border-slate-200 text-slate-600 hover:bg-slate-50"
            }`}
          >
            {tab.charAt(0) + tab.slice(1).toLowerCase()}
          </button>
        ))}
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs">
          {error}
        </div>
      )}

      {loading ? (
        <LoadingSkeleton rows={3} />
      ) : approvals.length === 0 ? (
        <EmptyState
          icon={<Clock className="w-5 h-5" />}
          title={
            statusFilter === "ALL"
              ? "No approval requests"
              : `No ${statusFilter.toLowerCase()} approval requests`
          }
          description="When a customer asks Aria to refund, cancel, or replace a verified order, it appears here for owner confirmation."
        />
      ) : (
        <div className="space-y-4">
          {approvals.map((item) => (
            <Card key={item.id} className="p-5 space-y-4">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-sm font-semibold text-slate-900">
                      {item.requested_action.replace("_", " ")}
                    </span>
                    {item.order_number && (
                      <span className="text-xs font-mono text-blue-700 bg-blue-50 px-2 py-0.5 rounded">
                        Order #{item.order_number}
                      </span>
                    )}
                    <Badge variant={badgeVariant(item.status)}>{item.status}</Badge>
                  </div>
                  <p className="text-xs text-slate-500">
                    Customer: {item.customer_email || "N/A"} • Amount:{" "}
                    <strong className="text-slate-900">
                      ${item.amount || "0.00"} {item.currency}
                    </strong>
                  </p>
                </div>

                {item.status === "PENDING" && canReview && (
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      onClick={() => handleApprove(item)}
                      loading={actingId === item.id}
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Approve &amp; Execute
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        setRejectModalId(item.id);
                        setRejectReason("");
                      }}
                      disabled={actingId === item.id}
                      className="text-rose-600 border-rose-200 hover:bg-rose-50"
                    >
                      <XCircle className="w-3.5 h-3.5" />
                      Reject
                    </Button>
                  </div>
                )}
              </div>

              <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200/80 text-xs text-slate-700 space-y-1.5">
                <p className="font-medium text-slate-900">Customer Request</p>
                <p>{item.reason}</p>
                {item.rejection_reason && (
                  <p className="text-rose-700 font-medium pt-1">
                    Rejection Reason: {item.rejection_reason}
                  </p>
                )}
                {item.execution_result?.execution_id && (
                  <p className="text-emerald-700 font-mono text-[11px] pt-1">
                    Executed cleanly (Ref: {item.execution_result.execution_id})
                  </p>
                )}
              </div>

              {item.audit_trail && item.audit_trail.length > 0 && (
                <div className="flex flex-wrap gap-2 text-[11px] text-slate-500">
                  {item.audit_trail.map((evt, idx) => (
                    <span key={idx} className="px-2.5 py-1 rounded-md bg-slate-100 border border-slate-200">
                      <strong className="text-slate-800">{evt.event}</strong> • {evt.actor}
                    </span>
                  ))}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={Boolean(rejectModalId)}
        onClose={() => setRejectModalId(null)}
        title="Reject Approval Request"
        description="Provide a clear reason recorded in the store's audit trail."
        maxWidthClass="max-w-md"
      >
        <form onSubmit={handleRejectSubmit} className="space-y-4">
          <Textarea
            required
            minLength={3}
            label="Rejection Reason"
            rows={3}
            value={rejectReason}
            onChange={(e) => setRejectReason(e.target.value)}
            placeholder="Example: Return window expired or order has already shipped..."
          />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" size="sm" onClick={() => setRejectModalId(null)}>
              Cancel
            </Button>
            <Button type="submit" variant="danger" size="sm" loading={Boolean(actingId)}>
              Confirm Reject
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
