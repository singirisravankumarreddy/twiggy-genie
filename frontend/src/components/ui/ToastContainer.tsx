"use client";

import React from "react";
import { CheckCircle2, AlertCircle, Info, X } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";

export function ToastContainer() {
  const { toasts, dismissToast } = useApp();
  if (!toasts.length) return null;

  return (
    <aside
      aria-label="Notifications"
      className="fixed bottom-5 right-5 z-50 flex flex-col gap-2.5 max-w-sm w-full pointer-events-none px-4 sm:px-0"
    >
      {toasts.map((toast) => {
        const styles =
          toast.variant === "success"
            ? "bg-emerald-950 text-emerald-50 border-emerald-800"
            : toast.variant === "error"
            ? "bg-rose-950 text-rose-50 border-rose-800"
            : "bg-stone-900 text-stone-50 border-stone-700";
        const Icon =
          toast.variant === "success"
            ? CheckCircle2
            : toast.variant === "error"
            ? AlertCircle
            : Info;

        return (
          <div
            key={toast.id}
            role="status"
            className={`pointer-events-auto animate-fade-up flex items-start gap-2.5 rounded-xl border px-3.5 py-3 shadow-lift text-sm ${styles}`}
          >
            <Icon className="h-4 w-4 shrink-0 mt-0.5" />
            <p className="flex-1 leading-snug">{toast.message}</p>
            <button
              type="button"
              onClick={() => dismissToast(toast.id)}
              className="opacity-70 hover:opacity-100 transition-opacity"
              aria-label="Dismiss notification"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        );
      })}
    </aside>
  );
}
