"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { LogIn, ArrowLeft, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { User } from "@/lib/types";
import { useApp } from "@/components/providers/AppProvider";

export default function LoginPage() {
  const router = useRouter();
  const { setSession, pushToast } = useApp();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const res = await apiFetch<{ token: string; user: User }>("/api/auth/login", {
        method: "POST",
        auth: false,
        body: JSON.stringify({ email, password }),
      });
      setSession(res.token, res.user);
      pushToast(`Welcome back, ${res.user.full_name}!`, "success");
      router.push("/chat");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen food-hero-gradient flex flex-col items-center justify-center px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-stone-600 hover:text-stone-900"
        >
          <ArrowLeft className="h-4 w-4" /> Back to home
        </Link>

        <div className="card-surface p-7 sm:p-8 shadow-lift">
          <div className="flex items-center gap-2.5 mb-5">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#F04E23] text-white font-extrabold">
              TG
            </span>
            <div>
              <h1 className="text-xl font-extrabold text-stone-900">Sign in to TwiggyGenie</h1>
              <p className="text-xs text-stone-500">Your diet, allergens, and live cart stay synced.</p>
            </div>
          </div>

          {error && (
            <div role="alert" className="mb-4 rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-sm text-rose-700">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="email" className="block text-xs font-semibold text-stone-700 mb-1.5">
                Email address
              </label>
              <input
                id="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full rounded-xl border border-[#DFD6C7] bg-white px-3.5 py-2.5 text-sm text-stone-900 placeholder:text-stone-400 focus:border-[#F04E23]"
              />
            </div>

            <div>
              <label htmlFor="password" className="block text-xs font-semibold text-stone-700 mb-1.5">
                Password
              </label>
              <input
                id="password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                className="w-full rounded-xl border border-[#DFD6C7] bg-white px-3.5 py-2.5 text-sm text-stone-900 placeholder:text-stone-400 focus:border-[#F04E23]"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#F04E23] px-4 py-3 text-sm font-bold text-white hover:bg-[#D93E16] disabled:opacity-60 transition-colors"
            >
              <LogIn className="h-4 w-4" />
              {submitting ? "Signing in..." : "Sign in"}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-stone-600">
            New to TwiggyGenie?{" "}
            <Link href="/signup" className="font-bold text-[#F04E23] hover:text-[#D93E16]">
              Create an account
            </Link>
          </p>
        </div>

        <p className="text-center text-xs text-stone-500 flex items-center justify-center gap-1.5">
          <Sparkles className="h-3.5 w-3.5 text-[#F04E23]" />
          Tip: You can generate MCP tokens for Claude Desktop from Settings after signing in.
        </p>
      </div>
    </div>
  );
}
