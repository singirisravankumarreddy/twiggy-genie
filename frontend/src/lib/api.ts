// In Vercel Services mode (same-origin rewrites), leave NEXT_PUBLIC_API_URL unset
// so browser calls use relative paths ("/api/...", "/mcp") on the active deployment domain.
// For standalone local dev (separate backend port), set NEXT_PUBLIC_API_URL=http://127.0.0.1:8000.
export const API_BASE_URL = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");

export function getMcpEndpointUrl(): string {
  if (process.env.NEXT_PUBLIC_MCP_URL) {
    return process.env.NEXT_PUBLIC_MCP_URL.replace(/\/$/, "");
  }
  if (API_BASE_URL) {
    return `${API_BASE_URL}/mcp`;
  }
  if (typeof window !== "undefined") {
    return `${window.location.origin}/mcp`;
  }
  return "/mcp";
}

export const MCP_ENDPOINT_URL = (
  process.env.NEXT_PUBLIC_MCP_URL || (API_BASE_URL ? `${API_BASE_URL}/mcp` : "/mcp")
).replace(/\/$/, "");

/**
 * Build a backend URL for server-side Next.js runtime code (Server Components / Route Handlers).
 * Uses Vercel's injected service binding (BACKEND_INTERNAL_URL) at runtime — never during builds.
 */
export function getServerApiUrl(path: string): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const bindingUrl = process.env.BACKEND_INTERNAL_URL;
  if (bindingUrl) {
    return new URL(normalizedPath, bindingUrl).toString();
  }
  const fallback = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
  return new URL(normalizedPath, fallback).toString();
}

const TOKEN_KEY = "twiggy_genie_token";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem(TOKEN_KEY, token);
  } else {
    window.localStorage.removeItem(TOKEN_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(status: number, message: string, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

interface FetchOptions extends RequestInit {
  auth?: boolean;
}

export async function apiFetch<T>(path: string, options: FetchOptions = {}): Promise<T> {
  const { auth = true, headers, ...rest } = options;
  const reqHeaders = new Headers(headers);
  if (!reqHeaders.has("Content-Type") && rest.body) {
    reqHeaders.set("Content-Type", "application/json");
  }
  if (auth) {
    const token = getStoredToken();
    if (token) {
      reqHeaders.set("Authorization", `Bearer ${token}`);
    }
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: reqHeaders,
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let code: string | undefined;
    try {
      const data = await response.json();
      if (typeof data?.detail === "string") {
        message = data.detail;
      } else if (data?.detail && typeof data.detail === "object") {
        message = data.detail.message || message;
        code = data.detail.code;
      } else if (data?.message) {
        message = data.message;
      }
    } catch {
      // Keep fallback message
    }
    throw new ApiError(response.status, message, code);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

/**
 * Parse a Server-Sent Events (SSE) fetch stream cleanly.
 */
export async function consumeSSE(
  response: Response,
  onEvent: (event: string, data: Record<string, unknown>) => void
): Promise<void> {
  if (!response.body) {
    throw new Error("Streaming response body unavailable.");
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() || "";

    for (const block of blocks) {
      if (!block.trim() || block.startsWith(":")) continue;
      let eventName = "message";
      let dataStr = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataStr += line.slice(5).trim();
        }
      }
      if (!dataStr) continue;
      try {
        onEvent(eventName, JSON.parse(dataStr) as Record<string, unknown>);
      } catch {
        // Ignore malformed SSE chunk
      }
    }
  }
}
