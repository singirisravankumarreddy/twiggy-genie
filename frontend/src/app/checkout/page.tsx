"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ShieldCheck,
  AlertTriangle,
  CheckCircle2,
  Clock,
  MapPin,
  ShoppingBag,
  RefreshCw,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { CartPanel } from "@/components/food/CartPanel";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import type { Order, OrderPreview } from "@/lib/types";
import { formatINRPrecise } from "@/lib/format";

export default function CheckoutPage() {
  const router = useRouter();
  const { user, authLoading, cart, refreshCart, pushToast } = useApp();

  const [address, setAddress] = useState("");
  const [notes, setNotes] = useState("");
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [highValueAck, setHighValueAck] = useState(false);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [placing, setPlacing] = useState(false);

  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
    } else if (user && !address) {
      setAddress(user.address || `Central ${user.city}`);
    }
  }, [authLoading, user, address, router]);

  // Reset preview whenever cart version changes (backend also invalidates confirmation ID)
  useEffect(() => {
    setPreview(null);
    setHighValueAck(false);
  }, [cart?.version]);

  const generatePreview = async () => {
    setLoadingPreview(true);
    try {
      const res = await apiFetch<OrderPreview>("/api/cart/preview", {
        method: "POST",
        body: JSON.stringify({
          delivery_address: address,
          high_value_confirmed: false,
        }),
      });
      setPreview(res);
      pushToast("Order preview ready. Please review and confirm.", "info");
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Could not generate preview.", "error");
    } finally {
      setLoadingPreview(false);
    }
  };

  const handlePlaceOrder = async () => {
    if (!preview) return;
    if (preview.requires_high_value_confirm && !highValueAck) {
      pushToast("Please confirm the high-value order checkbox (> ₹2,000).", "error");
      return;
    }
    setPlacing(true);
    try {
      const order = await apiFetch<Order>("/api/orders", {
        method: "POST",
        body: JSON.stringify({
          confirmation_id: preview.confirmation_id,
          high_value_confirmed: highValueAck,
          notes,
        }),
      });
      await refreshCart();
      pushToast(`Order ${order.id} placed successfully!`, "success");
      router.push(`/orders/${order.id}`);
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Order placement failed.", "error");
      setPreview(null);
    } finally {
      setPlacing(false);
    }
  };

  return (
    <AppShell>
      <div className="max-w-5xl mx-auto space-y-6">
        <header>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-stone-900">
            Cart Preview & Safe Confirmation
          </h1>
          <p className="text-sm text-stone-600 mt-1">
            Every order requires a valid server-minted <code className="font-mono text-xs bg-[#F7F2EA] px-1.5 py-0.5 rounded">confirmation_id</code> from <code className="font-mono text-xs bg-[#F7F2EA] px-1.5 py-0.5 rounded">preview_order</code>.
          </p>
        </header>

        {!cart || cart.items.length === 0 ? (
          <div className="card-surface p-12 text-center space-y-4">
            <ShoppingBag className="h-10 w-10 text-stone-300 mx-auto" />
            <h2 className="text-lg font-bold text-stone-900">Your cart is empty</h2>
            <p className="text-sm text-stone-500">Add dishes via Genie Chat or explore restaurants first.</p>
            <div className="flex justify-center gap-3">
              <Link href="/chat" className="rounded-xl bg-[#F04E23] px-5 py-2.5 text-sm font-bold text-white hover:bg-[#D93E16]">
                Open Genie Chat
              </Link>
              <Link href="/restaurants" className="rounded-xl border border-[#DFD6C7] px-5 py-2.5 text-sm font-bold text-stone-700 hover:bg-[#F7F2EA]">
                Browse Restaurants
              </Link>
            </div>
          </div>
        ) : (
          <div className="grid lg:grid-cols-[minmax(0,1fr)_360px] gap-6 items-start">
            <div className="space-y-5">
              {/* Delivery Details */}
              <section className="card-surface p-5 space-y-4">
                <h2 className="text-base font-extrabold text-stone-900 flex items-center gap-2">
                  <MapPin className="h-4 w-4 text-[#F04E23]" /> Delivery Details
                </h2>
                <div>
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
                  <label htmlFor="notes" className="block text-xs font-semibold text-stone-700 mb-1.5">
                    Delivery Instructions (optional)
                  </label>
                  <input
                    id="notes"
                    type="text"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Ring bell twice, leave at gate..."
                    className="w-full rounded-xl border border-[#DFD6C7] bg-white px-3.5 py-2.5 text-sm"
                  />
                </div>
                <button
                  type="button"
                  disabled={loadingPreview}
                  onClick={() => void generatePreview()}
                  className="inline-flex items-center gap-2 rounded-xl bg-stone-900 px-5 py-2.5 text-sm font-bold text-white hover:bg-stone-800 disabled:opacity-60"
                >
                  <RefreshCw className={`h-4 w-4 ${loadingPreview ? "animate-spin" : ""}`} />
                  {preview ? "Refresh Order Preview" : "Generate Order Preview"}
                </button>
              </section>

              {/* Preview Confirmation Card */}
              {preview && (
                <section className="preview-card p-6 space-y-4 animate-fade-up">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-emerald-700">
                        <ShieldCheck className="h-4 w-4" /> Safety Guardrails Verified
                      </span>
                      <h2 className="text-lg font-extrabold text-stone-900 mt-1">
                        Confirm order from {preview.restaurant_name}
                      </h2>
                      <p className="text-xs text-stone-600 mt-0.5 flex items-center gap-1.5">
                        <Clock className="h-3.5 w-3.5 text-[#F04E23]" />
                        ETA ~{preview.eta_minutes} mins · Delivering to {preview.delivery_address}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-2xl font-extrabold text-stone-900">
                        {formatINRPrecise(preview.total)}
                      </p>
                      <p className="text-[11px] font-mono text-stone-500">{preview.confirmation_id}</p>
                    </div>
                  </div>

                  {preview.warnings.length > 0 && (
                    <div className="space-y-2">
                      {preview.warnings.map((w, i) => (
                        <div
                          key={i}
                          className="flex items-start gap-2 rounded-xl bg-amber-50 border border-amber-300 p-3 text-xs text-amber-900"
                        >
                          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-600" />
                          <span>{w}</span>
                        </div>
                      ))}
                    </div>
                  )}

                  {preview.requires_high_value_confirm && (
                    <label className="flex items-start gap-2.5 rounded-xl bg-white border-2 border-amber-400 p-3 text-sm text-stone-800 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={highValueAck}
                        onChange={(e) => setHighValueAck(e.target.checked)}
                        className="mt-1 h-4 w-4 accent-[#F04E23]"
                      />
                      <span>
                        <strong>Renewed Confirmation Required:</strong> I explicitly confirm placing this high-value order exceeding ₹2,000 ({formatINRPrecise(preview.total)}).
                      </span>
                    </label>
                  )}

                  <button
                    type="button"
                    disabled={placing || (preview.requires_high_value_confirm && !highValueAck)}
                    onClick={() => void handlePlaceOrder()}
                    className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 px-5 py-3.5 text-sm font-bold text-white hover:bg-emerald-700 disabled:opacity-50 transition-colors"
                  >
                    <CheckCircle2 className="h-5 w-5" />
                    {placing ? "Placing order..." : `Confirm & Place Order (${formatINRPrecise(preview.total)})`}
                  </button>
                </section>
              )}
            </div>

            <CartPanel onPreviewClick={() => void generatePreview()} />
          </div>
        )}
      </div>
    </AppShell>
  );
}
