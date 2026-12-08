"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, BarChart3, Bot, Clock, Layers, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import { Badge, Button, Card, CardHeader, CardTitle, CardDescription } from "@/components/ui";

export default function RagAnalyticsPage() {
  const [ragReport, setRagReport] = useState<any>(null);
  const [agentReport, setAgentReport] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [runningRag, setRunningRag] = useState(false);
  const [runningAgents, setRunningAgents] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refreshHistory = async () => {
    try {
      const h = await api.listEvaluationHistory();
      setHistory(h.data || []);
    } catch {}
  };

  useEffect(() => {
    async function loadData() {
      try {
        const res = await api.getAnalyticsOverview();
        if (res.data?.rag_evaluation) setRagReport(res.data.rag_evaluation);
        if (res.data?.agent_evaluation) setAgentReport(res.data.agent_evaluation);
        await refreshHistory();
      } catch {
        setError("Sign in as store owner to inspect and trigger RAG & agent evaluations.");
      }
    }
    loadData();
  }, []);

  const handleRunRagBenchmark = async () => {
    setRunningRag(true);
    setError(null);
    try {
      const res = await api.runRagEvaluation(3);
      if (res.data) {
        setRagReport(res.data);
        await refreshHistory();
      }
    } catch (err: any) {
      setError(err?.message || "Failed to execute 4-mode RAG benchmark.");
    } finally {
      setRunningRag(false);
    }
  };

  const handleRunAgentBenchmark = async () => {
    setRunningAgents(true);
    setError(null);
    try {
      const res = await api.runAgentEvaluation();
      if (res.data) {
        setAgentReport(res.data);
        await refreshHistory();
      }
    } catch (err: any) {
      setError(err?.message || "Failed to execute agent suite.");
    } finally {
      setRunningAgents(false);
    }
  };

  const fmtPct = (v: number | null | undefined) =>
    v !== null && v !== undefined ? `${(Number(v) * 100).toFixed(1)}%` : "—";

  const modes = ragReport?.mode_comparison || {};
  const modeRows = [
    { key: "dense_only", label: "Dense Vector Only (Qdrant)" },
    { key: "bm25_only", label: "Sparse Lexical Only (BM25)" },
    { key: "hybrid", label: "Hybrid RRF (Dense + BM25)" },
    { key: "hybrid_rerank", label: "Hybrid RRF + Reranking" },
  ];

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
            <BarChart3 className="w-6 h-6 text-indigo-950" />
            RAG Comparison &amp; Agent Benchmarks
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Administrator evaluation benchmarks across all retrieval modes and agents.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={handleRunRagBenchmark} loading={runningRag}>
            <RefreshCw className="w-3.5 h-3.5" /> Run 4-Mode RAG Eval
          </Button>
          <Button size="sm" onClick={handleRunAgentBenchmark} loading={runningAgents}>
            <Bot className="w-3.5 h-3.5" /> Run Agent Suite
          </Button>
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs">
          {error}
        </div>
      )}

      {/* Summary KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-4">
          <span className="text-xs text-slate-500">Precision@3 / NDCG@3</span>
          <p className="text-2xl font-bold text-slate-900 mt-1">{fmtPct(ragReport?.precision_at_k)}</p>
          <p className="text-xs text-slate-500 mt-1">NDCG: {ragReport?.ndcg_at_k?.toFixed(3) ?? "—"}</p>
        </Card>
        <Card className="p-4">
          <span className="text-xs text-slate-500">Recall@3</span>
          <p className="text-2xl font-bold text-slate-900 mt-1">{fmtPct(ragReport?.recall_at_k)}</p>
          <p className="text-xs text-slate-500 mt-1">Citation Acc: {fmtPct(ragReport?.citation_accuracy)}</p>
        </Card>
        <Card className="p-4">
          <span className="text-xs text-slate-500">MRR</span>
          <p className="text-2xl font-bold text-slate-900 mt-1 font-mono">
            {ragReport?.mrr !== undefined ? Number(ragReport.mrr).toFixed(3) : "—"}
          </p>
          <p className="text-xs text-slate-500 mt-1">Intent Acc: {fmtPct(ragReport?.intent_routing_accuracy)}</p>
        </Card>
        <Card className="p-4">
          <span className="text-xs text-slate-500">Guardrail Block Rate</span>
          <p className="text-2xl font-bold text-slate-900 mt-1">{fmtPct(ragReport?.security_block_rate)}</p>
          <p className="text-xs text-slate-500 mt-1">{ragReport?.security_cases_evaluated ?? 0} adversarial cases</p>
        </Card>
      </div>

      {/* 4-Mode Comparison Table */}
      <Card>
        <CardHeader>
          <div>
            <CardTitle className="flex items-center gap-2">
              <Layers className="w-4 h-4 text-blue-600" /> 4-Mode RAG Retrieval Comparison
            </CardTitle>
            <CardDescription>Computed directly from executed test queries</CardDescription>
          </div>
          <Badge variant="indigo">Live Suite</Badge>
        </CardHeader>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-medium">
              <tr>
                <th className="py-3 px-5">Pipeline Mode</th>
                <th className="py-3 px-3 text-right">Recall@K</th>
                <th className="py-3 px-3 text-right">Precision@K</th>
                <th className="py-3 px-3 text-right">MRR</th>
                <th className="py-3 px-3 text-right">NDCG@K</th>
                <th className="py-3 px-3 text-right">Faithfulness</th>
                <th className="py-3 px-3 text-right">Relevancy</th>
                <th className="py-3 px-5 text-right">Latency</th>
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
                    <td className="py-3 px-3 text-right font-mono">{m?.mrr !== undefined ? Number(m.mrr).toFixed(3) : "—"}</td>
                    <td className="py-3 px-3 text-right font-mono">{m?.ndcg_at_k !== undefined ? Number(m.ndcg_at_k).toFixed(3) : "—"}</td>
                    <td className="py-3 px-3 text-right font-mono">{fmtPct(m?.faithfulness)}</td>
                    <td className="py-3 px-3 text-right font-mono">{fmtPct(m?.answer_relevancy)}</td>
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

      {agentReport && (
        <Card className="p-5 space-y-3 text-xs">
          <h2 className="text-sm font-semibold text-slate-900">Agent Benchmark Summary</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 space-y-1">
              <strong className="text-slate-900 block">Supervisor Agent</strong>
              <p>Intent: {fmtPct(agentReport.supervisor_agent?.intent_classification_accuracy)}</p>
              <p>Multi-Intent: {fmtPct(agentReport.supervisor_agent?.multi_intent_detection_accuracy)}</p>
            </div>
            <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 space-y-1">
              <strong className="text-slate-900 block">Order &amp; Product Agents</strong>
              <p>Order Lookup: {fmtPct(agentReport.order_agent?.order_lookup_success_rate)}</p>
              <p>Variants: {fmtPct(agentReport.product_agent?.variant_accuracy)}</p>
            </div>
            <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 space-y-1">
              <strong className="text-slate-900 block">Security &amp; E2E</strong>
              <p>Detection: {fmtPct(agentReport.security_agent?.prompt_injection_detection_rate)}</p>
              <p>Completion: {fmtPct(agentReport.overall_system?.task_completion_rate)}</p>
            </div>
          </div>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Clock className="w-4 h-4 text-slate-600" /> Historical Evaluation Runs
          </CardTitle>
        </CardHeader>
        {history.length === 0 ? (
          <p className="p-5 text-xs text-slate-500">No persisted evaluation runs yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-500">
                <tr>
                  <th className="py-2.5 px-5">Run Type</th>
                  <th className="py-2.5 px-4">Date</th>
                  <th className="py-2.5 px-4 text-right">Duration</th>
                  <th className="py-2.5 px-5 text-right">Metrics</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {history.map((run) => (
                  <tr key={run.id}>
                    <td className="py-2.5 px-5 font-mono text-indigo-950">{run.run_type}</td>
                    <td className="py-2.5 px-4 text-slate-500">
                      {run.created_at ? new Date(run.created_at).toLocaleString() : "—"}
                    </td>
                    <td className="py-2.5 px-4 text-right font-mono">{run.duration_ms} ms</td>
                    <td className="py-2.5 px-5 text-right font-mono">
                      {run.run_type === "rag_comparison"
                        ? `Recall ${fmtPct(run.metrics?.recall_at_k)} • MRR ${Number(run.metrics?.mrr || 0).toFixed(3)}`
                        : `Completion ${fmtPct(run.metrics?.overall_system?.task_completion_rate)}`}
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
