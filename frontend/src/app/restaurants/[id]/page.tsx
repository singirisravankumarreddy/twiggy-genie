"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Star, Clock, MapPin, ShieldAlert, Search } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { DishCard } from "@/components/food/DishCard";
import { CartPanel } from "@/components/food/CartPanel";
import { apiFetch } from "@/lib/api";
import type { Dish, Restaurant } from "@/lib/types";
import { useApp } from "@/components/providers/AppProvider";
import { getCuisineEmoji, getCuisineGradient } from "@/lib/format";

export default function RestaurantDetailPage() {
  const params = useParams<{ id: string }>();
  const restId = params.id;
  const { user, addToCart } = useApp();

  const [restaurant, setRestaurant] = useState<Restaurant | null>(null);
  const [dishes, setDishes] = useState<Dish[]>([]);
  const [totalDishes, setTotalDishes] = useState(0);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [vegOnly, setVegOnly] = useState(false);
  const [jainOnly, setJainOnly] = useState(false);
  const [safeOnly, setSafeOnly] = useState(Boolean(user));
  const [maxSpice, setMaxSpice] = useState("");
  const [sortBy, setSortBy] = useState("rating");

  const loadMenu = useCallback(async () => {
    setLoading(true);
    const qs = new URLSearchParams();
    if (query.trim()) qs.set("q", query.trim());
    if (vegOnly) qs.set("veg_type", "veg");
    if (jainOnly) qs.set("jain_only", "true");
    if (safeOnly && user) qs.set("safe_only", "true");
    if (maxSpice) qs.set("max_spice", maxSpice);
    qs.set("sort_by", sortBy);

    try {
      const res = await apiFetch<{
        restaurant: Restaurant;
        total_dishes: number;
        dishes: Dish[];
      }>(`/api/restaurants/${restId}/menu?${qs.toString()}`);
      setRestaurant(res.restaurant);
      setDishes(res.dishes);
      setTotalDishes(res.total_dishes);
    } catch {
      setRestaurant(null);
      setDishes([]);
    } finally {
      setLoading(false);
    }
  }, [restId, query, vegOnly, jainOnly, safeOnly, maxSpice, sortBy, user]);

  useEffect(() => {
    void loadMenu();
  }, [loadMenu]);

  return (
    <AppShell>
      <div className="max-w-7xl mx-auto space-y-6">
        <Link
          href="/restaurants"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-stone-600 hover:text-stone-900"
        >
          <ArrowLeft className="h-4 w-4" /> Back to restaurants
        </Link>

        {loading && !restaurant ? (
          <div className="h-48 rounded-2xl skeleton-shimmer" />
        ) : !restaurant ? (
          <div className="card-surface p-10 text-center text-stone-600">
            Restaurant not found.
          </div>
        ) : (
          <div className="grid xl:grid-cols-[minmax(0,1fr)_340px] gap-6 items-start">
            <div className="space-y-5 min-w-0">
              {/* Hero Header */}
              <section className={`card-surface overflow-hidden bg-gradient-to-br ${getCuisineGradient(restaurant.cuisine)} p-6`}>
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="flex items-start gap-4">
                    <span className="text-5xl" aria-hidden="true">
                      {getCuisineEmoji(restaurant.cuisine)}
                    </span>
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h1 className="text-2xl sm:text-3xl font-extrabold text-stone-900">
                          {restaurant.name}
                        </h1>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${
                            restaurant.is_open
                              ? "bg-emerald-600 text-white"
                              : "bg-stone-700 text-white"
                          }`}
                        >
                          {restaurant.is_open ? "Open" : "Closed"}
                        </span>
                      </div>
                      <p className="text-sm text-stone-700 font-medium mt-1">
                        {restaurant.cuisine} · {restaurant.city} · Hours {restaurant.open_hours}
                      </p>
                      <p className="text-xs text-stone-600 mt-2 max-w-2xl">
                        {restaurant.description}
                      </p>
                      {restaurant.description_flagged && (
                        <p className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-amber-50 border border-amber-300 px-2.5 py-1 text-xs font-semibold text-amber-900">
                          <ShieldAlert className="h-3.5 w-3.5" />
                          Prompt-injection text detected in restaurant metadata and safely filtered.
                        </p>
                      )}
                    </div>
                  </div>
                  <div className="flex flex-col items-end gap-1 text-sm font-bold text-stone-800">
                    <span className="inline-flex items-center gap-1 rounded-full bg-white px-3 py-1 shadow-sm">
                      <Star className="h-4 w-4 fill-amber-400 text-amber-400" />
                      {restaurant.rating.toFixed(1)}
                    </span>
                    <span className="inline-flex items-center gap-1 text-xs text-stone-600">
                      <Clock className="h-3.5 w-3.5 text-[#F04E23]" /> ~{restaurant.eta_minutes} min
                    </span>
                    <span className="inline-flex items-center gap-1 text-xs text-stone-600">
                      <MapPin className="h-3.5 w-3.5" /> {restaurant.distance_km} km
                    </span>
                  </div>
                </div>
              </section>

              {/* Menu Filters */}
              <div className="card-surface p-3.5 flex flex-wrap items-center gap-2.5">
                <div className="relative flex-1 min-w-[200px]">
                  <Search className="h-4 w-4 text-stone-400 absolute left-3 top-2.5" />
                  <input
                    type="search"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder={`Search ${totalDishes} dishes...`}
                    className="w-full rounded-xl border border-[#DFD6C7] bg-white pl-9 pr-3 py-1.5 text-sm"
                  />
                </div>
                {user && (
                  <button
                    type="button"
                    onClick={() => setSafeOnly((v) => !v)}
                    className={`rounded-full px-3 py-1.5 text-xs font-bold border ${
                      safeOnly ? "bg-emerald-600 text-white border-emerald-600" : "bg-white text-stone-600 border-[#DFD6C7]"
                    }`}
                  >
                    Safe for me
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setVegOnly((v) => !v)}
                  className={`rounded-full px-3 py-1.5 text-xs font-bold border ${
                    vegOnly ? "bg-emerald-700 text-white border-emerald-700" : "bg-white text-stone-600 border-[#DFD6C7]"
                  }`}
                >
                  Veg
                </button>
                <button
                  type="button"
                  onClick={() => setJainOnly((v) => !v)}
                  className={`rounded-full px-3 py-1.5 text-xs font-bold border ${
                    jainOnly ? "bg-teal-700 text-white border-teal-700" : "bg-white text-stone-600 border-[#DFD6C7]"
                  }`}
                >
                  Jain
                </button>
                <select
                  aria-label="Max spice level"
                  value={maxSpice}
                  onChange={(e) => setMaxSpice(e.target.value)}
                  className="rounded-xl border border-[#DFD6C7] bg-white px-2.5 py-1.5 text-xs font-semibold"
                >
                  <option value="">Any spice</option>
                  <option value="2">Mild (≤2)</option>
                  <option value="3">Medium (≤3)</option>
                </select>
                <select
                  aria-label="Sort dishes"
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value)}
                  className="rounded-xl border border-[#DFD6C7] bg-white px-2.5 py-1.5 text-xs font-semibold"
                >
                  <option value="rating">Top Rated</option>
                  <option value="price_asc">Price: Low to High</option>
                  <option value="price_desc">Price: High to Low</option>
                  <option value="eta">Fastest ETA</option>
                </select>
              </div>

              <p className="text-xs font-semibold text-stone-500">
                Showing {dishes.length} of {totalDishes} dishes
              </p>

              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {dishes.map((dish) => (
                  <DishCard
                    key={dish.id}
                    dish={dish}
                    onAdd={(d) => void addToCart(d.id, 1, false)}
                  />
                ))}
              </div>
            </div>

            <aside className="xl:sticky xl:top-6">
              <CartPanel />
            </aside>
          </div>
        )}
      </div>
    </AppShell>
  );
}
