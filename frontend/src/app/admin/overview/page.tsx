"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Clock,
  LifeBuoy,
  MessageSquare,
  Star,
} from "lucide-react";
import { api } from "@/lib/api";
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  LoadingSkeleton,
  SimpleBarChart,
  SimpleLineChart,
} from "@/components/ui";

export default function OverviewPage() {
  const [metrics, setMetrics] = useState<any>(null);
  const [recentConversations, setRecentConversations] = useState<any[]>([]);
  const [openTicketCount, setOpenTicketCount] = useState<number>(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadOverview() {
      setLoading(true);
      setError(null);
      try {
        const [analyticsRes, convRes, ticketRes] = await Promise.all([
          api.getAnalyticsOverview(),
          api.listConversations(1, 50),
          api.listTickets("OPEN"),
        ]);
        if (analyticsRes.data) setMetrics(analyticsRes.data);
        if (convRes.data) setRecentConversations(convRes.data);
        setOpenTicketCount(
          ticketRes.pagination?.total ??
            analyticsRes.data?.open_tickets ??
            (ticketRes.data?.length || 0)
        );
      } catch (err: any) {
        setError(err?.message || "Sign in to load your live store analytics.");
      } finally {
        setLoading(false);
      }
    }
    loadOverview();
  }, []);

  // Derive honest chart series strictly from loaded real DB conversations
  const convOverTimeData = (() => {
    if (!recentConversations.length) return [];
    const byDate: Record<string, number> = {};
    [...recentConversations]
      .sort(
        (a, b) =>
          new Date(a.created_at || 0).getTime() - new Date(b.created_at || 0).getTime()
      )
      .forEach((c) => {
        const label = c.created_at
          ? new Date(c.created_at).toLocaleDateString("en-US", { month: "short", day: "numeric" })
          : "Recent";
        byDate[label] = (byDate[label] || 0) + 1;
      });
    return Object.entries(byDate)
      .slice(-7)
      .map(([label, value]) => ({ label, value }));
  })();

  const resolutionData = metrics
    ? [
        { label: "Resolved", value: metrics.resolved_conversations ?? 0 },
        {
          label: "Active",
          value: Math.max(
            0,
            (metrics.total_conversations ?? 0) -
              (metrics.resolved_conversations ?? 0) -
              (metrics.escalated_conversations ?? 0)
          ),
        },
        { label: "Escalated", value: metrics.escalated_conversations ?? 0 },
      ].filter((d) => (metrics.total_conversations ?? 0) > 0 || d.value > 0)
    : [];

  const csatDistribution = (() => {
    const rated = recentConversations.filter((c) => typeof c.csat_rating === "number");
    if (!rated.length) return [];
    return [5, 4, 3, 2, 1].map((stars) => ({
      label: `${stars} Star${stars === 1 ? "" : "s"}`,
      value: rated.filter((c) => c.csat_rating === stars).length,
    }));
  })();

  const channelVolume = (() => {
    if (!recentConversations.length) return [];
    const counts: Record<string, number> = {};
    recentConversations.forEach((c) => {
      const ch = (c.channel || "widget").toUpperCase();
      counts[ch] = (counts[ch] || 0) + 1;
    });
    return Object.entries(counts).map(([label, value]) => ({ label, value }));
  })();

  const statusBadge = (status: string) => {
    if (status === "RESOLVED") return "success";
    if (status === "ESCALATED") return "warning";
    return "blue";
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Overview</h1>
          <p className="text-sm text-slate-600 mt-1">
            Monitor customer support volume, resolution performance, and recent conversations.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            href="/admin/knowledge"
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700 shadow-card"
          >
            <BookOpen className="w-3.5 h-3.5 text-slate-500" />
            Add Knowledge Doc
          </Link>
          <Link
            href="/chat"
            target="_blank"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-950 hover:bg-indigo-900 text-white text-xs font-medium shadow-card"
          >
            <MessageSquare className="w-3.5 h-3.5" />
            Test Customer Chat
          </Link>
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs">
          {error}
        </div>
      )}

      {/* 5 Business KPI Cards */}
      {loading && !metrics ? (
        <LoadingSkeleton rows={2} />
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <Card className="p-4">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Total Conversations</span>
              <MessageSquare className="w-4 h-4 text-blue-600" />
            </div>
            <p className="text-2xl font-bold text-slate-900 mt-2 tabular-nums">
              {metrics?.total_conversations ?? 0}
            </p>
            <p className="text-[11px] text-slate-500 mt-1">All recorded sessions (All time)</p>
          </Card>

          <Card className="p-4">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Resolved Conversations</span>
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            </div>
            <p className="text-2xl font-bold text-slate-900 mt-2 tabular-nums">
              {metrics?.resolved_conversations ?? 0}
            </p>
            <p className="text-[11px] text-slate-500 mt-1">
              {metrics?.resolution_rate_percent ?? 0}% completed rate
            </p>
          </Card>

          <Card className="p-4">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Pending Tickets</span>
              <LifeBuoy className="w-4 h-4 text-amber-600" />
            </div>
            <p className="text-2xl font-bold text-slate-900 mt-2 tabular-nums">
              {openTicketCount}
            </p>
            <p className="text-[11px] text-slate-500 mt-1">Awaiting support team review</p>
          </Card>

          <Card className="p-4">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Customer Satisfaction</span>
              <Star className="w-4 h-4 text-amber-500" />
            </div>
            <p className="text-2xl font-bold text-slate-900 mt-2 tabular-nums">
              {metrics?.average_csat !== null && metrics?.average_csat !== undefined
                ? `${metrics.average_csat} / 5`
                : "—"}
            </p>
            <p className="text-[11px] text-slate-500 mt-1">Average rating from chat feedback</p>
          </Card>

          <Card className="p-4">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Avg Response Time</span>
              <Clock className="w-4 h-4 text-indigo-700" />
            </div>
            <p className="text-2xl font-bold text-slate-900 mt-2 tabular-nums">
              {metrics?.average_latency_ms
                ? `${(metrics.average_latency_ms / 1000).toFixed(2)}s`
                : "—"}
            </p>
            <p className="text-[11px] text-slate-500 mt-1">Measured Aria reply speed</p>
          </Card>
        </div>
      )}

      {/* Clean Business Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Conversations Over Time</CardTitle>
              <CardDescription>Daily customer sessions (recent 7 active days)</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <SimpleLineChart
              data={convOverTimeData}
              emptyLabel="No conversation sessions yet. Start a chat to view daily trends."
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Resolution Trends</CardTitle>
              <CardDescription>Breakdown of resolved, active, and escalated conversations</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <SimpleBarChart
              data={resolutionData}
              barColor="#1e1b4b"
              emptyLabel="No resolved or active conversations recorded yet."
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Customer Satisfaction</CardTitle>
              <CardDescription>Distribution of 1–5 star customer ratings</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <SimpleBarChart
              data={csatDistribution}
              barColor="#059669"
              emptyLabel="No customer satisfaction ratings submitted yet."
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Support Volume by Channel</CardTitle>
              <CardDescription>Where customers initiate support conversations</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <SimpleBarChart
              data={channelVolume}
              barColor="#2563eb"
              emptyLabel="No channel volume recorded yet."
            />
          </CardContent>
        </Card>
      </div>

      {/* Recent Activity */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle>Recent Activity</CardTitle>
            <CardDescription>Latest customer conversations and escalations</CardDescription>
          </div>
          <Link
            href="/admin/conversations"
            className="text-xs font-medium text-blue-600 hover:text-blue-700 inline-flex items-center gap-1"
          >
            Open Support Inbox
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </CardHeader>

        {recentConversations.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={<MessageSquare className="w-5 h-5" />}
              title="No conversations yet"
              description="Open the customer chat or storefront demo to send a test inquiry and watch live activity appear here."
              className="border-0 p-4"
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-medium">
                <tr>
                  <th className="py-3 px-5">Customer</th>
                  <th className="py-3 px-4">Channel</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Rating</th>
                  <th className="py-3 px-5 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {recentConversations.slice(0, 6).map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3 px-5 font-medium text-slate-900">
                      {c.customer_email || "Guest Shopper"}
                    </td>
                    <td className="py-3 px-4 text-slate-600 capitalize">{c.channel || "web"}</td>
                    <td className="py-3 px-4">
                      <Badge variant={statusBadge(c.status)}>{c.status}</Badge>
                    </td>
                    <td className="py-3 px-4 text-slate-600">
                      {c.csat_rating ? `${c.csat_rating} / 5 ★` : "—"}
                    </td>
                    <td className="py-3 px-5 text-right">
                      <Link
                        href={`/admin/conversations?id=${c.id}`}
                        className="text-blue-600 hover:text-blue-700 font-medium"
                      >
                        Open →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
