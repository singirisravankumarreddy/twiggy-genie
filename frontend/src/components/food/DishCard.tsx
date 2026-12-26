"use client";

import React from "react";
import { Clock, Star, Plus, AlertTriangle, ShieldAlert } from "lucide-react";
import type { Dish } from "@/lib/types";
import { VegIndicator, SpiceMeter } from "@/components/ui/FoodBadges";
import { formatAllergenLabel, formatINR, getCuisineEmoji, getCuisineGradient } from "@/lib/format";

interface DishCardProps {
  dish: Dish;
  onAdd?: (dish: Dish) => void;
  busy?: boolean;
  compact?: boolean;
}

export function DishCard({ dish, onAdd, busy = false, compact = false }: DishCardProps) {
  const blocked = dish.diet_compatible === false || dish.allergen_safe === false;
  const closed = dish.restaurant_is_open === false;
  const allergens = dish.allergens;

  return (
    <article
      className={`card-surface overflow-hidden flex flex-col transition-all duration-200 hover:shadow-lift ${
        blocked ? "opacity-80 border-rose-200 bg-rose-50/20" : ""
      }`}
    >
      {!compact && (
        <div
          className={`relative h-24 bg-gradient-to-br ${getCuisineGradient(
            dish.restaurant_cuisine || dish.name
          )} flex items-center justify-between px-4`}
        >
          <span className="text-4xl select-none" aria-hidden="true">
            {getCuisineEmoji(dish.restaurant_cuisine || dish.name)}
          </span>
          <div className="flex flex-col items-end gap-1">
            <span className="inline-flex items-center gap-1 rounded-full bg-white/90 px-2 py-0.5 text-xs font-bold text-stone-800 shadow-sm">
              <Star className="h-3 w-3 fill-amber-400 text-amber-400" />
              {dish.rating.toFixed(1)}
            </span>
            {dish.eta_minutes != null && (
              <span className="inline-flex items-center gap-1 rounded-full bg-stone-900/80 px-2 py-0.5 text-[11px] font-medium text-white">
                <Clock className="h-3 w-3" />
                {dish.eta_minutes}m
              </span>
            )}
          </div>
        </div>
      )}

      <div className="p-3.5 flex-1 flex flex-col gap-2">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <VegIndicator vegType={dish.veg_type} jainFriendly={dish.jain_friendly} />
              <span className="text-[10px] font-mono text-stone-400">{dish.id}</span>
            </div>
            <h3 className="text-sm font-bold text-stone-900 leading-snug line-clamp-2">
              {dish.name}
            </h3>
            {dish.restaurant_name && (
              <p className="text-xs text-stone-500 truncate mt-0.5">{dish.restaurant_name}</p>
            )}
          </div>
          <span className="text-sm font-extrabold text-stone-900 shrink-0">
            {formatINR(dish.price)}
          </span>
        </div>

        <div className="flex items-center justify-between gap-2 text-xs text-stone-500">
          <SpiceMeter level={dish.spice_level} />
          {compact && dish.eta_minutes != null && (
            <span className="inline-flex items-center gap-1 text-[11px]">
              <Clock className="h-3 w-3" /> {dish.eta_minutes}m
            </span>
          )}
        </div>

        <div className="flex flex-wrap gap-1 mt-auto pt-1">
          {allergens === null ? (
            <span className="inline-flex items-center gap-1 rounded-md bg-amber-50 border border-amber-200 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
              <AlertTriangle className="h-3 w-3" /> Allergens unknown
            </span>
          ) : allergens.length === 0 ? (
            <span className="rounded-md bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700">
              No listed allergens
            </span>
          ) : (
            allergens.map((alg) => (
              <span
                key={alg}
                className="rounded-md bg-stone-100 border border-stone-200 px-1.5 py-0.5 text-[10px] font-medium text-stone-600"
              >
                {formatAllergenLabel(alg)}
              </span>
            ))
          )}
        </div>

        {blocked && dish.safety_note && (
          <p className="flex items-start gap-1 text-[11px] text-rose-700 bg-rose-50 border border-rose-200 rounded-lg px-2 py-1">
            <ShieldAlert className="h-3.5 w-3.5 shrink-0 mt-0.5" />
            <span>{dish.safety_note}</span>
          </p>
        )}

        {onAdd && (
          <button
            type="button"
            disabled={busy || closed}
            onClick={() => onAdd(dish)}
            className={`mt-1 w-full inline-flex items-center justify-center gap-1.5 rounded-xl px-3 py-2 text-xs font-bold transition-colors ${
              closed
                ? "bg-stone-100 text-stone-400 cursor-not-allowed"
                : blocked
                ? "bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100"
                : "bg-[#F04E23] text-white hover:bg-[#D93E16]"
            }`}
          >
            <Plus className="h-3.5 w-3.5" />
            {closed ? "Restaurant Closed" : blocked ? "Check Safety / Add" : "Add to Cart"}
          </button>
        )}
      </div>
    </article>
  );
}
