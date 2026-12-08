# Nexus AI — Enterprise UI/UX Redesign Plan

**Design System Direction:** Light-first, restrained enterprise SaaS (inspired by Shopify Polaris, Linear, Intercom, and Stripe)  
**Brand / Persona:** Velocita Bikes · Aria AI Assistant (`Nexus AI` platform)  
**Target Viewports:** Desktop (`1440px`), Laptop (`1280px`), Tablet (`768px`), Mobile (`390px`)

---

## 1. Visual Identity & Design Tokens

| Token | Value | Usage |
| --- | --- | --- |
| Primary Accent | Deep Indigo `#1E1B4B` / `#3730A3` (Navy `#0F172A`) | Primary actions, active sidebar pill, brand chrome |
| Secondary Accent | Soft Blue `#2563EB` / `#EFF6FF` | Links, focus rings, subtle info tags |
| App Canvas | Very Light Gray `#F8FAFC` | Dashboard and chat viewport canvas |
| Card Surface | Pure White `#FFFFFF` | Cards, tables, chat bubbles, modals |
| Subtle Border | Slate `#E2E8F0` / `#CBD5E1` | Card dividers, inputs, table rows |
| Primary Text | Dark Slate `#0F172A` (Secondary `#475569`, Muted `#64748B`) | Body copy, headings, metadata |
| Status Colors | Emerald `#059669` / `#ECFDF5`, Amber `#D97706` / `#FFFBEB`, Rose `#DC2626` / `#FEF2F2` | Success, warnings, errors |
| Font Family | `Inter` (`next/font/google`), system sans fallback | Clean geometric UI typography + `tabular-nums` |

---

## 2. Reusable Design System (`frontend/src/components/ui/`)

Create accessible, consistent, typed primitives without unnecessary clutter:
- `Button` (variants: `primary`, `secondary`, `outline`, `ghost`, `danger`, sizes `sm`/`md`/`lg`, loading spinner)
- `Input` / `Textarea` (label, hint, accessible error state, icon slot)
- `Select`
- `Card` / `CardHeader` / `CardTitle` / `CardDescription`
- `Badge` (semantic variants: `neutral`, `primary`, `success`, `warning`, `danger`, `info`)
- `Modal` / `ConfirmDialog` (Escape key, focus container, backdrop dismiss)
- `Dropdown`
- `Table` / `Pagination`
- `ToastProvider` (`useToast`)
- `EmptyState` / `LoadingSkeleton` / `Tooltip`
- `MarkdownContent` updated for crisp light-mode contrast (`#0F172A` prose, subtle bordered code/quote blocks)

---

## 3. Role-Based Visibility Architecture

**"Simple for customers, actionable for support agents, powerful for administrators."**

1. **Customer (`/chat`, `/demo.html`, `/widget.js`):**
   - Velocita Bikes logo + Aria AI Assistant + `"Online"` indicator + Help popover.
   - Welcome headline: *"Hi! I'm Aria, your Velocita Bikes assistant. How can I help you today?"*
   - 4 suggested starter actions: **Track My Order**, **Product Information**, **Shipping & Delivery**, **Returns & Refunds**.
   - Crisp light chat bubbles, product cards (image, title, price, variant availability badge, storefront action), **order status + tracking + 4-stage visual progress bar**, compact expandable `"Sources"` citations, inline error recovery + **Retry**, `"Was this helpful?"` 1–5 rating widget.
   - **Zero** exposure of internal agent names, confidence scores, token counts, latencies, internal IDs, or developer diagnostics.
2. **Support Agent (`support_agent` role):**
   - Sees operational inbox & customer fulfillment views: **Overview**, **Conversations**, **Products**, **Orders**, **Support Tickets**.
   - Hidden: Admin-only **AI Performance (Advanced)**, **Security**, **Settings**, **Knowledge Base upload**, **HITL Approve/Reject** controls.
3. **Store Owner / Admin (`store_owner`, `platform_admin`):**
   - Full sidebar navigation: **Overview**, **Conversations**, **Knowledge Base**, **Products**, **Orders**, **Support Tickets**, **AI Performance** (with progressive `"Advanced Analytics"` disclosure + linkable HITL Approvals & Agent Traces), **Security**, **Settings**, plus **Onboarding** (`/onboarding`).

---

## 4. Page-by-Page Redesign Inventory

