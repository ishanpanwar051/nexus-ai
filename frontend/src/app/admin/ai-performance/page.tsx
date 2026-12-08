"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  BarChart3,
  Bot,
  ChevronDown,
  ChevronUp,
  Clock,
  MessageSquare,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Star,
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
  LoadingSkeleton,
  SimpleBarChart,
} from "@/components/ui";
import { useToast } from "@/components/ui/Toast";

export default function AIPerformancePage() {
  const { showToast } = useToast();
  const [overview, setOverview] = useState<any>(null);
  const [ragReport, setRagReport] = useState<any>(null);
  const [agentReport, setAgentReport] = useState<any>(null);
  const [tracesData, setTracesData] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);

  const [loading, setLoading] = useState(true);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [runningRag, setRunningRag] = useState(false);
  const [runningAgents, setRunningAgents] = useState(false);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [ovRes, traceRes, histRes] = await Promise.all([
        api.getAnalyticsOverview(),
        api.getExecutionTraces(undefined, 25),
        api.listEvaluationHistory(),
      ]);
      if (ovRes.data) {
        setOverview(ovRes.data);
        setRagReport(ovRes.data.rag_evaluation || null);
        setAgentReport(ovRes.data.agent_evaluation || null);
      }
      if (traceRes.data) setTracesData(traceRes.data);
      if (histRes.data) setHistory(histRes.data);
    } catch {
      showToast("Sign in as store owner to inspect AI performance metrics.", "info");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleRunRag = async () => {
    setRunningRag(true);
    try {
      const res = await api.runRagEvaluation(3);
      if (res.data) setRagReport(res.data);
      const h = await api.listEvaluationHistory();
      setHistory(h.data || []);
      showToast("Retrieval & grounding benchmark completed.", "success");
    } catch (err: any) {
      showToast(err?.message || "Failed to execute retrieval benchmark.", "error");
    } finally {
      setRunningRag(false);
    }
  };

  const handleRunAgents = async () => {
    setRunningAgents(true);
    try {
      const res = await api.runAgentEvaluation();
      if (res.data) setAgentReport(res.data);
      const h = await api.listEvaluationHistory();
      setHistory(h.data || []);
      showToast("Per-agent evaluation benchmark completed.", "success");
    } catch (err: any) {
      showToast(err?.message || "Failed to execute agent evaluation.", "error");
    } finally {
      setRunningAgents(false);
    }
  };

  const fmtPct = (v: number | null | undefined) =>
    v !== null && v !== undefined ? `${(Number(v) * 100).toFixed(1)}%` : "—";

  const modes = ragReport?.mode_comparison || {};
  const modeRows = [
    { key: "dense_only", label: "Dense Vector Only" },
    { key: "bm25_only", label: "Keyword Match Only (BM25)" },
    { key: "hybrid", label: "Hybrid RRF (Dense + Keyword)" },
    { key: "hybrid_rerank", label: "Hybrid RRF + Reranking" },
  ];

  const traceSummary = tracesData?.summary;
  const totalExec = traceSummary?.total_executions ?? 0;
  const failureRate =
    totalExec > 0 ? ((traceSummary.failed_executions / totalExec) * 100).toFixed(1) : "0.0";

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">AI Performance</h1>
          <p className="text-sm text-slate-600 mt-1">
            Track how effectively Aria resolves customer questions, customer ratings, and response speed.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <Button variant="outline" size="sm" onClick={loadAll} loading={loading}>
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </Button>
          <Button
            variant={showAdvanced ? "primary" : "secondary"}
            size="sm"
            onClick={() => setShowAdvanced((v) => !v)}
          >
            {showAdvanced ? (
              <>
                <ChevronUp className="w-4 h-4" /> Hide Advanced Analytics
              </>
            ) : (
              <>
                <ChevronDown className="w-4 h-4" /> Advanced Analytics
              </>
            )}
          </Button>
        </div>
      </div>

      {/* DEFAULT VIEW: Clear Business KPIs for Ordinary Merchants */}
      {loading && !overview ? (
        <LoadingSkeleton rows={3} />
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <Card className="p-4">
              <div className="flex items-center justify-between text-xs text-slate-500 font-medium">
                <span>AI Conversations Handled</span>
                <MessageSquare className="w-4 h-4 text-blue-600" />
              </div>
              <p className="text-2xl font-bold text-slate-900 mt-2 tabular-nums">
                {overview?.total_conversations ?? 0}
              </p>
              <p className="text-[11px] text-slate-500 mt-1">Total sessions assisted by Aria</p>
            </Card>

            <Card className="p-4">
              <div className="flex items-center justify-between text-xs text-slate-500 font-medium">
                <span>Resolution Rate</span>
                <ShieldCheck className="w-4 h-4 text-emerald-600" />
              </div>
              <p className="text-2xl font-bold text-slate-900 mt-2 tabular-nums">
                {overview?.resolution_rate_percent ?? 0}%
              </p>
              <p className="text-[11px] text-slate-500 mt-1">Completed without escalation</p>
            </Card>

            <Card className="p-4">
              <div className="flex items-center justify-between text-xs text-slate-500 font-medium">
                <span>Escalation Rate</span>
                <Sparkles className="w-4 h-4 text-amber-600" />
              </div>
              <p className="text-2xl font-bold text-slate-900 mt-2 tabular-nums">
                {overview?.escalation_rate_percent ?? 0}%
              </p>
              <p className="text-[11px] text-slate-500 mt-1">Handed off to human support</p>
            </Card>

            <Card className="p-4">
              <div className="flex items-center justify-between text-xs text-slate-500 font-medium">
                <span>Customer Satisfaction</span>
                <Star className="w-4 h-4 text-amber-500" />
              </div>
              <p className="text-2xl font-bold text-slate-900 mt-2 tabular-nums">
                {overview?.average_csat !== null && overview?.average_csat !== undefined
                  ? `${overview.average_csat} / 5`
                  : "—"}
              </p>
              <p className="text-[11px] text-slate-500 mt-1">Average 1–5 star rating</p>
            </Card>

            <Card className="p-4">
              <div className="flex items-center justify-between text-xs text-slate-500 font-medium">
                <span>Average Response Time</span>
                <Clock className="w-4 h-4 text-indigo-800" />
              </div>
              <p className="text-2xl font-bold text-slate-900 mt-2 tabular-nums">
                {overview?.average_latency_ms
                  ? `${(overview.average_latency_ms / 1000).toFixed(2)}s`
                  : "—"}
              </p>
              <p className="text-[11px] text-slate-500 mt-1">Measured Aria reply speed</p>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Support Outcomes</CardTitle>
                  <CardDescription>Resolved vs. escalated customer interactions</CardDescription>
                </div>
              </CardHeader>
              <CardContent>
                <SimpleBarChart
                  barColor="#1e1b4b"
                  data={
                    overview && overview.total_conversations > 0
                      ? [
                          { label: "Resolved by Aria", value: overview.resolved_conversations ?? 0 },
                          { label: "Escalated to Team", value: overview.escalated_conversations ?? 0 },
                          { label: "Open Tickets", value: overview.open_tickets ?? 0 },
                        ]
                      : []
                  }
                  emptyLabel="No live customer sessions yet. Outcome distribution appears after customer chats."
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Helpful Actions</CardTitle>
                  <CardDescription>Improve Aria&apos;s resolution accuracy across your store</CardDescription>
                </div>
              </CardHeader>
              <CardContent className="space-y-3 text-xs text-slate-600">
                <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200/80 flex items-center justify-between gap-3">
                  <span>Upload store shipping &amp; return guides to increase instant answers.</span>
                  <Link href="/admin/knowledge" className="font-semibold text-blue-600 hover:underline shrink-0">
                    Knowledge Base →
                  </Link>
                </div>
                <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200/80 flex items-center justify-between gap-3">
                  <span>Review escalated tickets or approve pending refund requests.</span>
                  <Link href="/admin/approvals" className="font-semibold text-blue-600 hover:underline shrink-0">
                    HITL Approvals →
                  </Link>
                </div>
              </CardContent>
            </Card>
          </div>
        </>
      )}

      {/* ADVANCED VIEW: For Technical Administrators */}
      {showAdvanced && (
        <div className="pt-4 border-t border-slate-200 space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <Badge variant="indigo">Advanced Analytics • Administrator View</Badge>
              <h2 className="text-lg font-bold text-slate-900 mt-1.5">
                Retrieval Benchmarks, Agent Evaluations &amp; Token Telemetry
              </h2>
            </div>

            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="outline" onClick={handleRunRag} loading={runningRag}>
                <BarChart3 className="w-3.5 h-3.5" /> Run RAG Evaluation
              </Button>
              <Button size="sm" onClick={handleRunAgents} loading={runningAgents}>
                <Bot className="w-3.5 h-3.5" /> Run Agent Suite
              </Button>
            </div>
          </div>

          {/* Telemetry & Cost Summary */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="p-4">
              <span className="text-xs text-slate-500">Traced Executions</span>
              <p className="text-xl font-bold text-slate-900 mt-1 tabular-nums">{totalExec}</p>
            </Card>
            <Card className="p-4">
              <span className="text-xs text-slate-500">Token Consumption</span>
              <p className="text-xl font-bold text-slate-900 mt-1 tabular-nums">
                {(traceSummary?.total_tokens ?? 0).toLocaleString()}
              </p>
            </Card>
            <Card className="p-4">
              <span className="text-xs text-slate-500">Estimated API Cost</span>
              <p className="text-xl font-bold text-slate-900 mt-1 tabular-nums">
                ${Number(traceSummary?.estimated_cost_usd ?? 0).toFixed(4)}
              </p>
            </Card>
            <Card className="p-4">
              <span className="text-xs text-slate-500">Failure Rate</span>
              <p className="text-xl font-bold text-slate-900 mt-1 tabular-nums">{failureRate}%</p>
            </Card>
          </div>

          {/* 4-Mode RAG Retrieval Comparison */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle>4-Mode Retrieval Quality Comparison</CardTitle>
                <CardDescription>
                  Measured from executed benchmark runs (Recall@K, Precision@K, MRR, NDCG@K, Faithfulness)
                </CardDescription>
              </div>
              <Link
                href="/admin/rag-analytics"
                className="text-xs font-medium text-blue-600 hover:underline"
              >
                Full Benchmark View →
              </Link>
            </CardHeader>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-medium">
                  <tr>
                    <th className="py-2.5 px-5">Pipeline Mode</th>
                    <th className="py-2.5 px-3 text-right">Recall@K</th>
                    <th className="py-2.5 px-3 text-right">Precision@K</th>
                    <th className="py-2.5 px-3 text-right">MRR</th>
                    <th className="py-2.5 px-3 text-right">NDCG@K</th>
                    <th className="py-2.5 px-3 text-right">Faithfulness</th>
                    <th className="py-2.5 px-5 text-right">Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {modeRows.map((row) => {
                    const m = modes[row.key];
                    return (
                      <tr key={row.key}>
                        <td className="py-3 px-5 font-medium text-slate-900">{row.label}</td>
                        <td className="py-3 px-3 text-right font-mono text-emerald-700">{fmtPct(m?.recall_at_k)}</td>
                        <td className="py-3 px-3 text-right font-mono text-blue-700">{fmtPct(m?.precision_at_k)}</td>
                        <td className="py-3 px-3 text-right font-mono text-slate-800">
                          {m?.mrr !== undefined ? Number(m.mrr).toFixed(3) : "—"}
                        </td>
                        <td className="py-3 px-3 text-right font-mono text-indigo-800">
                          {m?.ndcg_at_k !== undefined ? Number(m.ndcg_at_k).toFixed(3) : "—"}
                        </td>
                        <td className="py-3 px-3 text-right font-mono text-slate-700">{fmtPct(m?.faithfulness)}</td>
                        <td className="py-3 px-5 text-right font-mono text-slate-500">
                          {m?.avg_latency_ms !== undefined ? `${m.avg_latency_ms} ms` : "—"}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Card>

          {/* Per-Agent Benchmark + Live Node Latencies */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Per-Agent Evaluation Scores</CardTitle>
                  <CardDescription>Real benchmark suite across specialized agents</CardDescription>
                </div>
              </CardHeader>
              <CardContent className="text-xs space-y-2.5">
                {agentReport ? (
                  <>
                    <div className="flex justify-between py-1.5 border-b border-slate-100">
                      <span className="text-slate-600">Supervisor Routing &amp; Multi-Intent</span>
                      <span className="font-mono font-semibold text-slate-900">
                        {fmtPct(agentReport.supervisor_agent?.intent_classification_accuracy)} /{" "}
                        {fmtPct(agentReport.supervisor_agent?.multi_intent_detection_accuracy)}
                      </span>
                    </div>
                    <div className="flex justify-between py-1.5 border-b border-slate-100">
                      <span className="text-slate-600">Order Verification &amp; Disclosure Defense</span>
                      <span className="font-mono font-semibold text-emerald-700">
                        {fmtPct(agentReport.order_agent?.order_lookup_success_rate)} /{" "}
                        {fmtPct(agentReport.order_agent?.unauthorized_disclosure_blocked_rate)}
                      </span>
                    </div>
                    <div className="flex justify-between py-1.5 border-b border-slate-100">
                      <span className="text-slate-600">Product Catalog &amp; Variant Accuracy</span>
                      <span className="font-mono font-semibold text-slate-900">
                        {fmtPct(agentReport.product_agent?.variant_accuracy)}
                      </span>
                    </div>
                    <div className="flex justify-between py-1.5 border-b border-slate-100">
                      <span className="text-slate-600">Security Detection / False Positives</span>
                      <span className="font-mono font-semibold text-slate-900">
                        {fmtPct(agentReport.security_agent?.prompt_injection_detection_rate)} /{" "}
                        {fmtPct(agentReport.security_agent?.false_positive_rate)}
                      </span>
                    </div>
                    <div className="flex justify-between py-1.5">
                      <span className="text-slate-600">Overall Completion Rate</span>
                      <span className="font-mono font-semibold text-indigo-950">
                        {fmtPct(agentReport.overall_system?.task_completion_rate)}
                      </span>
                    </div>
                  </>
                ) : (
                  <p className="text-slate-500">
                    No agent suite evaluation recorded yet. Click &quot;Run Agent Suite&quot; to compute live metrics.
                  </p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Live Agent Node Traces</CardTitle>
                  <CardDescription>Average execution speed per specialist</CardDescription>
                </div>
                <Link
                  href="/admin/agent-monitoring"
                  className="text-xs font-medium text-blue-600 hover:underline inline-flex items-center gap-1"
                >
                  <Activity className="w-3.5 h-3.5" /> Trace Inspector →
                </Link>
              </CardHeader>
              <CardContent>
                <SimpleBarChart
                  barColor="#2563eb"
                  valueSuffix=" ms"
                  data={(tracesData?.agent_breakdown || []).slice(0, 6).map((a: any) => ({
                    label: a.agent_name,
                    value: Math.round(a.avg_latency_ms || 0),
                  }))}
                  emptyLabel="No live traced executions recorded yet."
                />
              </CardContent>
            </Card>
          </div>

          {history.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Persisted Benchmark History ({history.length})</CardTitle>
              </CardHeader>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="py-2.5 px-5">Run Type</th>
                      <th className="py-2.5 px-4">Date</th>
                      <th className="py-2.5 px-4 text-right">Runtime</th>
                      <th className="py-2.5 px-5 text-right">Summary</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {history.slice(0, 8).map((run) => (
                      <tr key={run.id}>
                        <td className="py-2.5 px-5 font-mono text-indigo-950">{run.run_type}</td>
                        <td className="py-2.5 px-4 text-slate-500">
                          {run.created_at ? new Date(run.created_at).toLocaleString() : "—"}
                        </td>
                        <td className="py-2.5 px-4 text-right font-mono">{run.duration_ms} ms</td>
                        <td className="py-2.5 px-5 text-right font-mono text-slate-700">
                          {run.run_type === "rag_comparison"
                            ? `Recall ${fmtPct(run.metrics?.recall_at_k)} • MRR ${Number(run.metrics?.mrr || 0).toFixed(3)}`
                            : `Completion ${fmtPct(run.metrics?.overall_system?.task_completion_rate)}`}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
