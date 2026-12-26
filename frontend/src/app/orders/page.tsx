"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { PackageCheck, ArrowRight, Clock } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import type { Order } from "@/lib/types";
import { formatINRPrecise, formatRelativeTime } from "@/lib/format";

export default function OrdersPage() {
  const router = useRouter();
  const { user, authLoading } = useApp();
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
      return;
    }
    if (!user) return;
    apiFetch<{ orders: Order[] }>("/api/orders")
      .then((res) => setOrders(res.orders))
      .catch(() => setOrders([]))
      .finally(() => setLoading(false));
  }, [authLoading, user, router]);

  return (
    <AppShell>
      <div className="max-w-5xl mx-auto space-y-6">
        <header>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-stone-900">
            Your Orders
          </h1>
          <p className="text-sm text-stone-600 mt-1">
            Live order updates advance automatically from PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED.
          </p>
        </header>

        {loading ? (
          <div className="space-y-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <div key={i} className="h-28 rounded-2xl skeleton-shimmer" />
            ))}
          </div>
        ) : orders.length === 0 ? (
          <div className="card-surface p-12 text-center space-y-3">
            <PackageCheck className="h-10 w-10 text-stone-300 mx-auto" />
            <h2 className="text-base font-bold text-stone-900">No orders yet</h2>
            <p className="text-sm text-stone-500">Order your first safe meal with TwiggyGenie.</p>
            <Link href="/chat" className="inline-flex rounded-xl bg-[#F04E23] px-5 py-2.5 text-sm font-bold text-white hover:bg-[#D93E16]">
              Start Ordering
            </Link>
          </div>
        ) : (
          <div className="space-y-4">
            {orders.map((order) => (
              <Link
                key={order.id}
                href={`/orders/${order.id}`}
                className="card-surface p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:shadow-lift transition-shadow"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-stone-500">{order.id}</span>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                        order.status === "DELIVERED"
                          ? "bg-emerald-100 text-emerald-800"
                          : order.status === "CANCELLED"
                          ? "bg-rose-100 text-rose-800"
                          : "bg-[#FFF1EC] text-[#D93E16]"
                      }`}
                    >
                      {order.status.replace(/_/g, " ")}
                    </span>
                  </div>
                  <h2 className="text-base font-extrabold text-stone-900">{order.restaurant_name}</h2>
                  <p className="text-xs text-stone-600">
                    {order.items.map((it) => `${it.dish_name} × ${it.quantity}`).join(", ")}
                  </p>
                  <p className="text-[11px] text-stone-400 flex items-center gap-2 pt-0.5">
                    <span>{formatRelativeTime(order.created_at)}</span>
                    <span>·</span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3" /> ETA ~{order.eta_minutes} min
                    </span>
                  </p>
                </div>

                <div className="flex sm:flex-col items-center sm:items-end justify-between gap-2 shrink-0">
                  <span className="text-lg font-extrabold text-stone-900">
                    {formatINRPrecise(order.total)}
                  </span>
                  <span className="inline-flex items-center gap-1 text-xs font-bold text-[#F04E23]">
                    Track Live <ArrowRight className="h-3.5 w-3.5" />
                  </span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
