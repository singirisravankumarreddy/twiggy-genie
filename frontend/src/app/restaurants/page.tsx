"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Search, SlidersHorizontal } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { RestaurantCard } from "@/components/food/RestaurantCard";
import { apiFetch } from "@/lib/api";
import type { Restaurant } from "@/lib/types";
import { ALL_CITIES } from "@/lib/format";
import { useApp } from "@/components/providers/AppProvider";

const CUISINES = [
  "All",
  "South Indian",
  "North Indian",
  "Biryani",
  "Chinese",
  "Street Food",
  "Healthy",
  "Seafood",
  "Desserts",
];

export default function RestaurantsPage() {
  const { user } = useApp();
  const [query, setQuery] = useState("");
  const [city, setCity] = useState(user?.city || "All");
  const [cuisine, setCuisine] = useState("All");
  const [minRating, setMinRating] = useState("");
  const [maxEta, setMaxEta] = useState("");
  const [openOnly, setOpenOnly] = useState(false);
  const [vegOnly, setVegOnly] = useState(false);
  const [jainOnly, setJainOnly] = useState(false);
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  const loadRestaurants = useCallback(async () => {
    setLoading(true);
    const params = new URLSearchParams();
    if (query.trim()) params.set("q", query.trim());
    if (city && city !== "All") params.set("city", city);
    if (cuisine && cuisine !== "All") params.set("cuisine", cuisine);
    if (minRating) params.set("min_rating", minRating);
    if (maxEta) params.set("max_eta", maxEta);
    if (openOnly) params.set("open_only", "true");
    if (vegOnly) params.set("veg_only", "true");
    if (jainOnly) params.set("jain_only", "true");
    params.set("limit", "60");

    try {
      const res = await apiFetch<{ total: number; restaurants: Restaurant[] }>(
        `/api/restaurants?${params.toString()}`
      );
      setRestaurants(res.restaurants);
      setTotal(res.total);
    } catch {
      setRestaurants([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }, [query, city, cuisine, minRating, maxEta, openOnly, vegOnly, jainOnly]);

  useEffect(() => {
    const timer = setTimeout(() => void loadRestaurants(), 180);
    return () => clearTimeout(timer);
  }, [loadRestaurants]);

  return (
    <AppShell>
      <div className="max-w-7xl mx-auto space-y-6">
        <header className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-stone-900">
              Discover Restaurants
            </h1>
            <p className="text-sm text-stone-600 mt-1">
              {loading ? "Searching..." : `${total} restaurants matched with distance-based ETAs.`}
            </p>
          </div>
        </header>

        {/* Filter Bar */}
        <section aria-label="Restaurant filters" className="card-surface p-4 space-y-3">
          <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <div className="lg:col-span-2 relative">
              <Search className="h-4 w-4 text-stone-400 absolute left-3 top-3" />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search restaurant, cuisine, or dish..."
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
              aria-label="Filter by cuisine"
              value={cuisine}
              onChange={(e) => setCuisine(e.target.value)}
              className="rounded-xl border border-[#DFD6C7] bg-white px-3 py-2 text-sm"
            >
              {CUISINES.map((c) => (
                <option key={c} value={c}>{c === "All" ? "All Cuisines" : c}</option>
              ))}
            </select>
            <select
              aria-label="Filter by max delivery ETA"
              value={maxEta}
              onChange={(e) => setMaxEta(e.target.value)}
              className="rounded-xl border border-[#DFD6C7] bg-white px-3 py-2 text-sm"
            >
              <option value="">Any ETA</option>
              <option value="25">Under 25 min</option>
              <option value="30">Under 30 min</option>
              <option value="40">Under 40 min</option>
            </select>
          </div>

          <div className="flex flex-wrap items-center gap-2 pt-1 text-xs">
            <span className="inline-flex items-center gap-1 font-semibold text-stone-500 mr-1">
              <SlidersHorizontal className="h-3.5 w-3.5" /> Quick:
            </span>
            <button
              type="button"
              onClick={() => setOpenOnly((v) => !v)}
              className={`rounded-full px-3 py-1 font-semibold border transition-colors ${
                openOnly ? "bg-emerald-600 text-white border-emerald-600" : "bg-white text-stone-600 border-[#DFD6C7]"
              }`}
            >
              Open Now
            </button>
            <button
              type="button"
              onClick={() => setVegOnly((v) => !v)}
              className={`rounded-full px-3 py-1 font-semibold border transition-colors ${
                vegOnly ? "bg-emerald-700 text-white border-emerald-700" : "bg-white text-stone-600 border-[#DFD6C7]"
              }`}
            >
              Has Veg
            </button>
            <button
              type="button"
              onClick={() => setJainOnly((v) => !v)}
              className={`rounded-full px-3 py-1 font-semibold border transition-colors ${
                jainOnly ? "bg-teal-700 text-white border-teal-700" : "bg-white text-stone-600 border-[#DFD6C7]"
              }`}
            >
              Jain Friendly
            </button>
            <button
              type="button"
              onClick={() => setMinRating((v) => (v === "4.3" ? "" : "4.3"))}
              className={`rounded-full px-3 py-1 font-semibold border transition-colors ${
                minRating === "4.3" ? "bg-amber-500 text-white border-amber-500" : "bg-white text-stone-600 border-[#DFD6C7]"
              }`}
            >
              Rating 4.3+
            </button>
          </div>
        </section>

        {loading ? (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="h-64 rounded-2xl skeleton-shimmer border border-[#ECE6DC]" />
            ))}
          </div>
        ) : restaurants.length === 0 ? (
          <div className="card-surface p-12 text-center text-stone-500 text-sm">
            No restaurants matched those filters. Try widening your ETA or clearing the search query.
          </div>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {restaurants.map((rest) => (
              <RestaurantCard key={rest.id} restaurant={rest} />
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
