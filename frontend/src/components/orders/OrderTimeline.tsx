import React from "react";
import { Check, XCircle, Clock } from "lucide-react";
import type { Order } from "@/lib/types";
import { ORDER_STEPS } from "@/lib/format";

export function OrderTimeline({ order }: { order: Order }) {
  const cancelled = order.status === "CANCELLED";
  const currentIdx = ORDER_STEPS.findIndex((s) => s.key === order.status);

  if (cancelled) {
    return (
      <div className="flex items-center gap-3 rounded-2xl bg-rose-50 border border-rose-200 px-4 py-3.5 text-rose-800">
        <XCircle className="h-5 w-5 shrink-0" />
        <div>
          <p className="text-sm font-bold">Order Cancelled</p>
          <p className="text-xs text-rose-700 mt-0.5">
            {order.events[order.events.length - 1]?.message || "This order was cancelled."}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="py-2">
      <ol className="grid grid-cols-5 gap-2">
        {ORDER_STEPS.map((step, idx) => {
          const done = idx < currentIdx || order.status === "DELIVERED";
          const active = idx === currentIdx && order.status !== "DELIVERED";
          return (
            <li key={step.key} className="flex flex-col items-center text-center gap-2">
              <div
                className={`h-8 w-8 rounded-full flex items-center justify-center text-xs font-bold border-2 transition-all ${
                  done
                    ? "bg-emerald-600 border-emerald-600 text-white"
                    : active
                    ? "bg-[#F04E23] border-[#F04E23] text-white pulse-accent"
                    : "bg-white border-stone-200 text-stone-400"
                }`}
              >
                {done ? <Check className="h-4 w-4" /> : active ? <Clock className="h-3.5 w-3.5" /> : idx + 1}
              </div>
              <span
                className={`text-[11px] font-semibold leading-tight ${
                  done ? "text-emerald-700" : active ? "text-[#F04E23]" : "text-stone-400"
                }`}
              >
                {step.label}
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
