import Link from "next/link";
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  ExternalLink,
  Layers,
  MessageSquare,
  PackageCheck,
  ShieldCheck,
  Store,
  Users,
} from "lucide-react";

export default function HomePage() {
  return (
    <div className="min-h-screen bg-[#F8FAFC] text-slate-900 flex flex-col">
      {/* Top Navbar */}
      <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur-sm">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-indigo-950 text-white flex items-center justify-center font-bold text-sm shadow-card">
              N
            </div>
            <div className="leading-tight">
              <span className="font-semibold text-base tracking-tight text-slate-900 block">
                Nexus AI
              </span>
              <span className="text-[11px] text-slate-500 block">
                Shopify Customer Support
              </span>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-6 text-sm text-slate-600">
            <Link href="/chat" className="hover:text-slate-900 transition-colors">
              Customer Chat
            </Link>
            <a
              href="/demo.html"
              target="_blank"
              rel="noreferrer"
              className="hover:text-slate-900 transition-colors inline-flex items-center gap-1"
            >
              Velocita Bikes Demo
              <ExternalLink className="w-3.5 h-3.5 text-slate-400" />
            </a>
            <Link href="/onboarding" className="hover:text-slate-900 transition-colors">
              Setup Guide
            </Link>
          </nav>

          <div className="flex items-center gap-2.5 shrink-0">
            <Link
              href="/login"
              className="px-3.5 py-2 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-100 transition-colors whitespace-nowrap"
            >
              Sign in
            </Link>
            <Link
              href="/admin/overview"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-950 hover:bg-indigo-900 text-white text-sm font-medium shadow-card transition-colors whitespace-nowrap"
            >
              <span>Dashboard</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <main className="flex-1">
        <section className="max-w-5xl mx-auto px-4 sm:px-6 pt-16 pb-12 text-center">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-50 border border-blue-200 text-blue-700 text-xs font-medium mb-6">
            <span>Velocita Bikes Reference Storefront • Aria AI Assistant</span>
          </div>

          <h1 className="text-3xl sm:text-5xl font-bold tracking-tight text-slate-900 max-w-3xl mx-auto leading-[1.15]">
            Customer support built for modern Shopify brands.
          </h1>

          <p className="mt-4 text-base sm:text-lg text-slate-600 max-w-2xl mx-auto leading-relaxed">
            Give shoppers instant order tracking, accurate product answers, and clear policy guidance—while giving your support team clean inbox controls and human-in-the-loop oversight.
          </p>

          <div className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-3">
            <Link
              href="/chat"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-950 hover:bg-indigo-900 text-white text-sm font-medium shadow-card transition-colors"
            >
              <MessageSquare className="w-4 h-4" />
              Try Customer Chat
            </Link>

            <a
              href="/demo.html"
              target="_blank"
              rel="noreferrer"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-white hover:bg-slate-50 text-slate-800 border border-slate-200 text-sm font-medium shadow-card transition-colors"
            >
              <Store className="w-4 h-4 text-blue-600" />
              Open Velocita Storefront
              <ExternalLink className="w-3.5 h-3.5 text-slate-400" />
            </a>

            <Link
              href="/onboarding"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-blue-50 hover:bg-blue-100 text-blue-700 border border-blue-200 text-sm font-medium transition-colors"
            >
              Merchant Setup Wizard
            </Link>
          </div>
        </section>

        {/* Clean SaaS Product Frame */}
        <section className="max-w-5xl mx-auto px-4 sm:px-6 pb-14">
          <div className="bg-white border border-slate-200 rounded-2xl shadow-elevated overflow-hidden">
            <div className="px-5 py-3 bg-slate-50 border-b border-slate-200 flex items-center justify-between text-xs text-slate-500">
              <span className="font-medium text-slate-700">
                Velocita Bikes • Live Storefront Preview
              </span>
              <span className="inline-flex items-center gap-1.5 text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 rounded-full text-[11px] font-medium">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-600" />
                Aria Online
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-slate-200">
              <div className="p-5 flex gap-3.5 items-center">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src="https://images.unsplash.com/photo-1532298229144-0ec0c57515c7?auto=format&fit=crop&w=240&q=80"
                  alt="Apex Carbon Road Bike"
                  className="w-16 h-16 rounded-xl object-cover border border-slate-200 shrink-0"
                />
                <div>
                  <span className="text-[11px] font-medium text-emerald-700">In stock</span>
                  <h2 className="text-sm font-semibold text-slate-900">Apex Carbon Road Bike</h2>
                  <p className="text-xs text-slate-500 mt-0.5">$2,499.00 USD</p>
                </div>
              </div>

              <div className="p-5 flex gap-3.5 items-center">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src="https://images.unsplash.com/photo-1622560480605-d83c853bc5c3?auto=format&fit=crop&w=240&q=80"
                  alt="Nexus Heritage Daypack"
                  className="w-16 h-16 rounded-xl object-cover border border-slate-200 shrink-0"
                />
                <div>
                  <span className="text-[11px] font-medium text-emerald-700">In stock</span>
                  <h2 className="text-sm font-semibold text-slate-900">Nexus Heritage Daypack</h2>
                  <p className="text-xs text-slate-500 mt-0.5">$129.00 USD</p>
                </div>
              </div>

              <div className="p-5 flex gap-3.5 items-center">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src="https://images.unsplash.com/photo-1602608503701-189787cc6ac2?auto=format&fit=crop&w=240&q=80"
                  alt="AeroPro Cycling Helmet"
                  className="w-16 h-16 rounded-xl object-cover border border-slate-200 shrink-0"
                />
                <div>
                  <span className="text-[11px] font-medium text-emerald-700">In stock</span>
                  <h2 className="text-sm font-semibold text-slate-900">AeroPro Helmet</h2>
                  <p className="text-xs text-slate-500 mt-0.5">$189.00 USD</p>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Role-Designed Experience Cards */}
        <section className="max-w-5xl mx-auto px-4 sm:px-6 pb-20">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-card space-y-2.5">
              <div className="w-9 h-9 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
                <MessageSquare className="w-4 h-4" />
              </div>
              <h3 className="text-sm font-semibold text-slate-900">Simple for Customers</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Shoppers track orders safely, explore product variants, and get cited policy answers from Aria without clutter or technical jargon.
              </p>
            </div>

            <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-card space-y-2.5">
              <div className="w-9 h-9 rounded-lg bg-indigo-50 text-indigo-800 flex items-center justify-center">
                <Users className="w-4 h-4" />
              </div>
              <h3 className="text-sm font-semibold text-slate-900">Actionable for Support Agents</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Three-column support inbox pairs conversation transcripts with order status, ticket priority, and internal team notes.
              </p>
            </div>

            <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-card space-y-2.5">
              <div className="w-9 h-9 rounded-lg bg-emerald-50 text-emerald-700 flex items-center justify-center">
                <ShieldCheck className="w-4 h-4" />
              </div>
              <h3 className="text-sm font-semibold text-slate-900">Powerful for Administrators</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Human-in-the-loop refund approvals, Shopify sync controls, knowledge management, and optional deep AI performance audits.
              </p>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
