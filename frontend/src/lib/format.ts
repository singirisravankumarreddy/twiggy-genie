export function formatINR(amount: number): string {
  return `₹${Math.round(amount).toLocaleString("en-IN")}`;
}

export function formatINRPrecise(amount: number): string {
  const fixed = Number(amount || 0).toFixed(2);
  return `₹${fixed.endsWith(".00") ? fixed.slice(0, -3) : fixed}`;
}

export function formatDietLabel(diet: string): string {
  const map: Record<string, string> = {
    veg: "Vegetarian",
    jain: "Jain",
    eggetarian: "Eggetarian",
    nonveg: "Non-Veg",
  };
  return map[diet] || diet;
}

export function formatAllergenLabel(allergen: string): string {
  return allergen
    .replace(/_/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function formatRelativeTime(iso: string): string {
  const d = new Date(iso);
  const diffSec = Math.floor((Date.now() - d.getTime()) / 1000);
  if (diffSec < 60) return "Just now";
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

export function getCuisineGradient(cuisine: string): string {
  const key = cuisine.toLowerCase();
  if (key.includes("south")) return "from-emerald-100 via-lime-50 to-amber-50";
  if (key.includes("biryani")) return "from-amber-100 via-orange-50 to-rose-50";
  if (key.includes("north")) return "from-orange-100 via-amber-50 to-yellow-50";
  if (key.includes("chinese")) return "from-red-100 via-orange-50 to-amber-50";
  if (key.includes("dessert")) return "from-pink-100 via-rose-50 to-amber-50";
  if (key.includes("seafood")) return "from-sky-100 via-cyan-50 to-teal-50";
  if (key.includes("healthy")) return "from-green-100 via-emerald-50 to-teal-50";
  return "from-orange-100 via-rose-50 to-amber-50";
}

export function getCuisineEmoji(cuisine: string): string {
  const key = cuisine.toLowerCase();
  if (key.includes("south")) return "🥘";
  if (key.includes("biryani")) return "🍛";
  if (key.includes("north")) return "🫓";
  if (key.includes("chinese")) return "🍜";
  if (key.includes("dessert")) return "🍮";
  if (key.includes("seafood")) return "🦐";
  if (key.includes("healthy")) return "🥗";
  if (key.includes("street")) return "🌮";
  return "🍽️";
}

export const ALL_CITIES = [
  "Bengaluru",
  "Mumbai",
  "Delhi",
  "Hyderabad",
  "Pune",
  "Chennai",
];

export const ALL_ALLERGENS = [
  "peanut",
  "dairy",
  "gluten",
  "soy",
  "tree_nut",
  "egg",
  "shellfish",
];

export const ORDER_STEPS = [
  { key: "PLACED", label: "Placed" },
  { key: "ACCEPTED", label: "Accepted" },
  { key: "PREPARING", label: "Preparing" },
  { key: "OUT_FOR_DELIVERY", label: "On the way" },
  { key: "DELIVERED", label: "Delivered" },
] as const;
