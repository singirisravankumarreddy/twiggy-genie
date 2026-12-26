"use client";

import React from "react";
import Link from "next/link";
import { ShoppingBag, Minus, Plus, Trash2, Clock, AlertTriangle, ArrowRight } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { VegIndicator } from "@/components/ui/FoodBadges";
import { formatINRPrecise } from "@/lib/format";

export function CartPanel({ onPreviewClick }: { onPreviewClick?: () => void }) {
  const { cart, updateCartQty, clearCart } = useApp();

  if (!cart || cart.items.length === 0) {
    return (
      <section aria-label="Shopping cart" className="card-surface p-5 flex flex-col items-center text-center">
        <div className="h-12 w-12 rounded-2xl bg-[#FAF6F0] flex items-center justify-center mb-3 text-stone-400">
          <ShoppingBag className="h-6 w-6" />
        </div>
        <h2 className="text-sm font-bold text-stone-900">Your cart is empty</h2>
        <p className="text-xs text-stone-500 mt-1 max-w-[220px]">
          Ask TwiggyGenie for a meal or tap Add on any restaurant dish to begin.
        </p>
      </section>
    );
  }

  return (
    <section aria-label="Shopping cart" className="card-surface p-4 flex flex-col gap-3">
      <div className="flex items-start justify-between gap-2 pb-2.5 border-b border-[#ECE6DC]">
        <div>
          <h2 className="text-sm font-extrabold text-stone-900 flex items-center gap-1.5">
            <ShoppingBag className="h-4 w-4 text-[#F04E23]" />
            Live Cart ({cart.item_count})
          </h2>
          <p className="text-xs text-stone-600 font-medium mt-0.5">{cart.restaurant_name}</p>
        </div>
        <button
          type="button"
          onClick={() => void clearCart()}
          className="text-xs text-stone-400 hover:text-rose-600 transition-colors p-1"
          title="Clear cart"
          aria-label="Clear cart"
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>

      <ul className="space-y-2.5 max-h-64 overflow-y-auto chat-scroll pr-1">
        {cart.items.map((item) => (
          <li
            key={item.dish_id}
            className="flex items-start justify-between gap-2 rounded-xl bg-[#FAF6F0] p-2.5"
          >
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <VegIndicator vegType={item.veg_type} />
                <span className="text-xs font-bold text-stone-900 truncate">{item.dish_name}</span>
              </div>
              <p className="text-[11px] text-stone-500 mt-0.5">
                {formatINRPrecise(item.unit_price)} each
              </p>
            </div>
            <div className="flex flex-col items-end gap-1.5 shrink-0">
              <div className="inline-flex items-center rounded-lg border border-[#E2DACD] bg-white">
                <button
                  type="button"
                  onClick={() => void updateCartQty(item.dish_id, item.quantity - 1)}
                  className="p-1 text-stone-600 hover:text-[#F04E23]"
                  aria-label={`Decrease quantity of ${item.dish_name}`}
                >
                  <Minus className="h-3 w-3" />
                </button>
                <span className="px-2 text-xs font-bold text-stone-900">{item.quantity}</span>
                <button
                  type="button"
                  onClick={() => void updateCartQty(item.dish_id, item.quantity + 1)}
                  className="p-1 text-stone-600 hover:text-[#F04E23]"
                  aria-label={`Increase quantity of ${item.dish_name}`}
                >
                  <Plus className="h-3 w-3" />
                </button>
              </div>
              <span className="text-xs font-bold text-stone-800">
                {formatINRPrecise(item.line_total)}
              </span>
            </div>
          </li>
        ))}
      </ul>

      {cart.eta_minutes > 0 && (
        <div className="flex items-center justify-between rounded-xl bg-emerald-50 border border-emerald-200 px-3 py-2 text-xs text-emerald-800 font-medium">
          <span className="inline-flex items-center gap-1.5">
            <Clock className="h-3.5 w-3.5" /> Estimated delivery
          </span>
          <span className="font-bold">~{cart.eta_minutes} mins</span>
        </div>
      )}

      {(cart.requires_high_value_confirm || cart.budget_warning) && (
        <div className="flex items-start gap-2 rounded-xl bg-amber-50 border border-amber-200 px-3 py-2 text-[11px] text-amber-900">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5 text-amber-600" />
          <span>
            {cart.requires_high_value_confirm
              ? "Order exceeds ₹2,000. Renewed explicit confirmation will be required at checkout."
              : cart.budget_warning}
          </span>
        </div>
      )}

      <dl className="space-y-1 text-xs border-t border-[#ECE6DC] pt-2.5 text-stone-600">
        <div className="flex justify-between">
          <dt>Subtotal</dt>
          <dd className="font-medium text-stone-900">{formatINRPrecise(cart.subtotal)}</dd>
        </div>
        <div className="flex justify-between">
          <dt>Delivery fee</dt>
          <dd className="font-medium text-stone-900">
            {cart.delivery_fee === 0 ? "FREE" : formatINRPrecise(cart.delivery_fee)}
          </dd>
        </div>
        <div className="flex justify-between">
          <dt>Taxes (GST 5%)</dt>
          <dd className="font-medium text-stone-900">{formatINRPrecise(cart.tax)}</dd>
        </div>
        <div className="flex justify-between text-sm font-extrabold text-stone-900 pt-1.5 border-t border-dashed border-[#D6CDC0]">
          <dt>Total</dt>
          <dd>{formatINRPrecise(cart.total)}</dd>
        </div>
      </dl>

      {onPreviewClick ? (
        <button
          type="button"
          onClick={onPreviewClick}
          className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#F04E23] px-4 py-2.5 text-sm font-bold text-white hover:bg-[#D93E16] transition-colors"
        >
          Preview Order <ArrowRight className="h-4 w-4" />
        </button>
      ) : (
        <Link
          href="/checkout"
          className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#F04E23] px-4 py-2.5 text-sm font-bold text-white hover:bg-[#D93E16] transition-colors"
        >
          Preview & Confirm <ArrowRight className="h-4 w-4" />
        </Link>
      )}
    </section>
  );
}
