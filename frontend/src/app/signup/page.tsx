"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { UserPlus, ArrowLeft } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { User } from "@/lib/types";
import { useApp } from "@/components/providers/AppProvider";
import { ALL_ALLERGENS, ALL_CITIES, formatAllergenLabel } from "@/lib/format";

export default function SignupPage() {
  const router = useRouter();
  const { setSession, pushToast } = useApp();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [city, setCity] = useState("Bengaluru");
  const [address, setAddress] = useState("");
  const [diet, setDiet] = useState<"veg" | "jain" | "eggetarian" | "nonveg">("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [defaultBudget, setDefaultBudget] = useState("500");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const toggleAllergen = (alg: string) => {
    setAllergens((prev) =>
      prev.includes(alg) ? prev.filter((item) => item !== alg) : [...prev, alg]
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const res = await apiFetch<{ token: string; user: User }>("/api/auth/register", {
        method: "POST",
        auth: false,
        body: JSON.stringify({
          full_name: fullName,
          email,
          password,
          city,
          address: address || `Central ${city}`,
          diet,
          allergens,
          default_budget: Number(defaultBudget) || 500,
        }),
      });
      setSession(res.token, res.user);
      pushToast("Account created! Your safety guardrails are active.", "success");
      router.push("/chat");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen food-hero-gradient flex flex-col items-center justify-center px-4 py-10">
      <div className="w-full max-w-xl space-y-5">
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
              <h1 className="text-xl font-extrabold text-stone-900">Create your TwiggyGenie account</h1>
              <p className="text-xs text-stone-500">
                Set your diet & allergens once — enforced strictly across web and MCP.
              </p>
            </div>
          </div>

          {error && (
            <div role="alert" className="mb-4 rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2.5 text-sm text-rose-700">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="fullName" className="block text-xs font-semibold text-stone-700 mb-1.5">
                  Full name
                </label>
                <input
                  id="fullName"
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Priya Nair"
                  className="w-full rounded-xl border border-[#DFD6C7] bg-white px-3.5 py-2.5 text-sm"
                />
              </div>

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
                  placeholder="priya@example.com"
                  className="w-full rounded-xl border border-[#DFD6C7] bg-white px-3.5 py-2.5 text-sm"
                />
              </div>
            </div>

            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="password" className="block text-xs font-semibold text-stone-700 mb-1.5">
                  Password (min 8 chars)
                </label>
                <input
                  id="password"
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Create a strong password"
                  className="w-full rounded-xl border border-[#DFD6C7] bg-white px-3.5 py-2.5 text-sm"
                />
              </div>

              <div>
                <label htmlFor="city" className="block text-xs font-semibold text-stone-700 mb-1.5">
                  City
                </label>
                <select
                  id="city"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  className="w-full rounded-xl border border-[#DFD6C7] bg-white px-3.5 py-2.5 text-sm"
                >
                  {ALL_CITIES.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid sm:grid-cols-3 gap-4">
              <div className="sm:col-span-2">
                <label htmlFor="address" className="block text-xs font-semibold text-stone-700 mb-1.5">
                  Delivery address
                </label>
                <input
                  id="address"
                  type="text"
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  placeholder="Flat 402, Indiranagar 100ft Rd"
                  className="w-full rounded-xl border border-[#DFD6C7] bg-white px-3.5 py-2.5 text-sm"
                />
              </div>
              <div>
                <label htmlFor="budget" className="block text-xs font-semibold text-stone-700 mb-1.5">
                  Default budget (₹)
                </label>
                <input
                  id="budget"
                  type="number"
                  min={50}
                  max={50000}
                  value={defaultBudget}
                  onChange={(e) => setDefaultBudget(e.target.value)}
                  className="w-full rounded-xl border border-[#DFD6C7] bg-white px-3.5 py-2.5 text-sm"
                />
              </div>
            </div>

            <div>
              <span className="block text-xs font-semibold text-stone-700 mb-1.5">
                Dietary preference
              </span>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                {(
                  [
                    { key: "veg", label: "Vegetarian" },
                    { key: "jain", label: "Jain" },
                    { key: "eggetarian", label: "Eggetarian" },
                    { key: "nonveg", label: "Non-Veg" },
                  ] as const
                ).map((opt) => (
                  <button
                    key={opt.key}
                    type="button"
                    onClick={() => setDiet(opt.key)}
                    className={`rounded-xl border px-3 py-2 text-xs font-bold transition-colors ${
                      diet === opt.key
                        ? "bg-[#FFF1EC] border-[#F04E23] text-[#D93E16]"
                        : "bg-white border-[#DFD6C7] text-stone-600 hover:bg-[#FAF6F0]"
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <span className="block text-xs font-semibold text-stone-700 mb-1.5">
                Allergens to strictly block
              </span>
              <div className="flex flex-wrap gap-2">
                {ALL_ALLERGENS.map((alg) => {
                  const selected = allergens.includes(alg);
                  return (
                    <button
                      key={alg}
                      type="button"
                      onClick={() => toggleAllergen(alg)}
                      className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition-colors ${
                        selected
                          ? "bg-rose-600 border-rose-600 text-white"
                          : "bg-white border-[#DFD6C7] text-stone-600 hover:bg-[#FAF6F0]"
                      }`}
                    >
                      {selected ? `✕ ${formatAllergenLabel(alg)}` : formatAllergenLabel(alg)}
                    </button>
                  );
                })}
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#F04E23] px-4 py-3 text-sm font-bold text-white hover:bg-[#D93E16] disabled:opacity-60 transition-colors"
            >
              <UserPlus className="h-4 w-4" />
              {submitting ? "Creating account..." : "Create Account"}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-stone-600">
            Already have an account?{" "}
            <Link href="/login" className="font-bold text-[#F04E23] hover:text-[#D93E16]">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
