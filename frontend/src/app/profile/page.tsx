"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Save, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import type { User } from "@/lib/types";
import { ALL_ALLERGENS, ALL_CITIES, formatAllergenLabel } from "@/lib/format";

export default function ProfilePage() {
  const router = useRouter();
  const { user, authLoading, updateUser, pushToast } = useApp();

  const [fullName, setFullName] = useState("");
  const [city, setCity] = useState("Bengaluru");
  const [address, setAddress] = useState("");
  const [diet, setDiet] = useState<"veg" | "jain" | "eggetarian" | "nonveg">("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [budget, setBudget] = useState("500");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
      return;
    }
    if (user) {
      setFullName(user.full_name);
      setCity(user.city);
      setAddress(user.address);
      setDiet(user.diet);
      setAllergens(user.allergens);
      setBudget(String(user.default_budget));
    }
  }, [authLoading, user, router]);

  const toggleAllergen = (alg: string) => {
    setAllergens((prev) => (prev.includes(alg) ? prev.filter((x) => x !== alg) : [...prev, alg]));
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await apiFetch<User>("/api/auth/profile", {
        method: "PATCH",
        body: JSON.stringify({
          full_name: fullName,
          city,
          address,
          diet,
          allergens,
          default_budget: Number(budget) || 500,
        }),
      });
      updateUser(updated);
      pushToast("Profile & guardrails updated!", "success");
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Failed to save profile.", "error");
    } finally {
      setSaving(false);
    }
  };

  if (!user) return null;

  return (
    <AppShell>
      <div className="max-w-2xl mx-auto space-y-6">
        <header>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-stone-900">
            Food Safety Profile
          </h1>
          <p className="text-sm text-stone-600 mt-1">
            These preferences are enforced deterministically on every cart, preview, and MCP tool call.
          </p>
        </header>

        <form onSubmit={handleSave} className="card-surface p-6 space-y-5">
          <div className="flex items-center gap-2 rounded-xl bg-emerald-50 border border-emerald-200 px-3.5 py-2.5 text-xs font-semibold text-emerald-800">
            <ShieldCheck className="h-4 w-4 text-emerald-600" />
            Signed in as {user.email}
          </div>

          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="fullName" className="block text-xs font-semibold text-stone-700 mb-1.5">
                Full Name
              </label>
              <input
                id="fullName"
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
                className="w-full rounded-xl border border-[#DFD6C7] bg-white px-3.5 py-2.5 text-sm"
              />
            </div>

            <div>
              <label htmlFor="city" className="block text-xs font-semibold text-stone-700 mb-1.5">
                Default City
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
                Delivery Address
              </label>
              <input
                id="address"
                type="text"
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                className="w-full rounded-xl border border-[#DFD6C7] bg-white px-3.5 py-2.5 text-sm"
              />
            </div>
            <div>
              <label htmlFor="budget" className="block text-xs font-semibold text-stone-700 mb-1.5">
                Default Budget (₹)
              </label>
              <input
                id="budget"
                type="number"
                min={50}
                max={50000}
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                className="w-full rounded-xl border border-[#DFD6C7] bg-white px-3.5 py-2.5 text-sm"
              />
            </div>
          </div>

          <div>
            <span className="block text-xs font-semibold text-stone-700 mb-2">Dietary Preference</span>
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
                  className={`rounded-xl border px-3 py-2 text-xs font-bold ${
                    diet === opt.key
                      ? "bg-[#FFF1EC] border-[#F04E23] text-[#D93E16]"
                      : "bg-white border-[#DFD6C7] text-stone-600"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <span className="block text-xs font-semibold text-stone-700 mb-2">
              Declared Allergens (strictly blocked)
            </span>
            <div className="flex flex-wrap gap-2">
              {ALL_ALLERGENS.map((alg) => {
                const active = allergens.includes(alg);
                return (
                  <button
                    key={alg}
                    type="button"
                    onClick={() => toggleAllergen(alg)}
                    className={`rounded-full border px-3.5 py-1.5 text-xs font-semibold ${
                      active
                        ? "bg-rose-600 text-white border-rose-600"
                        : "bg-white text-stone-600 border-[#DFD6C7]"
                    }`}
                  >
                    {active ? `✕ ${formatAllergenLabel(alg)}` : formatAllergenLabel(alg)}
                  </button>
                );
              })}
            </div>
          </div>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-[#F04E23] px-5 py-2.5 text-sm font-bold text-white hover:bg-[#D93E16] disabled:opacity-60"
          >
            <Save className="h-4 w-4" />
            {saving ? "Saving..." : "Save Preferences"}
          </button>
        </form>
      </div>
    </AppShell>
  );
}
