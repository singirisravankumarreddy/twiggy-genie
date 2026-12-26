"use client";

import React, { useEffect, useState } from "react";
import { KeyRound, Copy, Check, Trash2, PlugZap, Plus } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { useApp } from "@/components/providers/AppProvider";
import { getMcpEndpointUrl, apiFetch } from "@/lib/api";
import type { ApiTokenSummary } from "@/lib/types";

export default function SettingsPage() {
  const { user, pushToast } = useApp();
  const [tokens, setTokens] = useState<ApiTokenSummary[]>([]);
  const [label, setLabel] = useState("Claude Desktop");
  const [newToken, setNewToken] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [mcpUrl, setMcpUrl] = useState("/mcp");

  useEffect(() => {
    setMcpUrl(getMcpEndpointUrl());
  }, []);

  const loadTokens = async () => {
    if (!user) return;
    try {
      const list = await apiFetch<ApiTokenSummary[]>("/api/auth/tokens");
      setTokens(list);
    } catch {
      setTokens([]);
    }
  };

  useEffect(() => {
    void loadTokens();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  const copyText = async (text: string, key: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedKey(key);
    pushToast("Copied to clipboard!", "success");
    setTimeout(() => setCopiedKey(null), 2000);
  };

  const handleCreateToken = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiFetch<{ token: string; token_info: ApiTokenSummary }>("/api/auth/tokens", {
        method: "POST",
        body: JSON.stringify({ label, ttl_hours: 720 }),
      });
      setNewToken(res.token);
      setTokens((prev) => [res.token_info, ...prev]);
      pushToast("MCP bearer token generated!", "success");
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Could not create token.", "error");
    }
  };

  const handleRevoke = async (id: string) => {
    try {
      await apiFetch(`/api/auth/tokens/${id}`, { method: "DELETE" });
      setTokens((prev) => prev.filter((t) => t.id !== id));
      pushToast("Token revoked.", "info");
    } catch {
      pushToast("Failed to revoke token.", "error");
    }
  };

  const mcpSnippet = JSON.stringify(
    {
      mcpServers: {
        "twiggy-genie": {
          url: mcpUrl,
          headers: {
            Authorization: `Bearer ${newToken || "<YOUR_BEARER_TOKEN>"}`,
          },
        },
      },
    },
    null,
    2
  );

  return (
    <AppShell>
      <div className="max-w-4xl mx-auto space-y-6">
        <header>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-stone-900">
            Settings & External MCP Setup
          </h1>
          <p className="text-sm text-stone-600 mt-1">
            Connect Claude Desktop, Cursor, ChatGPT, or MCP Inspector directly to your TwiggyGenie account.
          </p>
        </header>

        {/* Endpoint Summary */}
        <section className="card-surface p-5 space-y-3">
          <h2 className="text-base font-extrabold text-stone-900 flex items-center gap-2">
            <PlugZap className="h-4 w-4 text-[#F04E23]" /> Remote MCP Endpoint (Streamable HTTP)
          </h2>
          <div className="flex flex-wrap items-center gap-2 rounded-xl bg-[#FAF6F0] border border-[#E6DFD3] px-3.5 py-2.5">
            <code className="text-sm font-mono font-semibold text-stone-800 flex-1 break-all">
              {mcpUrl}
            </code>
            <button
              type="button"
              onClick={() => void copyText(mcpUrl, "endpoint")}
              className="inline-flex items-center gap-1 rounded-lg bg-white border border-[#DFD6C7] px-2.5 py-1.5 text-xs font-bold text-stone-700 hover:bg-stone-50"
            >
              {copiedKey === "endpoint" ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
              Copy URL
            </button>
          </div>
          <p className="text-xs text-stone-600">
            Available tools:{" "}
            <code className="font-mono">
              search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order
            </code>
          </p>
        </section>

        {/* Token Manager */}
        <section className="card-surface p-5 space-y-4">
          <h2 className="text-base font-extrabold text-stone-900 flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-[#F04E23]" /> Personal MCP Bearer Tokens
          </h2>

          {!user ? (
            <p className="text-sm text-stone-500">Log in to generate and manage personal MCP tokens.</p>
          ) : (
            <>
              <form onSubmit={handleCreateToken} className="flex flex-wrap gap-2">
                <input
                  type="text"
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                  placeholder="Token label (e.g. Claude Desktop)"
                  className="flex-1 min-w-[200px] rounded-xl border border-[#DFD6C7] bg-white px-3.5 py-2 text-sm"
                  required
                />
                <button
                  type="submit"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#F04E23] px-4 py-2 text-sm font-bold text-white hover:bg-[#D93E16]"
                >
                  <Plus className="h-4 w-4" /> Generate Token
                </button>
              </form>

              {newToken && (
                <div className="rounded-xl bg-emerald-50 border border-emerald-300 p-3.5 space-y-2">
                  <p className="text-xs font-bold text-emerald-900">
                    Copy this token now — for security, it will never be shown again!
                  </p>
                  <div className="flex items-center gap-2">
                    <code className="flex-1 font-mono text-xs bg-white rounded-lg border border-emerald-200 px-3 py-2 break-all">
                      {newToken}
                    </code>
                    <button
                      type="button"
                      onClick={() => void copyText(newToken, "token")}
                      className="rounded-lg bg-emerald-700 px-3 py-2 text-xs font-bold text-white hover:bg-emerald-800"
                    >
                      {copiedKey === "token" ? "Copied!" : "Copy"}
                    </button>
                  </div>
                </div>
              )}

              <ul className="divide-y divide-[#ECE6DC]">
                {tokens.map((tok) => (
                  <li key={tok.id} className="py-2.5 flex items-center justify-between gap-3 text-sm">
                    <div>
                      <p className="font-bold text-stone-900">{tok.label}</p>
                      <p className="text-xs font-mono text-stone-500">
                        {tok.token_prefix}•••••••• · Expires {new Date(tok.expires_at).toLocaleDateString("en-IN")}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => void handleRevoke(tok.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs font-bold text-rose-700 hover:bg-rose-100"
                    >
                      <Trash2 className="h-3.5 w-3.5" /> Revoke
                    </button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>

        {/* Client Config Snippet */}
        <section className="card-surface p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-extrabold text-stone-900">
              MCP Client JSON Configuration
            </h2>
            <button
              type="button"
              onClick={() => void copyText(mcpSnippet, "snippet")}
              className="inline-flex items-center gap-1 rounded-lg border border-[#DFD6C7] bg-white px-2.5 py-1.5 text-xs font-bold text-stone-700 hover:bg-[#FAF6F0]"
            >
              {copiedKey === "snippet" ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
              Copy JSON
            </button>
          </div>
          <pre className="rounded-xl bg-stone-950 text-stone-100 p-4 text-xs font-mono overflow-x-auto leading-relaxed">
            {mcpSnippet}
          </pre>
        </section>
      </div>
    </AppShell>
  );
}
