import React from "react";
import Link from "next/link";
import { Star, Clock, MapPin, ShieldAlert } from "lucide-react";
import type { Restaurant } from "@/lib/types";
import { formatINR, getCuisineEmoji, getCuisineGradient } from "@/lib/format";

export function RestaurantCard({ restaurant }: { restaurant: Restaurant }) {
  return (
    <Link
      href={`/restaurants/${restaurant.id}`}
      className="card-surface overflow-hidden group flex flex-col transition-all duration-200 hover:-translate-y-0.5 hover:shadow-lift"
    >
      <div
        className={`relative h-28 bg-gradient-to-br ${getCuisineGradient(
          restaurant.cuisine
        )} flex items-center justify-between px-5`}
      >
        <span className="text-5xl transition-transform duration-200 group-hover:scale-110" aria-hidden="true">
          {getCuisineEmoji(restaurant.cuisine)}
        </span>
        <div className="flex flex-col items-end gap-1.5">
          <span
            className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide ${
              restaurant.is_open
                ? "bg-emerald-600 text-white"
                : "bg-stone-700 text-stone-100"
            }`}
          >
            {restaurant.is_open ? "Open" : "Closed"}
          </span>
          <span className="inline-flex items-center gap-1 rounded-full bg-white/90 px-2 py-0.5 text-xs font-bold text-stone-900 shadow-sm">
            <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
            {restaurant.rating.toFixed(1)}
          </span>
        </div>
      </div>

      <div className="p-4 flex-1 flex flex-col gap-2">
        <div className="flex items-start justify-between gap-2">
          <div>
            <h3 className="text-base font-bold text-stone-900 group-hover:text-[#F04E23] transition-colors">
              {restaurant.name}
            </h3>
            <p className="text-xs font-medium text-stone-500">
              {restaurant.cuisine} · {restaurant.city} · {"₹".repeat(restaurant.price_band)}
            </p>
          </div>
          <span className="text-[11px] font-mono text-stone-400">{restaurant.id}</span>
        </div>

        <p className="text-xs text-stone-600 line-clamp-2">{restaurant.description}</p>

        {restaurant.description_flagged && (
          <p className="inline-flex items-center gap-1.5 text-[11px] font-medium text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-2 py-1">
            <ShieldAlert className="h-3.5 w-3.5 shrink-0" />
            Untrusted promo text filtered by safety guardrail
          </p>
        )}

        <div className="mt-auto pt-2 flex items-center justify-between text-xs text-stone-600 border-t border-[#F0EAE0]">
          <span className="inline-flex items-center gap-1 font-medium">
            <Clock className="h-3.5 w-3.5 text-[#F04E23]" />
            {restaurant.eta_minutes} min
          </span>
          <span className="inline-flex items-center gap-1">
            <MapPin className="h-3.5 w-3.5 text-stone-400" />
            {restaurant.distance_km} km
          </span>
          <span className="font-semibold text-stone-800">
            {restaurant.min_price ? `From ${formatINR(restaurant.min_price)}` : "Menu"}
          </span>
        </div>
      </div>
    </Link>
  );
}
