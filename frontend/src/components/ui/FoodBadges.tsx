import React from "react";
import { Flame } from "lucide-react";

export function VegIndicator({
  vegType,
  jainFriendly = false,
}: {
  vegType: "veg" | "egg" | "nonveg";
  jainFriendly?: boolean;
}) {
  const color =
    vegType === "veg"
      ? "border-emerald-700 text-emerald-700"
      : vegType === "egg"
      ? "border-amber-600 text-amber-600"
      : "border-rose-700 text-rose-700";
  const dot =
    vegType === "veg"
      ? "bg-emerald-700"
      : vegType === "egg"
      ? "bg-amber-600"
      : "bg-rose-700";
  const label =
    vegType === "veg" ? "Vegetarian" : vegType === "egg" ? "Eggetarian" : "Non-Vegetarian";

  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className={`inline-flex h-4 w-4 items-center justify-center rounded-[4px] border-[1.5px] ${color}`}
        title={label}
        aria-label={label}
      >
        <span className={`h-2 w-2 rounded-full ${dot}`} />
      </span>
      {jainFriendly && (
        <span className="rounded-full bg-teal-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-teal-800 border border-teal-200">
          Jain
        </span>
      )}
    </span>
  );
}

export function SpiceMeter({ level }: { level: number }) {
  const clamped = Math.max(0, Math.min(5, Math.round(level)));
  const label =
    clamped === 0
      ? "Mild / Sweet"
      : clamped <= 2
      ? "Mild"
      : clamped === 3
      ? "Medium"
      : "Spicy";

  return (
    <span
      className="inline-flex items-center gap-0.5 text-xs text-stone-500"
      title={`Spice level ${clamped} of 5 (${label})`}
      aria-label={`Spice level ${clamped} of 5`}
    >
      {[1, 2, 3, 4, 5].map((i) => (
        <Flame
          key={i}
          className={`h-3 w-3 ${
            i <= clamped ? "text-orange-500 fill-orange-500" : "text-stone-200"
          }`}
        />
      ))}
    </span>
  );
}