| Route | Key Changes | Backend Endpoint Notes |
| --- | --- | --- |
| `/` (`page.tsx`) | Clean light SaaS landing page with concise value props, product showcase, direct CTAs (`/chat`, `/demo.html`, `/login`, `/onboarding`) | N/A |
| `/login`, `/register` | Crisp light-card centered auth layouts with validation, demo credentials helper, and post-register launch into `/onboarding` | `/auth/login`, `/tenants` |
| `/onboarding` | New 7-step setup wizard: Create account -> Store details -> Shopify / Demo mode -> Upload docs -> Configure Aria -> Test Aria -> Complete | `/tenants`, `/tenants/current`, `/shopify/*`, `/knowledge/*`, `/conversations/*` |
| `/chat` | Light Intercom-inspired customer chat, zero internal telemetry, 4 suggested starters, order progress tracker, product cards, compact citations, `"Was this helpful?"` 1-5 CSAT, mobile full-width sticky composer | `/conversations/*` |
| `/admin/layout.tsx` | Light responsive app shell with collapsible mobile drawer sidebar (`390px`–`1440px`), role-filtered nav, top header (store name, Shopify connection pill, notifications popover, profile dropdown) | `/auth/me`, `/tenants/current`, `/shopify/status` |
| `/admin/overview` | Business KPI cards (`Total Conversations`, `Resolved Conversations`, `Pending Tickets`, `Customer Satisfaction`, `Average Response Time`), clean SVG charts (conversations, resolution trend, CSAT, volume), Recent Activity list | `/analytics/overview`, `/conversations`, `/tickets` |
| `/admin/conversations` | 3-column responsive Support Inbox (`Left`: searchable filtered conversation queue All/Open/Pending/Resolved/Escalated; `Center`: transcript + ticket Resolve/Escalate/Assign controls; `Right`: customer & order summary + staff notes). Clear badge explaining `agent-reply` endpoint isn't exposed if attempting direct reply | `/conversations/*`, `/tickets`, `/shopify/orders/verify` |
| `/admin/knowledge` | Simple `"Knowledge Base"` upload (`PDF`, `DOCX`, `TXT`, `CSV`, `HTML`, `Markdown`), search, status filter (`Ready` / `Processing` / `Failed`), delete confirm modal, re-upload, chunk preview modal, collapsible `"Advanced Settings"` | `/knowledge/*` (Raw document text preview noted as chunk-search preview since raw file download endpoint isn't exposed) |
| `/admin/products`, `/admin/orders` | Clean Polaris-like tables & detail drawers removing `FALLBACK_PRODUCTS`, never exposing raw Shopify JSON dumps | `/shopify/products`, `/shopify/orders/verify` |
| `/admin/tickets` | Actionable triage queue with status/priority filters, assignee, internal staff notes, Resolve/Escalate controls | `/tickets`, `/tickets/{id}` |
| `/admin/ai-performance` (+ preserved `/rag-analytics`, `/agent-monitoring`, `/approvals`) | Progressive 2-tier layout: Default merchant KPIs + readable SVG charts; expandable **Advanced Analytics** (`Agent performance`, `4-mode RAG retrieval`, `Faithfulness`, `Evaluations`, `Tokens & Cost`, `Traces`, `Failure rate`) | `/analytics/*`, `/approvals/*` |
| `/admin/security` | Authorized admin-only readable threat events (`Suspicious requests`, `Blocked malicious inputs`, etc.), prompt sandbox tester, zero raw secrets | `/security/events`, `/security/scan` |
| `/admin/settings` | Tabbed sections: Store Profile, Shopify Connection (status, sync info, reconnect), AI Assistant Settings, Support Preferences, Team Members, Notifications, Security | `/tenants/current`, `/shopify/*`, `/auth/me` (Multi-user invite UI documents missing `/tenants/users` endpoint honestly) |

---

## 5. Missing Backend Endpoints Documented (No Fake Features Invented)

1. `POST /api/v1/conversations/{id}/agent-reply` — Direct human-agent message injection into customer thread is not exposed yet (current endpoint routes `/messages` through Aria). Support Inbox provides ticket **Assign**, **Resolve**, **Escalate**, and **Internal Notes** (`PATCH /tickets/{id}`), and clearly indicates direct chat reply awaits that backend route.
2. `GET /api/v1/knowledge/documents/{id}/content` — Document preview displays real indexed metadata (`chunk_count`, status, dates) + real matching snippets via `GET /knowledge/search?q=...` rather than fabricating unstored raw file contents.
3. `GET/POST /api/v1/tenants/users` — Team Members tab in Settings renders the live signed-in owner/agent from `GET /auth/me` and clearly documents that team invitation management requires a backend user-management endpoint.
