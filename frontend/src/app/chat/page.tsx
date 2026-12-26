"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Send,
  Sparkles,
  Plus,
  Trash2,
  Mic,
  MicOff,
  CheckCircle2,
  AlertTriangle,
  MessageSquare,
  ShieldCheck,
  Volume2,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { CartPanel } from "@/components/food/CartPanel";
import { DishCard } from "@/components/food/DishCard";
import { ToolTracePanel } from "@/components/chat/ToolTracePanel";
import { useApp } from "@/components/providers/AppProvider";
import { API_BASE_URL, apiFetch, consumeSSE, getStoredToken } from "@/lib/api";
import type {
  Cart,
  ChatMessage,
  ContextualSuggestions,
  ConversationDetail,
  ConversationSummary,
  Dish,
  OrderPreview,
  ToolTrace,
} from "@/lib/types";
import { formatDietLabel, formatINR, formatINRPrecise } from "@/lib/format";

export default function ChatPage() {
  const router = useRouter();
  const { user, authLoading, setCartState, addToCart, pushToast } = useApp();

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [provider, setProvider] = useState<string>("gemini");
  const [suggestions, setSuggestions] = useState<ContextualSuggestions | null>(null);
  const [listening, setListening] = useState(false);
  const [highValueChecked, setHighValueChecked] = useState<Record<string, boolean>>({});
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
    }
  }, [authLoading, user, router]);

  const loadSidebarData = useCallback(async () => {
    if (!user) return;
    try {
      const [convs, sug, prov] = await Promise.all([
        apiFetch<ConversationSummary[]>("/api/chat/conversations"),
        apiFetch<ContextualSuggestions>("/api/recommendations/contextual"),
        apiFetch<{ provider: string }>("/api/chat/provider"),
      ]);
      setConversations(convs);
      setSuggestions(sug);
      setProvider(prov.provider);
    } catch {
      // Ignore transient errors
    }
  }, [user]);

  useEffect(() => {
    void loadSidebarData();
  }, [loadSidebarData]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, streaming]);

  const openConversation = async (id: string) => {
    try {
      const detail = await apiFetch<ConversationDetail>(`/api/chat/conversations/${id}`);
      setActiveConvId(detail.id);
      setMessages(detail.messages);
    } catch {
      pushToast("Could not load conversation.", "error");
    }
  };

  const handleDeleteConversation = async (id: string) => {
    try {
      await apiFetch(`/api/chat/conversations/${id}`, { method: "DELETE" });
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (activeConvId === id) {
        setActiveConvId(null);
        setMessages([]);
      }
      pushToast("Conversation deleted.", "info");
    } catch {
      pushToast("Could not delete conversation.", "error");
    }
  };

  const startNewChat = () => {
    setActiveConvId(null);
    setMessages([]);
  };

  const speakText = (text: string) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const cleaned = text.replace(/[*_`#]/g, "");
    const utter = new SpeechSynthesisUtterance(cleaned);
    utter.lang = "en-IN";
    window.speechSynthesis.speak(utter);
  };

  const toggleVoiceInput = () => {
    if (typeof window === "undefined") return;
    const SpeechRecognition =
      (window as unknown as Record<string, new () => SpeechRecognitionLike>).SpeechRecognition ||
      (window as unknown as Record<string, new () => SpeechRecognitionLike>).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      pushToast("Voice input is not supported in this browser.", "error");
      return;
    }
    if (listening) {
      setListening(false);
      return;
    }
    const recognition = new SpeechRecognition();
    recognition.lang = "en-IN";
    recognition.interimResults = false;
    recognition.onstart = () => setListening(true);
    recognition.onend = () => setListening(false);
    recognition.onerror = () => setListening(false);
    recognition.onresult = (event: SpeechRecognitionEventLike) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) {
        setInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
      }
    };
    recognition.start();
  };

  const sendMessage = async (
    textToSend: string,
    options?: { explicitConfirm?: boolean; highValueConfirm?: boolean; confirmationId?: string }
  ) => {
    const trimmed = textToSend.trim();
    if (!trimmed || streaming || !user) return;

    const userMsg: ChatMessage = {
      id: `local-u-${Date.now()}`,
      role: "user",
      content: trimmed,
      created_at: new Date().toISOString(),
    };
    const assistantTempId = `local-a-${Date.now()}`;
    const assistantMsg: ChatMessage = {
      id: assistantTempId,
      role: "assistant",
      content: "",
      tool_traces: [],
      cards: [],
      preview: null,
      created_at: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setInput("");
    setStreaming(true);

    try {
      const token = getStoredToken();
      const resp = await fetch(`${API_BASE_URL}/api/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          message: trimmed,
          conversation_id: activeConvId,
          explicit_confirm: options?.explicitConfirm || false,
          high_value_confirm: options?.highValueConfirm || false,
          confirmation_id: options?.confirmationId || null,
        }),
      });

      if (!resp.ok) {
        throw new Error(`Chat request failed (${resp.status})`);
      }

      await consumeSSE(resp, (event, data) => {
        if (event === "meta") {
          const cid = data.conversation_id as string | undefined;
          if (cid) setActiveConvId(cid);
          if (typeof data.provider === "string") setProvider(data.provider);
        } else if (event === "trace") {
          const trace = data as unknown as ToolTrace;
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantTempId
                ? { ...m, tool_traces: [...(m.tool_traces || []), trace] }
                : m
            )
          );
        } else if (event === "token") {
          const delta = (data.delta as string) || "";
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantTempId ? { ...m, content: m.content + delta } : m
            )
          );
        } else if (event === "cards") {
          const dishes = (data.dishes as Dish[]) || [];
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantTempId ? { ...m, cards: dishes } : m))
          );
        } else if (event === "preview") {
          const preview = data as unknown as OrderPreview;
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantTempId ? { ...m, preview } : m))
          );
        } else if (event === "cart") {
          setCartState(data as unknown as Cart);
        } else if (event === "error") {
          const errMsg = (data.message as string) || "An error occurred.";
          pushToast(errMsg, "error");
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantTempId ? { ...m, content: `Error: ${errMsg}` } : m
            )
          );
        }
      });

      void loadSidebarData();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to reach AI agent.";
      pushToast(msg, "error");
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantTempId ? { ...m, content: `Sorry, something went wrong: ${msg}` } : m
        )
      );
    } finally {
      setStreaming(false);
    }
  };

  const handleConfirmPreview = async (preview: OrderPreview) => {
    const needsHV = preview.requires_high_value_confirm;
    if (needsHV && !highValueChecked[preview.confirmation_id]) {
      pushToast("Please check the >₹2,000 confirmation box first.", "error");
      return;
    }
    await sendMessage("Yes, confirm and place the order.", {
      explicitConfirm: true,
      highValueConfirm: needsHV,
      confirmationId: preview.confirmation_id,
    });
  };

  if (authLoading || !user) {
    return (
      <AppShell>
        <div className="h-[70vh] flex items-center justify-center text-sm text-stone-500">
          Loading TwiggyGenie workspace...
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell>
      <div className="chat-workspace">
        {/* Left/Center Chat Column */}
        <section aria-label="AI Food Ordering Chat" className="card-surface flex flex-col overflow-hidden min-h-[540px]">
          {/* Chat Header */}
          <header className="flex flex-wrap items-center justify-between gap-3 border-b border-[#ECE6DC] bg-white px-4 py-3">
            <div className="flex items-center gap-2.5">
              <span className="h-9 w-9 rounded-xl bg-gradient-to-br from-[#F04E23] to-[#EA580C] text-white flex items-center justify-center shadow-sm">
                <Sparkles className="h-4 w-4" />
              </span>
              <div>
                <h1 className="text-sm font-extrabold text-stone-900">TwiggyGenie Concierge</h1>
                <p className="text-[11px] text-stone-500 flex items-center gap-1.5">
                  <ShieldCheck className="h-3 w-3 text-emerald-600" />
                  {formatDietLabel(user.diet)} · {user.city} · Engine:{" "}
                  <code className="font-mono text-stone-700">{provider}</code>
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={startNewChat}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#DFD6C7] bg-[#FAF6F0] px-3 py-1.5 text-xs font-semibold text-stone-700 hover:bg-[#F1EAE0] transition-colors"
              >
                <Plus className="h-3.5 w-3.5" /> New Chat
              </button>
              <Link
                href="/profile"
                className="hidden sm:inline-flex items-center rounded-xl border border-[#DFD6C7] px-3 py-1.5 text-xs font-semibold text-stone-700 hover:bg-[#FAF6F0]"
              >
                Budget: {formatINR(user.default_budget)}
              </Link>
            </div>
          </header>

          {/* Messages Stream */}
          <div ref={scrollRef} className="flex-1 overflow-y-auto chat-scroll p-4 sm:p-5 space-y-5 bg-[#FFFDF9]">
            {messages.length === 0 ? (
              <div className="max-w-2xl mx-auto py-8 text-center space-y-5">
                <div className="inline-flex items-center gap-1.5 rounded-full bg-[#FFF1EC] border border-[#FCD5C9] px-3 py-1 text-xs font-bold text-[#D93E16]">
                  {suggestions?.period || "Anytime"} picks in {user.city}
                </div>
                <h2 className="text-2xl sm:text-3xl font-extrabold text-stone-900 tracking-tight">
                  {suggestions?.greeting || `Hi ${user.full_name.split(" ")[0]}, what are you craving?`}
                </h2>
                <p className="text-sm text-stone-600 max-w-md mx-auto">
                  {suggestions?.subtitle ||
                    "Ask naturally in English or Hinglish. I call real MCP tools, check every allergen, and always ask before placing your order."}
                </p>

                <div className="grid sm:grid-cols-2 gap-2.5 text-left pt-2">
                  {(suggestions?.prompts || [
                    "Order something spicy under ₹300 arriving in 30 mins",
                    "Show me light healthy lunch options",
                    "Find biryani open right now near me",
                    "Track my latest order",
                  ]).map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => void sendMessage(prompt)}
                      className="card-surface p-3.5 text-left text-xs font-semibold text-stone-700 hover:border-[#F04E23] hover:bg-[#FFF8F5] transition-all"
                    >
                      &ldquo;{prompt}&rdquo;
                    </button>
                  ))}
                </div>

                {suggestions?.usual_dishes && suggestions.usual_dishes.length > 0 && (
                  <div className="pt-3">
                    <p className="text-xs font-bold uppercase tracking-wider text-stone-400 mb-2">
                      Your Usual Orders
                    </p>
                    <div className="flex flex-wrap justify-center gap-2">
                      {suggestions.usual_dishes.map((u) => (
                        <button
                          key={u.dish_id}
                          type="button"
                          onClick={() => void addToCart(u.dish_id, 1, true)}
                          className="rounded-full bg-white border border-[#E5DDD1] px-3.5 py-1.5 text-xs font-semibold text-stone-800 hover:border-[#F04E23] transition-colors"
                        >
                          + {u.dish_name} ({formatINR(u.last_price)})
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              messages.map((msg, idx) => {
                const isLast = idx === messages.length - 1;
                if (msg.role === "user") {
                  return (
                    <div key={msg.id} className="flex justify-end animate-fade-up">
                      <div className="bubble-user max-w-[82%] px-4 py-2.5 text-sm leading-relaxed">
                        {msg.content}
                      </div>
                    </div>
                  );
                }

                return (
                  <div key={msg.id} className="flex flex-col items-start gap-2 animate-fade-up max-w-[95%]">
                    {msg.tool_traces && msg.tool_traces.length > 0 && (
                      <div className="w-full max-w-2xl">
                        <ToolTracePanel traces={msg.tool_traces} />
                      </div>
                    )}

                    <div className="bubble-assistant px-4 py-3 text-sm leading-relaxed max-w-2xl">
                      <div
                        className={`whitespace-pre-wrap ${
                          streaming && isLast ? "streaming-caret" : ""
                        }`}
                      >
                        {msg.content
                          ? renderSafeMarkdown(msg.content)
                          : streaming && isLast
                          ? "Thinking & calling MCP tools..."
                          : ""}
                      </div>
                      {msg.content && !(streaming && isLast) && (
                        <button
                          type="button"
                          onClick={() => speakText(msg.content)}
                          className="mt-2 inline-flex items-center gap-1 text-[11px] font-medium text-stone-400 hover:text-[#F04E23]"
                          title="Read response aloud"
                        >
                          <Volume2 className="h-3.5 w-3.5" /> Read aloud
                        </button>
                      )}
                    </div>

                    {/* Dish Recommendation Cards */}
                    {msg.cards && msg.cards.length > 0 && (
                      <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-3 w-full pt-1">
                        {msg.cards.slice(0, 6).map((dish) => (
                          <DishCard
                            key={`${msg.id}-${dish.id}`}
                            dish={dish}
                            compact
                            onAdd={(d) => void addToCart(d.id, 1, false)}
                          />
                        ))}
                      </div>
                    )}

                    {/* Inline Mandatory Order Preview & Confirmation Card */}
                    {msg.preview && msg.preview.confirmation_id && (
                      <div className="preview-card p-4 w-full max-w-xl space-y-3">
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <p className="text-xs font-bold uppercase tracking-wider text-[#D93E16]">
                              Order Preview · Confirmation Required
                            </p>
                            <h3 className="text-sm font-extrabold text-stone-900 mt-0.5">
                              {msg.preview.restaurant_name} · ~{msg.preview.eta_minutes} min
                            </h3>
                          </div>
                          <span className="text-base font-extrabold text-stone-900">
                            {formatINRPrecise(msg.preview.total)}
                          </span>
                        </div>

                        <ul className="text-xs text-stone-700 space-y-1 border-y border-[#F2DDD4] py-2">
                          {msg.preview.items.map((it) => (
                            <li key={it.dish_id} className="flex justify-between">
                              <span>{it.dish_name} × {it.quantity}</span>
                              <span className="font-semibold">{formatINRPrecise(it.line_total)}</span>
                            </li>
                          ))}
                        </ul>

                        <p className="text-[11px] font-mono text-stone-500">
                          ID: {msg.preview.confirmation_id}
                        </p>

                        {msg.preview.requires_high_value_confirm && (
                          <label className="flex items-start gap-2 rounded-xl bg-amber-50 border border-amber-300 p-2.5 text-xs text-amber-900 cursor-pointer">
                            <input
                              type="checkbox"
                              className="mt-0.5 accent-[#F04E23]"
                              checked={Boolean(highValueChecked[msg.preview.confirmation_id])}
                              onChange={(e) =>
                                setHighValueChecked((prev) => ({
                                  ...prev,
                                  [msg.preview!.confirmation_id]: e.target.checked,
                                }))
                              }
                            />
                            <span>
                              <strong className="inline-flex items-center gap-1">
                                <AlertTriangle className="h-3.5 w-3.5" /> High-value confirmation:
                              </strong>{" "}
                              I confirm placing this order above ₹2,000 ({formatINRPrecise(msg.preview.total)}).
                            </span>
                          </label>
                        )}

                        <div className="flex flex-wrap gap-2">
                          <button
                            type="button"
                            disabled={streaming}
                            onClick={() => void handleConfirmPreview(msg.preview!)}
                            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
                          >
                            <CheckCircle2 className="h-4 w-4" /> Confirm & Place Order
                          </button>
                          <Link
                            href="/checkout"
                            className="inline-flex items-center rounded-xl border border-[#E5D3CA] bg-white px-3 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
                          >
                            Open Full Preview
                          </Link>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </div>

          {/* Chat Composer */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void sendMessage(input);
            }}
            className="border-t border-[#ECE6DC] bg-white p-3 sm:p-4"
          >
            <div className="flex items-center gap-2 rounded-2xl border border-[#DFD6C7] bg-[#FAF6F0] px-3 py-2 focus-within:border-[#F04E23] focus-within:bg-white transition-colors">
              <button
                type="button"
                onClick={toggleVoiceInput}
                className={`p-2 rounded-xl transition-colors ${
                  listening
                    ? "bg-rose-600 text-white animate-pulse"
                    : "text-stone-500 hover:text-[#F04E23] hover:bg-[#FFF1EC]"
                }`}
                title="Voice input (Web Speech API)"
                aria-label={listening ? "Stop voice input" : "Start voice input"}
              >
                {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              </button>

              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask e.g. 'Spicy veg under ₹300 in 30 min, no peanuts' or 'Track my order'..."
                className="flex-1 bg-transparent text-sm text-stone-900 placeholder:text-stone-400 focus:outline-none"
                disabled={streaming}
              />

              <button
                type="submit"
                disabled={streaming || !input.trim()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#F04E23] px-4 py-2 text-xs font-bold text-white hover:bg-[#D93E16] disabled:opacity-50 transition-colors"
              >
                <Send className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">{streaming ? "Working..." : "Send"}</span>
              </button>
            </div>
          </form>
        </section>

        {/* Right Column: Live Cart + Recent Conversations */}
        <aside className="flex flex-col gap-4 overflow-y-auto chat-scroll">
          <CartPanel onPreviewClick={() => router.push("/checkout")} />

          <section aria-label="Conversation history" className="card-surface p-4 space-y-2.5">
            <div className="flex items-center justify-between">
              <h2 className="text-xs font-extrabold uppercase tracking-wider text-stone-500 flex items-center gap-1.5">
                <MessageSquare className="h-3.5 w-3.5" /> History
              </h2>
              <button
                type="button"
                onClick={startNewChat}
                className="text-[11px] font-bold text-[#F04E23] hover:underline"
              >
                + New
              </button>
            </div>

            {conversations.length === 0 ? (
              <p className="text-xs text-stone-400 py-2">No saved conversations yet.</p>
            ) : (
              <ul className="space-y-1.5 max-h-56 overflow-y-auto chat-scroll">
                {conversations.map((c) => (
                  <li
                    key={c.id}
                    className={`flex items-center justify-between gap-1 rounded-xl px-2.5 py-2 text-xs transition-colors ${
                      activeConvId === c.id
                        ? "bg-[#FFF1EC] text-[#D93E16] font-semibold"
                        : "hover:bg-[#FAF6F0] text-stone-700"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => void openConversation(c.id)}
                      className="flex-1 text-left truncate"
                    >
                      {c.title}
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDeleteConversation(c.id)}
                      className="text-stone-400 hover:text-rose-600 p-1 shrink-0"
                      aria-label={`Delete conversation ${c.title}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </aside>
      </div>
    </AppShell>
  );
}

function renderSafeMarkdown(text: string): React.ReactNode[] {
  // Lightweight XSS-safe inline renderer for **bold**, *italic*, and `code`.
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g;
  const parts = text.split(pattern);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={idx} className="font-bold text-stone-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={idx}
          className="rounded bg-[#F5EFE6] px-1 py-0.5 font-mono text-xs text-stone-800"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return (
        <em key={idx} className="italic text-stone-700">
          {part.slice(1, -1)}
        </em>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<ArrayLike<{ transcript: string }>>;
}

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  onstart: (() => void) | null;
  onend: (() => void) | null;
  onerror: (() => void) | null;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  start: () => void;
}
