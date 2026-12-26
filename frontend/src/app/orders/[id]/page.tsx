"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, Radio, XCircle, MapPin, Clock } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { OrderTimeline } from "@/components/orders/OrderTimeline";
import { useApp } from "@/components/providers/AppProvider";
import { API_BASE_URL, apiFetch, getStoredToken } from "@/lib/api";
import type { Order } from "@/lib/types";
import { formatINRPrecise } from "@/lib/format";

export default function OrderDetailPage() {
  const params = useParams<{ id: string }>();
  const orderId = params.id;
  const router = useRouter();
  const { user, authLoading, pushToast } = useApp();

  const [order, setOrder] = useState<Order | null>(null);
  const [liveConnected, setLiveConnected] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
    }
  }, [authLoading, user, router]);

  useEffect(() => {
    if (!user || !orderId) return;
    const token = getStoredToken();
    if (!token) return;

    // Initial REST fetch
    apiFetch<Order>(`/api/orders/${orderId}`)
      .then((res) => setOrder(res))
      .catch((err) => setError(err instanceof Error ? err.message : "Order not found."));

    // Real-time SSE tracking stream (G3)
    const url = `${API_BASE_URL}/api/orders/${orderId}/stream?token=${encodeURIComponent(token)}`;
    const es = new EventSource(url);
    es.onopen = () => setLiveConnected(true);
    es.addEventListener("order", (ev) => {
      try {
        const updated = JSON.parse((ev as MessageEvent).data) as Order;
        setOrder(updated);
      } catch {
        // ignore parse errors
      }
    });
    es.addEventListener("done", () => {
      setLiveConnected(false);
      es.close();
    });
    es.onerror = () => {
      setLiveConnected(false);
    };

    return () => {
      es.close();
    };
  }, [user, orderId]);

  const handleCancel = async () => {
    if (!order) return;
    setCancelling(true);
    try {
      const updated = await apiFetch<Order>(`/api/orders/${order.id}/cancel`, {
        method: "POST",
        body: JSON.stringify({ reason: "Cancelled by user from tracking page" }),
      });
      setOrder(updated);
      pushToast("Order cancelled.", "info");
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Could not cancel order.", "error");
    } finally {
      setCancelling(false);
    }
  };

  return (
    <AppShell>
      <div className="max-w-4xl mx-auto space-y-6">
        <Link
          href="/orders"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-stone-600 hover:text-stone-900"
        >
          <ArrowLeft className="h-4 w-4" /> Back to orders
        </Link>

        {error ? (
          <div className="card-surface p-8 text-center text-rose-700 text-sm">{error}</div>
        ) : !order ? (
          <div className="h-64 rounded-2xl skeleton-shimmer" />
        ) : (
          <>
            <section className="card-surface p-6 space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-stone-500">{order.id}</span>
                    {liveConnected && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[10px] font-bold text-emerald-700">
                        <Radio className="h-3 w-3 animate-pulse" /> LIVE SSE
                      </span>
                    )}
                  </div>
                  <h1 className="text-2xl font-extrabold text-stone-900 mt-1">
                    {order.restaurant_name}
                  </h1>
                  <p className="text-xs text-stone-600 flex flex-wrap items-center gap-3 mt-1">
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5 text-[#F04E23]" /> {order.delivery_address}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3.5 w-3.5 text-stone-400" /> ETA ~{order.eta_minutes} min
                    </span>
                  </p>
                </div>

                {order.can_cancel && (
                  <button
                    type="button"
                    disabled={cancelling}
                    onClick={() => void handleCancel()}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-bold text-rose-700 hover:bg-rose-100 disabled:opacity-50"
                  >
                    <XCircle className="h-4 w-4" />
                    {cancelling ? "Cancelling..." : "Cancel Order"}
                  </button>
                )}
              </div>

              <OrderTimeline order={order} />
            </section>

            <div className="grid md:grid-cols-2 gap-5">
              <section className="card-surface p-5 space-y-3">
                <h2 className="text-sm font-extrabold text-stone-900">Order Items</h2>
                <ul className="space-y-2 text-sm">
                  {order.items.map((it) => (
                    <li key={it.dish_id} className="flex justify-between gap-2 text-stone-700">
                      <span>{it.dish_name} × {it.quantity}</span>
                      <span className="font-semibold text-stone-900">{formatINRPrecise(it.line_total)}</span>
                    </li>
                  ))}
                </ul>
                <dl className="border-t border-[#ECE6DC] pt-3 space-y-1 text-xs text-stone-600">
                  <div className="flex justify-between">
                    <dt>Subtotal</dt>
                    <dd>{formatINRPrecise(order.subtotal)}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt>Delivery</dt>
                    <dd>{order.delivery_fee === 0 ? "FREE" : formatINRPrecise(order.delivery_fee)}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt>GST (5%)</dt>
                    <dd>{formatINRPrecise(order.tax)}</dd>
                  </div>
                  <div className="flex justify-between text-sm font-extrabold text-stone-900 pt-1.5 border-t border-dashed border-[#D6CDC0]">
                    <dt>Total Paid</dt>
                    <dd>{formatINRPrecise(order.total)}</dd>
                  </div>
                </dl>
              </section>

              <section className="card-surface p-5 space-y-3">
                <h2 className="text-sm font-extrabold text-stone-900">Live Activity Log</h2>
                <ol className="space-y-3">
                  {order.events.map((ev, i) => (
                    <li key={i} className="border-l-2 border-[#F04E23]/40 pl-3">
                      <p className="text-xs font-bold text-stone-900">
                        {ev.status.replace(/_/g, " ")}
                      </p>
                      <p className="text-xs text-stone-600">{ev.message}</p>
                      <p className="text-[10px] text-stone-400 mt-0.5">
                        {new Date(ev.created_at).toLocaleTimeString("en-IN")}
                      </p>
                    </li>
                  ))}
                </ol>
              </section>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
