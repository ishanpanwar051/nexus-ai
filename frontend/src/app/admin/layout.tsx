"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Bell,
  BookOpen,
  ChevronDown,
  ExternalLink,
  LayoutDashboard,
  LifeBuoy,
  LogOut,
  Menu,
  MessageSquare,
  PackageCheck,
  Settings,
  ShieldAlert,
  ShoppingBag,
  Store,
  User as UserIcon,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { Badge, Dropdown } from "@/components/ui";

type RoleType = "store_owner" | "platform_admin" | "support_agent" | "customer";

interface NavItem {
  name: string;
  href: string;
  matchPrefixes?: string[];
  icon: any;
  allowedRoles: RoleType[];
}

const NAVIGATION_ITEMS: NavItem[] = [
  {
    name: "Overview",
    href: "/admin/overview",
    icon: LayoutDashboard,
    allowedRoles: ["store_owner", "platform_admin", "support_agent"],
  },
  {
    name: "Conversations",
    href: "/admin/conversations",
    icon: MessageSquare,
    allowedRoles: ["store_owner", "platform_admin", "support_agent"],
  },
  {
    name: "Knowledge Base",
    href: "/admin/knowledge",
    icon: BookOpen,
    allowedRoles: ["store_owner", "platform_admin"],
  },
  {
    name: "Products",
    href: "/admin/products",
    icon: ShoppingBag,
    allowedRoles: ["store_owner", "platform_admin", "support_agent"],
  },
  {
    name: "Orders",
    href: "/admin/orders",
    icon: PackageCheck,
    allowedRoles: ["store_owner", "platform_admin", "support_agent"],
  },
  {
    name: "Support Tickets",
    href: "/admin/tickets",
    matchPrefixes: ["/admin/tickets", "/admin/approvals"],
    icon: LifeBuoy,
    allowedRoles: ["store_owner", "platform_admin", "support_agent"],
  },
  {
    name: "AI Performance",
    href: "/admin/ai-performance",
    matchPrefixes: ["/admin/ai-performance", "/admin/rag-analytics", "/admin/agent-monitoring"],
    icon: BarChart3,
    allowedRoles: ["store_owner", "platform_admin"],
  },
  {
    name: "Security",
    href: "/admin/security",
    icon: ShieldAlert,
    allowedRoles: ["store_owner", "platform_admin"],
  },
  {
    name: "Settings",
    href: "/admin/settings",
    matchPrefixes: ["/admin/settings", "/admin/agent-config"],
    icon: Settings,
    allowedRoles: ["store_owner", "platform_admin"],
  },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  const [tenantName, setTenantName] = useState("My Store");
  const [userName, setUserName] = useState("Store Member");
  const [userEmail, setUserEmail] = useState("");
  const [userRole, setUserRole] = useState<RoleType>("store_owner");
  const [authState, setAuthState] = useState<"loading" | "authenticated" | "unauthenticated">(
    "loading"
  );
  const [shopifyConnected, setShopifyConnected] = useState<boolean>(false);
  const [openTicketCount, setOpenTicketCount] = useState<number>(0);
  const [pendingApprovalCount, setPendingApprovalCount] = useState<number>(0);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    async function hydrateShell() {
      let currentRole: RoleType = "store_owner";
      try {
        const meRes = await api.getMe();
        if (meRes.data) {
          setUserName(meRes.data.full_name || meRes.data.email || "Member");
          setUserEmail(meRes.data.email || "");
          currentRole = (meRes.data.role as RoleType) || "store_owner";
          setUserRole(currentRole);
          setAuthState("authenticated");
        }
      } catch {
        setAuthState("unauthenticated");
      }

      try {
        const tenantRes = await api.getCurrentTenant();
        if (tenantRes.data?.name) setTenantName(tenantRes.data.name);
      } catch {}

      try {
        const shopRes = await api.getShopifyStatus();
        if (shopRes.data) setShopifyConnected(Boolean(shopRes.data.connected));
      } catch {}

      try {
        const tRes = await api.listTickets("OPEN");
        setOpenTicketCount(tRes.pagination?.total ?? (tRes.data?.length || 0));
      } catch {}

      if (currentRole === "store_owner" || currentRole === "platform_admin") {
        try {
          const appRes = await api.listApprovals("PENDING");
          setPendingApprovalCount(appRes.pagination?.total ?? (appRes.data?.length || 0));
        } catch {}
      }
    }
    hydrateShell();
  }, []);

  if (authState === "authenticated" && userRole === "customer") {
    return (
      <div className="min-h-screen bg-[#F8FAFC] flex items-center justify-center p-4">
        <div className="bg-white border border-slate-200 rounded-2xl p-8 max-w-md w-full text-center shadow-card space-y-4">
          <h1 className="text-lg font-bold text-slate-900">Customer Portal Only</h1>
          <p className="text-sm text-slate-600">
            Your account is signed in with customer permissions. Merchant tools are available only to authorized support staff and administrators.
          </p>
          <Link
            href="/chat"
            className="inline-flex items-center justify-center px-4 py-2 rounded-lg bg-indigo-950 text-white text-sm font-medium"
          >
            Go to Customer Chat
          </Link>
        </div>
      </div>
    );
  }

  const visibleNav = NAVIGATION_ITEMS.filter((item) =>
    authState === "authenticated" ? item.allowedRoles.includes(userRole) : item.allowedRoles.includes("store_owner")
  );

  const isNavActive = (item: NavItem) => {
    if (item.matchPrefixes) {
      return item.matchPrefixes.some((p) => pathname.startsWith(p));
    }
    return pathname === item.href || pathname.startsWith(item.href + "/");
  };

  const totalNotifications = openTicketCount + pendingApprovalCount;

  const sidebarContent = (
    <div className="h-full flex flex-col bg-white border-r border-slate-200">
      {/* Brand */}
      <div className="h-16 px-5 border-b border-slate-100 flex items-center justify-between shrink-0">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="h-8 w-8 rounded-lg bg-indigo-950 text-white flex items-center justify-center font-bold text-sm">
            N
          </div>
          <div>
            <span className="font-semibold text-sm text-slate-900 block leading-none">
              Nexus AI
            </span>
            <span className="text-[11px] text-slate-500 block mt-0.5">Support Platform</span>
          </div>
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation menu"
          className="lg:hidden p-1.5 rounded-lg text-slate-500 hover:bg-slate-100"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Store Pill */}
      <div className="px-4 pt-4 pb-2">
        <div className="px-3 py-2.5 rounded-xl bg-slate-50 border border-slate-200/80 flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-lg bg-white border border-slate-200 text-indigo-950 flex items-center justify-center shrink-0">
            <Store className="w-3.5 h-3.5" />
          </div>
          <div className="min-w-0 flex-1">
            <span className="text-xs font-semibold text-slate-900 truncate block">
              {tenantName}
            </span>
            <span className="text-[11px] text-slate-500 capitalize block">
              {userRole.replace("_", " ")}
            </span>
          </div>
        </div>
      </div>

      {/* Nav Links */}
      <nav className="flex-1 px-3 py-2 space-y-0.5 overflow-y-auto" aria-label="Sidebar Navigation">
        {visibleNav.map((item) => {
          const Icon = item.icon;
          const active = isNavActive(item);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center justify-between gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                active
                  ? "bg-indigo-950 text-white"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <span className="flex items-center gap-2.5 min-w-0">
                <Icon
                  className={`w-4 h-4 shrink-0 ${
                    active ? "text-white" : "text-slate-400"
                  }`}
                />
                <span className="truncate">{item.name}</span>
              </span>
              {item.href === "/admin/tickets" && openTicketCount > 0 && (
                <span
                  className={`text-[10px] px-1.5 py-0.5 rounded-full font-semibold ${
                    active ? "bg-white/20 text-white" : "bg-amber-100 text-amber-800"
                  }`}
                >
                  {openTicketCount}
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      {/* Bottom Shortcuts */}
      <div className="p-3 border-t border-slate-100 space-y-1 shrink-0">
        <a
          href="/demo.html"
          target="_blank"
          rel="noreferrer"
          className="flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium text-slate-600 hover:bg-slate-100 hover:text-slate-900 transition-colors"
        >
          <span>Live Storefront Demo</span>
          <ExternalLink className="w-3.5 h-3.5 text-slate-400" />
        </a>
        <Link
          href="/chat"
          className="flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium text-slate-600 hover:bg-slate-100 hover:text-slate-900 transition-colors"
        >
          <span>Open Customer Chat</span>
          <MessageSquare className="w-3.5 h-3.5 text-slate-400" />
        </Link>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-slate-900 flex overflow-x-hidden">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-60 shrink-0 sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer Overlay */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-50 lg:hidden flex bg-slate-900/40"
          onClick={(e) => {
            if (e.target === e.currentTarget) setMobileOpen(false);
          }}
        >
          <aside className="w-64 h-full max-w-[80vw] shadow-elevated">{sidebarContent}</aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Top Dashboard Header */}
        <header className="sticky top-0 z-30 h-16 bg-white/95 backdrop-blur-sm border-b border-slate-200 px-4 sm:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
              className="lg:hidden p-2 -ml-1 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
            >
              <Menu className="w-4 h-4" />
            </button>

            <div className="flex items-center gap-2.5 min-w-0">
              <span className="text-sm font-semibold text-slate-900 truncate">
                {tenantName}
              </span>
              <Badge variant={shopifyConnected ? "success" : "neutral"}>
                {shopifyConnected ? "Shopify Connected" : "Demo / Unlinked"}
              </Badge>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3 shrink-0">
            {/* Notifications Menu */}
            <Dropdown
              trigger={
                <button
                  type="button"
                  aria-label="Notifications"
                  className="relative p-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-600 transition-colors"
                >
                  <Bell className="w-4 h-4" />
                  {totalNotifications > 0 && (
                    <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-indigo-950 text-white text-[10px] font-semibold flex items-center justify-center">
                      {totalNotifications}
                    </span>
                  )}
                </button>
              }
            >
              <div className="px-3 py-2 border-b border-slate-100">
                <p className="text-xs font-semibold text-slate-900">Notifications</p>
              </div>
              <div className="p-2 space-y-1 text-xs">
                <Link
                  href="/admin/tickets"
                  className="block px-2.5 py-2 rounded-lg hover:bg-slate-50 text-slate-700"
                >
                  Open support tickets: <strong>{openTicketCount}</strong>
                </Link>
                {(userRole === "store_owner" || userRole === "platform_admin") && (
                  <Link
                    href="/admin/approvals"
                    className="block px-2.5 py-2 rounded-lg hover:bg-slate-50 text-slate-700"
                  >
                    Pending refund/cancel approvals: <strong>{pendingApprovalCount}</strong>
                  </Link>
                )}
              </div>
            </Dropdown>

            {/* User Profile Menu */}
            {authState === "authenticated" ? (
              <Dropdown
                trigger={
                  <button
                    type="button"
                    className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700 transition-colors"
                  >
                    <div className="w-6 h-6 rounded-full bg-indigo-950 text-white flex items-center justify-center text-[11px] font-semibold">
                      {userName.charAt(0).toUpperCase()}
                    </div>
                    <span className="hidden sm:inline max-w-[130px] truncate">{userName}</span>
                    <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
                  </button>
                }
              >
                <div className="px-3 py-2 border-b border-slate-100">
                  <p className="text-xs font-semibold text-slate-900 truncate">{userName}</p>
                  <p className="text-[11px] text-slate-500 truncate">{userEmail}</p>
                </div>
                <div className="py-1 text-xs">
                  <Link
                    href="/onboarding"
                    className="block px-3 py-2 text-slate-700 hover:bg-slate-50"
                  >
                    Setup Wizard
                  </Link>
                  <Link
                    href="/admin/settings"
                    className="block px-3 py-2 text-slate-700 hover:bg-slate-50"
                  >
                    Store Settings
                  </Link>
                  <button
                    type="button"
                    onClick={() => api.logout()}
                    className="w-full text-left px-3 py-2 text-rose-600 hover:bg-rose-50 flex items-center gap-2"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                    Sign out
                  </button>
                </div>
              </Dropdown>
            ) : (
              <Link
                href="/login"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-950 text-white text-xs font-medium hover:bg-indigo-900"
              >
                <UserIcon className="w-3.5 h-3.5" />
                Sign in
              </Link>
            )}
          </div>
        </header>

        {/* Auth Notice Bar when unauthenticated */}
        {authState === "unauthenticated" && (
          <div className="bg-amber-50 border-b border-amber-200 px-4 sm:px-6 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-amber-900">
            <span>
              You are viewing this dashboard without an active merchant session. Sign in to load live store data.
            </span>
            <Link
              href="/login"
              className="font-semibold text-indigo-950 hover:underline"
            >
              Sign in now →
            </Link>
          </div>
        )}

        {/* Main View */}
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
