"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Search } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { DishCard } from "@/components/food/DishCard";
import { CartPanel } from "@/components/food/CartPanel";
import { apiFetch } from "@/lib/api";
import type { Dish } from "@/lib/types";
import { ALL_ALLERGENS, ALL_CITIES, formatAllergenLabel } from "@/lib/format";
import { useApp } from "@/components/providers/AppProvider";

export default function MenuExplorerPage() {
  const { user, addToCart } = useApp();
  const [query, setQuery] = useState("");
  const [city, setCity] = useState(user?.city || "All");
  const [vegType, setVegType] = useState("all");
  const [jainOnly, setJainOnly] = useState(false);
  const [maxPrice, setMaxPrice] = useState("");
  const [maxEta, setMaxEta] = useState("");
  const [minSpice, setMinSpice] = useState("");
  const [maxSpice, setMaxSpice] = useState("");
  const [excluded, setExcluded] = useState<string[]>([]);
  const [safeOnly, setSafeOnly] = useState(Boolean(user));
  const [sortBy, setSortBy] = useState("rating");
  const [dishes, setDishes] = useState<Dish[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  const toggleAllergen = (alg: string) => {
    setExcluded((prev) => (prev.includes(alg) ? prev.filter((x) => x !== alg) : [...prev, alg]));
  };

  const loadDishes = useCallback(async () => {
    setLoading(true);
    const params = new URLSearchParams();
    if (query.trim()) params.set("q", query.trim());
    if (city && city !== "All") params.set("city", city);
    if (vegType !== "all") params.set("veg_type", vegType);
    if (jainOnly) params.set("jain_only", "true");
    if (maxPrice) params.set("max_price", maxPrice);
    if (maxEta) params.set("max_eta", maxEta);
    if (minSpice) params.set("min_spice", minSpice);
    if (maxSpice) params.set("max_spice", maxSpice);
    if (excluded.length) params.set("exclude_allergens", excluded.join(","));
    if (safeOnly && user) params.set("safe_only", "true");
    params.set("sort_by", sortBy);
    params.set("open_only", "true");
    params.set("limit", "48");

    try {
      const res = await apiFetch<{ total: number; dishes: Dish[] }>(
        `/api/dishes/search?${params.toString()}`
      );
      setDishes(res.dishes);
      setTotal(res.total);
    } catch {
      setDishes([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }, [query, city, vegType, jainOnly, maxPrice, maxEta, minSpice, maxSpice, excluded, safeOnly, sortBy, user]);

  useEffect(() => {
    const t = setTimeout(() => void loadDishes(), 200);
    return () => clearTimeout(t);
  }, [loadDishes]);

  return (
    <AppShell>
      <div className="max-w-7xl mx-auto space-y-6">
        <header>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-stone-900">
            Explore 3,000 Dishes
          </h1>
          <p className="text-sm text-stone-600 mt-1">
            Filter across every open restaurant by spice level, Jain compatibility, allergens, price, and ETA.
          </p>
        </header>

        <div className="grid xl:grid-cols-[minmax(0,1fr)_330px] gap-6 items-start">
          <div className="space-y-5 min-w-0">
            <section className="card-surface p-4 space-y-3">
              <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
                <div className="lg:col-span-2 relative">
                  <Search className="h-4 w-4 text-stone-400 absolute left-3 top-2.5" />
                  <input
                    type="search"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Search dosa, paneer biryani, noodles..."
                    className="w-full rounded-xl border border-[#DFD6C7] bg-white pl-9 pr-3 py-2 text-sm"
                  />
                </div>
                <select
                  aria-label="Filter by city"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  className="rounded-xl border border-[#DFD6C7] bg-white px-3 py-2 text-sm"
                >
                  <option value="All">All Cities</option>
                  {ALL_CITIES.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
                <select
                  aria-label="Sort dishes"
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value)}
                  className="rounded-xl border border-[#DFD6C7] bg-white px-3 py-2 text-sm"
                >
                  <option value="rating">Top Rated</option>
                  <option value="price_asc">Price: Low → High</option>
                  <option value="eta">Fastest ETA</option>
                  <option value="spice_desc">Spiciest First</option>
                  <option value="spice_asc">Mildest First</option>
                </select>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                <select
                  aria-label="Diet filter"
                  value={vegType}
                  onChange={(e) => setVegType(e.target.value)}
                  className="rounded-xl border border-[#DFD6C7] bg-white px-3 py-2 text-xs font-semibold"
                >
                  <option value="all">All Diets</option>
                  <option value="veg">Veg Only</option>
                  <option value="egg">Egg</option>
                  <option value="nonveg">Non-Veg</option>
                </select>
                <input
                  type="number"
                  placeholder="Max ₹ (e.g. 300)"
                  value={maxPrice}
                  onChange={(e) => setMaxPrice(e.target.value)}
                  className="rounded-xl border border-[#DFD6C7] bg-white px-3 py-2 text-xs"
                />
                <input
                  type="number"
                  placeholder="Max ETA (min)"
                  value={maxEta}
                  onChange={(e) => setMaxEta(e.target.value)}
                  className="rounded-xl border border-[#DFD6C7] bg-white px-3 py-2 text-xs"
                />
                <select
                  aria-label="Spice level filter"
                  value={minSpice ? `min:${minSpice}` : maxSpice ? `max:${maxSpice}` : ""}
                  onChange={(e) => {
                    const val = e.target.value;
                    if (!val) {
                      setMinSpice("");
                      setMaxSpice("");
                    } else if (val.startsWith("min:")) {
                      setMinSpice(val.slice(4));
                      setMaxSpice("");
                    } else {
                      setMinSpice("");
                      setMaxSpice(val.slice(4));
                    }
                  }}
                  className="rounded-xl border border-[#DFD6C7] bg-white px-3 py-2 text-xs font-semibold"
                >
                  <option value="">Any Spice</option>
                  <option value="max:2">Mild (0–2)</option>
                  <option value="min:3">Spicy (3–5)</option>
                  <option value="min:4">Very Spicy (4–5)</option>
                </select>
              </div>

              <div className="flex flex-wrap items-center gap-1.5 text-xs">
                {user && (
                  <button
                    type="button"
                    onClick={() => setSafeOnly((v) => !v)}
                    className={`rounded-full px-3 py-1 font-bold border ${
                      safeOnly ? "bg-emerald-600 text-white border-emerald-600" : "bg-white text-stone-600 border-[#DFD6C7]"
                    }`}
                  >
                    My Profile Safe
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setJainOnly((v) => !v)}
                  className={`rounded-full px-3 py-1 font-bold border ${
                    jainOnly ? "bg-teal-700 text-white border-teal-700" : "bg-white text-stone-600 border-[#DFD6C7]"
                  }`}
                >
                  Jain Only
                </button>
                <span className="text-stone-400 mx-1">|</span>
                {ALL_ALLERGENS.map((alg) => (
                  <button
                    key={alg}
                    type="button"
                    onClick={() => toggleAllergen(alg)}
                    className={`rounded-full px-2.5 py-1 text-[11px] font-semibold border ${
                      excluded.includes(alg)
                        ? "bg-rose-600 text-white border-rose-600"
                        : "bg-white text-stone-600 border-[#DFD6C7]"
                    }`}
                  >
                    {excluded.includes(alg) ? `No ${formatAllergenLabel(alg)}` : `Avoid ${formatAllergenLabel(alg)}`}
                  </button>
                ))}
              </div>
            </section>

            <p className="text-xs font-semibold text-stone-500">
              {loading ? "Loading dishes..." : `${total} dishes found`}
            </p>

            {loading ? (
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {Array.from({ length: 6 }).map((_, i) => (
                  <div key={i} className="h-60 rounded-2xl skeleton-shimmer" />
                ))}
              </div>
            ) : (
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {dishes.map((dish) => (
                  <DishCard
                    key={dish.id}
                    dish={dish}
                    onAdd={(d) => void addToCart(d.id, 1, false)}
                  />
                ))}
              </div>
            )}
          </div>

          <aside className="xl:sticky xl:top-6">
            <CartPanel />
          </aside>
        </div>
      </div>
    </AppShell>
  );
}
