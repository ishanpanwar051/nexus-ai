import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");

test("Admin pages removed misleading static mock fallback arrays", () => {
  const ticketsSrc = fs.readFileSync(path.join(ROOT, "src/app/admin/tickets/page.tsx"), "utf8");
  const securitySrc = fs.readFileSync(path.join(ROOT, "src/app/admin/security/page.tsx"), "utf8");
  const ordersSrc = fs.readFileSync(path.join(ROOT, "src/app/admin/orders/page.tsx"), "utf8");

  assert.equal(ticketsSrc.includes("FALLBACK_TICKETS"), false);
  assert.equal(securitySrc.includes("FALLBACK_SECURITY_EVENTS"), false);
  assert.equal(ordersSrc.includes("SAMPLE_VERIFIED_ORDERS"), false);
});

test("New enterprise admin monitoring, approvals, and 4-mode RAG pages exist and wire API client", () => {
  const apiSrc = fs.readFileSync(path.join(ROOT, "src/lib/api.ts"), "utf8");
  for (const methodName of [
    "runAgentEvaluation",
    "listEvaluationHistory",
    "getExecutionTraces",
    "listApprovals",
    "approveRequest",
    "rejectRequest",
  ]) {
    assert.ok(apiSrc.includes(methodName), `Missing ApiClient method: ${methodName}`);
  }

  const monitoringSrc = fs.readFileSync(
    path.join(ROOT, "src/app/admin/agent-monitoring/page.tsx"),
    "utf8"
  );
  assert.ok(monitoringSrc.includes("getExecutionTraces"));
  assert.ok(monitoringSrc.includes("Correlation ID"));

  const approvalsSrc = fs.readFileSync(
    path.join(ROOT, "src/app/admin/approvals/page.tsx"),
    "utf8"
  );
  assert.ok(approvalsSrc.includes("approveRequest"));
  assert.ok(approvalsSrc.includes("rejectRequest"));

  const ragSrc = fs.readFileSync(
    path.join(ROOT, "src/app/admin/rag-analytics/page.tsx"),
    "utf8"
  );
  assert.ok(ragSrc.includes("dense_only"));
  assert.ok(ragSrc.includes("bm25_only"));
  assert.ok(ragSrc.includes("hybrid_rerank"));
  assert.ok(ragSrc.includes("runAgentEvaluation"));
});

test("MarkdownContent avoids dangerouslySetInnerHTML XSS vectors", () => {
  const mdSrc = fs.readFileSync(path.join(ROOT, "src/components/MarkdownContent.tsx"), "utf8");
  assert.equal(mdSrc.includes("dangerouslySetInnerHTML"), false);
});

test("Velocita Bikes widget and demo storefront contract remain intact", () => {
  const widgetSrc = fs.readFileSync(path.join(ROOT, "public/widget.js"), "utf8");
  const demoSrc = fs.readFileSync(path.join(ROOT, "public/demo.html"), "utf8");
  assert.ok(widgetSrc.includes("NEXUS_CHAT_READY"));
  assert.ok(demoSrc.includes("Velocita Bikes"));
  assert.ok(demoSrc.includes("Aria"));
});

test("UI/UX redesign contracts: customer chat isolation, design system, onboarding, and two-tier AI performance", () => {
  const productsSrc = fs.readFileSync(path.join(ROOT, "src/app/admin/products/page.tsx"), "utf8");
  assert.equal(productsSrc.includes("FALLBACK_PRODUCTS"), false);
  assert.ok(productsSrc.includes("listProducts"));

  const chatSrc = fs.readFileSync(path.join(ROOT, "src/app/chat/page.tsx"), "utf8");
  assert.equal(chatSrc.includes("AGENT_LABELS"), false);
  assert.equal(chatSrc.includes("latency_ms"), false);
  assert.ok(chatSrc.includes("Track My Order"));
  assert.ok(chatSrc.includes("Was this helpful?"));
  assert.ok(chatSrc.includes("Sources ("));

  const uiIndexSrc = fs.readFileSync(path.join(ROOT, "src/components/ui/index.ts"), "utf8");
  for (const mod of ["./Button", "./Input", "./Card", "./Badge", "./Modal", "./Table", "./EmptyState", "./Toast", "./Dropdown", "./Tooltip", "./SimpleCharts"]) {
    assert.ok(uiIndexSrc.includes(mod), `Missing UI export: ${mod}`);
  }

  assert.ok(fs.existsSync(path.join(ROOT, "src/app/onboarding/page.tsx")));

  const aiPerfSrc = fs.readFileSync(path.join(ROOT, "src/app/admin/ai-performance/page.tsx"), "utf8");
  assert.ok(aiPerfSrc.includes("Advanced Analytics"));
  assert.ok(aiPerfSrc.includes("getAnalyticsOverview"));
  assert.ok(aiPerfSrc.includes("runRagEvaluation"));

  const apiSrc = fs.readFileSync(path.join(ROOT, "src/lib/api.ts"), "utf8");
  assert.ok(apiSrc.includes("getStorefrontConfig"));
  assert.ok(apiSrc.includes("storefront-config"));
  assert.ok(chatSrc.includes("nexus_chat_session_"));
  assert.ok(chatSrc.includes("storeConfig.tenant_name"));
  assert.ok(chatSrc.includes("Return / Replace"));
});
