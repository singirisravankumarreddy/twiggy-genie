"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Sparkles,
  ShieldCheck,
  Zap,
  PlugZap,
  ArrowRight,
  Clock,
  Star,
  CheckCircle2,
  Bot,
} from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import type { Restaurant } from "@/lib/types";
import { RestaurantCard } from "@/components/food/RestaurantCard";

export default function LandingPage() {
  const { user } = useApp();
  const [featured, setFeatured] = useState<Restaurant[]>([]);

  useEffect(() => {
    apiFetch<{ restaurants: Restaurant[] }>("/api/restaurants?open_only=true&limit=6", { auth: false })
      .then((res) => setFeatured(res.restaurants))
      .catch(() => setFeatured([]));
  }, []);

  return (
    <div className="min-h-screen bg-[#FFFDF9] text-stone-900">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-[#ECE6DC]/80 bg-[#FFFDF9]/90 backdrop-blur-md">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#F04E23] to-[#EA580C] text-white font-extrabold shadow-sm">
              TG
            </span>
            <span className="text-lg font-extrabold tracking-tight">
              Twiggy<span className="text-[#F04E23]">Genie</span>
            </span>
          </Link>

          <nav aria-label="Landing Navigation" className="hidden md:flex items-center gap-6 text-sm font-medium text-stone-600">
            <Link href="/restaurants" className="hover:text-stone-900 transition-colors">
              Restaurants
            </Link>
            <Link href="/menu" className="hover:text-stone-900 transition-colors">
              Explore Menu
            </Link>
            <Link href="/settings" className="hover:text-stone-900 transition-colors">
              MCP Setup
            </Link>
          </nav>

          <div className="flex items-center gap-2.5">
            {user ? (
              <Link
                href="/chat"
                className="inline-flex items-center gap-2 rounded-full bg-[#F04E23] px-5 py-2 text-sm font-bold text-white hover:bg-[#D93E16] transition-colors shadow-sm"
              >
                Open Genie Chat <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  href="/login"
                  className="rounded-full px-4 py-2 text-sm font-semibold text-stone-700 hover:bg-[#F7F2EA] transition-colors"
                >
                  Log in
                </Link>
                <Link
                  href="/signup"
                  className="inline-flex items-center gap-1.5 rounded-full bg-[#F04E23] px-5 py-2 text-sm font-bold text-white hover:bg-[#D93E16] transition-colors shadow-sm"
                >
                  Get Started <ArrowRight className="h-4 w-4" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="food-hero-gradient border-b border-[#ECE6DC]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-16 lg:py-24 grid lg:grid-cols-12 gap-12 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 rounded-full bg-[#FFF1EC] border border-[#FCD5C9] px-3.5 py-1.5 text-xs font-bold text-[#D93E16]">
              <PlugZap className="h-3.5 w-3.5" />
              Powered by Model Context Protocol (MCP) · Streamable HTTP
            </div>

            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight leading-[1.08] text-stone-900">
              Order food with a{" "}
              <span className="text-[#F04E23]">single sentence</span> — safely,
              from any AI assistant.
            </h1>

            <p className="text-lg text-stone-600 max-w-2xl leading-relaxed">
              TwiggyGenie pairs a streaming AI food concierge with a secure remote MCP server.
              Every dietary rule, allergen check, budget guardrail, and preview confirmation
              is enforced deterministically in backend code.
            </p>

            <div className="flex flex-wrap gap-3 pt-2">
              <Link
                href={user ? "/chat" : "/signup"}
                className="inline-flex items-center gap-2 rounded-2xl bg-[#F04E23] px-6 py-3.5 text-base font-bold text-white hover:bg-[#D93E16] transition-all shadow-lift"
              >
                <Sparkles className="h-5 w-5" />
                Try Genie Chat
              </Link>
              <Link
                href="/restaurants"
                className="inline-flex items-center gap-2 rounded-2xl border border-[#DFD6C7] bg-white px-6 py-3.5 text-base font-bold text-stone-800 hover:bg-[#F7F2EA] transition-colors"
              >
                Browse 120 Restaurants
              </Link>
            </div>

            <div className="flex flex-wrap items-center gap-x-6 gap-y-2 pt-3 text-sm text-stone-600 font-medium">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" /> 6 Indian cities
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" /> 3,000 real dishes
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" /> 8 typed MCP tools
              </span>
            </div>
          </div>

          {/* Interactive-style Preview Card */}
          <div className="lg:col-span-5">
            <div className="card-surface p-5 space-y-4 shadow-lift border-[#E8DFD2]">
              <div className="flex items-center justify-between border-b border-[#F0EAE0] pb-3">
                <div className="flex items-center gap-2">
                  <span className="h-8 w-8 rounded-full bg-[#FFF1EC] flex items-center justify-center text-[#F04E23]">
                    <Bot className="h-4 w-4" />
                  </span>
                  <div>
                    <p className="text-sm font-bold text-stone-900">TwiggyGenie Live Trace</p>
                    <p className="text-[11px] text-stone-500">Veg · No peanuts · Bengaluru</p>
                  </div>
                </div>
                <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[10px] font-bold text-emerald-700">
                  GUARDED
                </span>
              </div>

              <div className="bubble-user px-4 py-2.5 text-sm font-medium ml-8">
                &ldquo;Order something spicy under ₹300 arriving in 30 mins, no peanuts, I&rsquo;m vegetarian.&rdquo;
              </div>

              <div className="space-y-1.5">
                <div className="tool-trace-pill px-3 py-1.5 text-xs flex items-center justify-between">
                  <span className="font-mono font-semibold text-stone-800">search_restaurants</span>
                  <span className="text-emerald-700 font-semibold">✓ Open · ≤30m</span>
                </div>
                <div className="tool-trace-pill px-3 py-1.5 text-xs flex items-center justify-between">
                  <span className="font-mono font-semibold text-stone-800">get_menu</span>
                  <span className="text-emerald-700 font-semibold">✓ Veg · Peanut-free</span>
                </div>
                <div className="tool-trace-pill px-3 py-1.5 text-xs flex items-center justify-between">
                  <span className="font-mono font-semibold text-stone-800">preview_order</span>
                  <span className="text-[#F04E23] font-semibold">Awaiting user &ldquo;Yes&rdquo;</span>
                </div>
              </div>

              <div className="rounded-xl bg-[#FAF6F0] border border-[#EAE2D6] p-3 flex items-center justify-between">
                <div>
                  <p className="text-sm font-bold text-stone-900">Spicy Veg Pick · ₹245</p>
                  <p className="text-xs text-stone-500 flex items-center gap-2 mt-0.5">
                    <span className="inline-flex items-center gap-0.5">
                      <Star className="h-3 w-3 fill-amber-400 text-amber-400" /> 4.7
                    </span>
                    <span className="inline-flex items-center gap-0.5">
                      <Clock className="h-3 w-3" /> 24 min
                    </span>
                  </p>
                </div>
                <Link
                  href={user ? "/chat" : "/signup"}
                  className="rounded-lg bg-[#F04E23] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#D93E16]"
                >
                  Try it
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Core Pillars */}
      <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-16">
        <div className="grid md:grid-cols-3 gap-6">
          <article className="card-surface p-6 space-y-2.5">
            <div className="h-11 w-11 rounded-2xl bg-emerald-50 text-emerald-700 flex items-center justify-center">
              <ShieldCheck className="h-6 w-6" />
            </div>
            <h2 className="text-lg font-extrabold text-stone-900">Hard Backend Guardrails</h2>
            <p className="text-sm text-stone-600 leading-relaxed">
              Diet enforcement (Veg, Jain, Eggetarian), conservative allergen blocking,
              closed-restaurant rejection, ₹2,000 re-confirmation, and prompt-injection filtering
              all run in deterministic backend code.
            </p>
          </article>

          <article className="card-surface p-6 space-y-2.5">
            <div className="h-11 w-11 rounded-2xl bg-[#FFF1EC] text-[#F04E23] flex items-center justify-center">
              <PlugZap className="h-6 w-6" />
            </div>
            <h2 className="text-lg font-extrabold text-stone-900">Remote MCP Server (/mcp)</h2>
            <p className="text-sm text-stone-600 leading-relaxed">
              Official Python MCP SDK over Streamable HTTP with per-user Bearer authentication.
              Connect Claude Desktop, Cursor, ChatGPT, or MCP Inspector directly to all 8 typed tools.
            </p>
          </article>

          <article className="card-surface p-6 space-y-2.5">
            <div className="h-11 w-11 rounded-2xl bg-amber-50 text-amber-700 flex items-center justify-center">
              <Zap className="h-6 w-6" />
            </div>
            <h2 className="text-lg font-extrabold text-stone-900">Multi-Turn Streaming Agent</h2>
            <p className="text-sm text-stone-600 leading-relaxed">
              Gemini-powered streaming replies with live tool traces, clarifying questions when ambiguous,
              mandatory preview confirmations, Hinglish support, and real-time SSE order tracking.
            </p>
          </article>
        </div>
      </section>

      {/* Featured Open Restaurants */}
      {featured.length > 0 && (
        <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 pb-20">
          <div className="flex items-end justify-between mb-6">
            <div>
              <h2 className="text-2xl font-extrabold tracking-tight text-stone-900">
                Top open kitchens right now
              </h2>
              <p className="text-sm text-stone-600 mt-1">
                Seeded from the official Twiggy Genie v1 dataset across 6 cities.
              </p>
            </div>
            <Link
              href="/restaurants"
              className="text-sm font-bold text-[#F04E23] hover:text-[#D93E16] inline-flex items-center gap-1"
            >
              View all <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {featured.map((r) => (
              <RestaurantCard key={r.id} restaurant={r} />
            ))}
          </div>
        </section>
      )}

      <footer className="border-t border-[#ECE6DC] bg-white py-8">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-stone-500">
          <p>
            <strong className="text-stone-800">TwiggyGenie</strong> · India AI Open Round 2 · AI-Powered Food Ordering over MCP
          </p>
          <div className="flex items-center gap-5">
            <Link href="/chat" className="hover:text-stone-900">Genie Chat</Link>
            <Link href="/restaurants" className="hover:text-stone-900">Restaurants</Link>
            <Link href="/settings" className="hover:text-stone-900">MCP Config</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
