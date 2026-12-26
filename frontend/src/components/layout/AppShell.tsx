"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Sparkles,
  Store,
  UtensilsCrossed,
  ShoppingBag,
  PackageCheck,
  User,
  Settings,
  LogOut,
  Menu,
  X,
  ShieldCheck,
} from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { formatDietLabel, formatINR } from "@/lib/format";

const NAV_ITEMS = [
  { href: "/chat", label: "Genie Chat", icon: Sparkles },
  { href: "/restaurants", label: "Restaurants", icon: Store },
  { href: "/menu", label: "Explore Menu", icon: UtensilsCrossed },
  { href: "/checkout", label: "Cart & Preview", icon: ShoppingBag },
  { href: "/orders", label: "Orders", icon: PackageCheck },
  { href: "/profile", label: "Profile", icon: User },
  { href: "/settings", label: "Settings & MCP", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, cart, logout } = useApp();
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    router.push("/");
  };

  return (
    <div className="min-h-screen flex bg-[#FFFDF9] text-stone-900">
      {/* Desktop Sidebar */}
      <aside
        aria-label="Primary Navigation"
        className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 border-r border-[#ECE6DC] bg-white px-4 py-5"
      >
        <Link href="/" className="flex items-center gap-2.5 px-2 mb-6">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#F04E23] to-[#EA580C] text-white font-extrabold shadow-sm">
            TG
          </span>
          <span className="flex flex-col leading-tight">
            <span className="text-base font-extrabold tracking-tight text-stone-900">
              Twiggy<span className="text-[#F04E23]">Genie</span>
            </span>
            <span className="text-[11px] font-medium text-stone-500">
              AI Ordering · MCP
            </span>
          </span>
        </Link>

        <nav className="flex-1 space-y-1">
          {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
            const active = pathname === href || pathname.startsWith(`${href}/`);
            const showCartBadge = href === "/checkout" && (cart?.item_count || 0) > 0;
            return (
              <Link
                key={href}
                href={href}
                className={`flex items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${
                  active
                    ? "bg-[#FFF1EC] text-[#D93E16] border border-[#FCD5C9]"
                    : "text-stone-600 hover:bg-[#F7F2EA] hover:text-stone-900 border border-transparent"
                }`}
              >
                <span className="flex items-center gap-3">
                  <Icon className={`h-4 w-4 ${active ? "text-[#F04E23]" : "text-stone-400"}`} />
                  {label}
                </span>
                {showCartBadge && (
                  <span className="rounded-full bg-[#F04E23] px-2 py-0.5 text-[11px] font-bold text-white">
                    {cart?.item_count}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        {/* Active safety profile summary */}
        {user ? (
          <div className="mt-4 rounded-2xl border border-[#ECE6DC] bg-[#FAF6F0] p-3.5">
            <div className="flex items-center gap-2 text-xs font-semibold text-emerald-800 mb-1.5">
              <ShieldCheck className="h-4 w-4 text-emerald-600" />
              Active Guardrails
            </div>
            <p className="text-xs font-semibold text-stone-800 truncate">{user.full_name}</p>
            <p className="text-[11px] text-stone-600 mt-0.5">
              {user.city} · {formatDietLabel(user.diet)} · {formatINR(user.default_budget)}
            </p>
            {user.allergens.length > 0 && (
              <p className="text-[11px] text-rose-700 mt-1 font-medium">
                No {user.allergens.join(", ")}
              </p>
            )}
            <button
              type="button"
              onClick={handleLogout}
              className="mt-3 w-full inline-flex items-center justify-center gap-1.5 rounded-lg border border-[#E5DDD1] bg-white px-2.5 py-1.5 text-xs font-medium text-stone-700 hover:bg-stone-50 transition-colors"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign out
            </button>
          </div>
        ) : (
          <div className="mt-4 flex flex-col gap-2">
            <Link
              href="/login"
              className="w-full text-center rounded-xl bg-[#F04E23] px-3 py-2 text-sm font-semibold text-white hover:bg-[#D93E16] transition-colors"
            >
              Log in
            </Link>
            <Link
              href="/signup"
              className="w-full text-center rounded-xl border border-[#ECE6DC] px-3 py-2 text-sm font-semibold text-stone-700 hover:bg-[#F7F2EA] transition-colors"
            >
              Create account
            </Link>
          </div>
        )}
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        {/* Mobile Header */}
        <header className="lg:hidden sticky top-0 z-30 flex items-center justify-between border-b border-[#ECE6DC] bg-white/95 backdrop-blur px-4 py-3">
          <Link href="/" className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F04E23] text-white text-sm font-extrabold">
              TG
            </span>
            <span className="font-extrabold text-stone-900">
              Twiggy<span className="text-[#F04E23]">Genie</span>
            </span>
          </Link>
          <div className="flex items-center gap-2">
            <Link
              href="/checkout"
              className="relative inline-flex items-center justify-center rounded-lg border border-[#ECE6DC] p-2 text-stone-700"
              aria-label="Open cart"
            >
              <ShoppingBag className="h-4 w-4" />
              {(cart?.item_count || 0) > 0 && (
                <span className="absolute -top-1.5 -right-1.5 rounded-full bg-[#F04E23] px-1.5 text-[10px] font-bold text-white">
                  {cart?.item_count}
                </span>
              )}
            </Link>
            <button
              type="button"
              onClick={() => setMobileOpen((v) => !v)}
              className="rounded-lg border border-[#ECE6DC] p-2 text-stone-700"
              aria-label="Toggle navigation menu"
            >
              {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
          </div>
        </header>

        {/* Mobile Drawer */}
        {mobileOpen && (
          <nav
            aria-label="Mobile Navigation"
            className="lg:hidden border-b border-[#ECE6DC] bg-white px-4 py-3 space-y-1"
          >
            {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
              const active = pathname === href || pathname.startsWith(`${href}/`);
              return (
                <Link
                  key={href}
                  href={href}
                  onClick={() => setMobileOpen(false)}
                  className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium ${
                    active ? "bg-[#FFF1EC] text-[#D93E16]" : "text-stone-700 hover:bg-[#F7F2EA]"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {label}
                </Link>
              );
            })}
            {user && (
              <button
                type="button"
                onClick={handleLogout}
                className="w-full flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-rose-700 hover:bg-rose-50"
              >
                <LogOut className="h-4 w-4" />
                Sign out
              </button>
            )}
          </nav>
        )}

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-5 min-w-0">
          {children}
        </main>
      </div>
    </div>
  );
}
