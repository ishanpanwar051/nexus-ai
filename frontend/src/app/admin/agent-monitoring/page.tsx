"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Activity, ArrowLeft, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import { Badge, Button, Card, CardHeader, CardTitle, EmptyState, Select } from "@/components/ui";

interface TraceItem {
  id: string;
  correlation_id: string;
  primary_intent: string;
  active_agent: string;
  model_name: string;
  total_tokens: number;
  estimated_cost_usd: number;
  total_duration_ms: number;
  final_confidence: number;
  status: string;
  agent_sequence: Array<{ agent_name: string; duration_ms: number; retries: number; status: string }>;
  handoffs: Array<{ source_agent: string; target_agent: string; reason: string }>;
}

export default function AgentMonitoringPage() {
  const [summary, setSummary] = useState<any>(null);
  const [agentBreakdown, setAgentBreakdown] = useState<any[]>([]);
  const [recentErrors, setRecentErrors] = useState<any[]>([]);
  const [traces, setTraces] = useState<TraceItem[]>([]);
  const [selectedTrace, setSelectedTrace] = useState<TraceItem | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadTraces = async (status?: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getExecutionTraces(status || undefined, 50);
      if (res.data) {
        setSummary(res.data.summary);
        setAgentBreakdown(res.data.agent_breakdown || []);
        setRecentErrors(res.data.recent_errors || []);
        setTraces(res.data.traces || []);
      }
    } catch (err: any) {
      setError(err?.message || "Sign in as store owner to inspect execution traces.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTraces(statusFilter);
  }, [statusFilter]);

  const statusBadge = (status: string) => {
    if (status === "success") return "success";
    if (status === "escalated") return "warning";
    return "danger";
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <Link
            href="/admin/ai-performance"
            className="text-xs font-medium text-slate-500 hover:text-slate-900 inline-flex items-center gap-1 mb-2"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to AI Performance
          </Link>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 flex items-center gap-2">
            <Activity className="w-6 h-6 text-indigo-950" />
            Agent Execution Traces
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Detailed administrator view of correlation IDs, execution timing, token consumption, and handoffs.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <div className="w-40">
            <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Statuses</option>
              <option value="success">Success</option>
              <option value="escalated">Escalated</option>
              <option value="blocked">Blocked</option>
              <option value="failed">Failed</option>
            </Select>
          </div>
          <Button variant="outline" size="sm" onClick={() => loadTraces(statusFilter)} loading={loading}>
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </Button>
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs">
          {error}
        </div>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-6 gap-4">
        <Card className="p-4">
          <span className="text-xs text-slate-500">Total Executions</span>
          <p className="text-xl font-bold text-slate-900 mt-1">{summary?.total_executions ?? 0}</p>
        </Card>
        <Card className="p-4">
          <span className="text-xs text-slate-500">Successful</span>
          <p className="text-xl font-bold text-emerald-700 mt-1">{summary?.successful_executions ?? 0}</p>
        </Card>
        <Card className="p-4">
          <span className="text-xs text-slate-500">Failed</span>
          <p className="text-xl font-bold text-rose-700 mt-1">{summary?.failed_executions ?? 0}</p>
        </Card>
        <Card className="p-4">
          <span className="text-xs text-slate-500">Avg Latency</span>
          <p className="text-xl font-bold text-slate-900 mt-1">{summary?.average_latency_ms ?? 0} ms</p>
        </Card>
        <Card className="p-4">
          <span className="text-xs text-slate-500">Tokens Used</span>
          <p className="text-xl font-bold text-slate-900 mt-1">{(summary?.total_tokens ?? 0).toLocaleString()}</p>
        </Card>
        <Card className="p-4">
          <span className="text-xs text-slate-500">Est. Cost</span>
          <p className="text-xl font-bold text-slate-900 mt-1">${Number(summary?.estimated_cost_usd ?? 0).toFixed(4)}</p>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">Agent Node Latencies</h2>
          {agentBreakdown.length === 0 ? (
            <p className="text-xs text-slate-500">No traced agent calls yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr>
                    <th className="pb-2">Agent</th>
                    <th className="pb-2 text-right">Calls</th>
                    <th className="pb-2 text-right">Avg Latency</th>
                    <th className="pb-2 text-right">Retries</th>
                    <th className="pb-2 text-right">Failures</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {agentBreakdown.map((b) => (
                    <tr key={b.agent_name}>
                      <td className="py-2 font-mono text-slate-900">{b.agent_name}</td>
                      <td className="py-2 text-right">{b.executions}</td>
                      <td className="py-2 text-right font-mono text-blue-700">{b.avg_latency_ms} ms</td>
                      <td className="py-2 text-right">{b.retries}</td>
                      <td className="py-2 text-right text-rose-600">{b.failures}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">Recent Errors</h2>
          {recentErrors.length === 0 ? (
            <p className="text-xs text-emerald-700">Zero tool or agent failures logged.</p>
          ) : (
            <div className="space-y-2 max-h-56 overflow-y-auto">
              {recentErrors.map((err, i) => (
                <div key={i} className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800">
                  <strong>{err.agent}</strong> ({err.correlation_id}): {err.error}
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Recent Execution Traces</CardTitle>
        </CardHeader>
        {traces.length === 0 ? (
          <div className="p-5">
            <EmptyState
              title="No traces recorded"
              description="Customer chat turns automatically emit structured correlation traces."
              className="border-0 p-4"
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-500">
                <tr>
                  <th className="py-2.5 px-5">Correlation ID</th>
                  <th className="py-2.5 px-3">Intent</th>
                  <th className="py-2.5 px-3">Agent(s)</th>
                  <th className="py-2.5 px-3">Status</th>
                  <th className="py-2.5 px-3">Model</th>
                  <th className="py-2.5 px-3 text-right">Duration</th>
                  <th className="py-2.5 px-5 text-right">Tokens</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {traces.map((t) => (
                  <tr
                    key={t.id}
                    onClick={() => setSelectedTrace(t)}
                    className="hover:bg-slate-50 cursor-pointer"
                  >
                    <td className="py-2.5 px-5 font-mono text-blue-700">{t.correlation_id}</td>
                    <td className="py-2.5 px-3">{t.primary_intent}</td>
                    <td className="py-2.5 px-3 font-mono">{t.active_agent}</td>
                    <td className="py-2.5 px-3">
                      <Badge variant={statusBadge(t.status)}>{t.status}</Badge>
                    </td>
                    <td className="py-2.5 px-3 font-mono text-slate-500">{t.model_name}</td>
                    <td className="py-2.5 px-3 text-right font-mono">{t.total_duration_ms} ms</td>
                    <td className="py-2.5 px-5 text-right font-mono">{t.total_tokens}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {selectedTrace && (
        <Card className="p-5 space-y-3">
          <div className="flex justify-between items-center">
            <h3 className="text-sm font-semibold text-slate-900">
              Trace Drilldown: <span className="font-mono">{selectedTrace.correlation_id}</span>
            </h3>
            <Button size="sm" variant="ghost" onClick={() => setSelectedTrace(null)}>
              Close
            </Button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 space-y-1.5">
              <strong className="text-slate-900 block">Execution Sequence</strong>
              {selectedTrace.agent_sequence.map((s, idx) => (
                <div key={idx} className="flex justify-between">
                  <span className="font-mono">{s.agent_name}</span>
                  <span className="text-slate-500">{s.status} • {s.duration_ms} ms</span>
                </div>
              ))}
            </div>
            <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 space-y-1.5">
              <strong className="text-slate-900 block">Handoffs</strong>
              {selectedTrace.handoffs.map((h, idx) => (
                <div key={idx}>
                  <span className="font-mono text-indigo-950">{h.source_agent}</span> -&gt;{" "}
                  <span className="font-mono text-blue-700">{h.target_agent}</span>
                  <p className="text-slate-500">{h.reason}</p>
                </div>
              ))}
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
