"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, getStoredToken, setStoredToken } from "@/lib/api";
import type { Cart, User } from "@/lib/types";

interface ToastItem {
  id: string;
  message: string;
  variant: "success" | "error" | "info";
}

interface AppContextValue {
  user: User | null;
  token: string | null;
  authLoading: boolean;
  cart: Cart | null;
  cartLoading: boolean;
  toasts: ToastItem[];
  setSession: (token: string, user: User) => void;
  updateUser: (user: User) => void;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  refreshCart: () => Promise<void>;
  setCartState: (cart: Cart | null) => void;
  addToCart: (dishId: string, quantity?: number, replaceCart?: boolean) => Promise<boolean>;
  updateCartQty: (dishId: string, quantity: number) => Promise<void>;
  clearCart: () => Promise<void>;
  pushToast: (message: string, variant?: "success" | "error" | "info") => void;
  dismissToast: (id: string) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [cart, setCart] = useState<Cart | null>(null);
  const [cartLoading, setCartLoading] = useState(false);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const pushToast = useCallback(
    (message: string, variant: "success" | "error" | "info" = "info") => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
      setToasts((prev) => [...prev.slice(-3), { id, message, variant }]);
      window.setTimeout(() => dismissToast(id), 4200);
    },
    [dismissToast]
  );

  const refreshCart = useCallback(async () => {
    if (!getStoredToken()) {
      setCart(null);
      return;
    }
    setCartLoading(true);
    try {
      const data = await apiFetch<Cart>("/api/cart");
      setCart(data);
    } catch {
      // Ignore silent cart fetch errors on expired token
    } finally {
      setCartLoading(false);
    }
  }, []);

  const refreshUser = useCallback(async () => {
    const stored = getStoredToken();
    if (!stored) {
      setUser(null);
      setToken(null);
      setCart(null);
      setAuthLoading(false);
      return;
    }
    try {
      const me = await apiFetch<User>("/api/auth/me");
      setUser(me);
      setToken(stored);
      await refreshCart();
    } catch {
      setStoredToken(null);
      setUser(null);
      setToken(null);
      setCart(null);
    } finally {
      setAuthLoading(false);
    }
  }, [refreshCart]);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const setSession = useCallback(
    (newToken: string, newUser: User) => {
      setStoredToken(newToken);
      setToken(newToken);
      setUser(newUser);
      void refreshCart();
    },
    [refreshCart]
  );

  const updateUser = useCallback((updated: User) => {
    setUser(updated);
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } catch {
      // Clear local session regardless
    }
    setStoredToken(null);
    setToken(null);
    setUser(null);
    setCart(null);
    pushToast("Signed out successfully.", "info");
  }, [pushToast]);

  const addToCart = useCallback(
    async (dishId: string, quantity = 1, replaceCart = false): Promise<boolean> => {
      if (!getStoredToken()) {
        pushToast("Please log in to add dishes to your cart.", "error");
        return false;
      }
      try {
        const updated = await apiFetch<Cart>("/api/cart/items", {
          method: "POST",
          body: JSON.stringify({ dish_id: dishId, quantity, replace_cart: replaceCart }),
        });
        setCart(updated);
        pushToast("Added to cart!", "success");
        return true;
      } catch (err) {
        const message = err instanceof Error ? err.message : "Could not add dish.";
        pushToast(message, "error");
        return false;
      }
    },
    [pushToast]
  );

  const updateCartQty = useCallback(
    async (dishId: string, quantity: number) => {
      try {
        const updated = await apiFetch<Cart>(`/api/cart/items/${dishId}`, {
          method: "PATCH",
          body: JSON.stringify({ quantity }),
        });
        setCart(updated);
      } catch (err) {
        pushToast(err instanceof Error ? err.message : "Failed to update cart.", "error");
      }
    },
    [pushToast]
  );

  const clearCart = useCallback(async () => {
    try {
      const updated = await apiFetch<Cart>("/api/cart", { method: "DELETE" });
      setCart(updated);
      pushToast("Cart cleared.", "info");
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Failed to clear cart.", "error");
    }
  }, [pushToast]);

  return (
    <AppContext.Provider
      value={{
        user,
        token,
        authLoading,
        cart,
        cartLoading,
        toasts,
        setSession,
        updateUser,
        logout,
        refreshUser,
        refreshCart,
        setCartState: setCart,
        addToCart,
        updateCartQty,
        clearCart,
        pushToast,
        dismissToast,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error("useApp must be used inside <AppProvider>");
  }
  return ctx;
}
