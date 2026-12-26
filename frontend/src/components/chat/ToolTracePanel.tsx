"use client";

import React, { useState } from "react";
import { CheckCircle2, XCircle, Loader2, ChevronDown, ChevronUp, Wrench } from "lucide-react";
import type { ToolTrace } from "@/lib/types";

export function ToolTracePanel({ traces }: { traces: ToolTrace[] }) {
  const [expandedId, setExpandedId] = useState<string | null>(null);
  if (!traces.length) return null;

  return (
    <div className="space-y-1.5 mb-2.5" aria-label="MCP tool execution traces">
      {traces.map((trace) => {
        const isOpen = expandedId === trace.id;
        return (
          <div key={trace.id} className="tool-trace-pill overflow-hidden">
            <button
              type="button"
              onClick={() => setExpandedId(isOpen ? null : trace.id)}
              className="w-full flex items-center justify-between gap-2 px-3 py-1.5 text-left text-xs"
            >
              <span className="flex items-center gap-2 min-w-0">
                {trace.status === "running" ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-[#F04E23] shrink-0" />
                ) : trace.status === "ok" ? (
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
                ) : (
                  <XCircle className="h-3.5 w-3.5 text-rose-600 shrink-0" />
                )}
                <Wrench className="h-3 w-3 text-stone-400 shrink-0" />
                <code className="font-mono font-semibold text-stone-800 shrink-0">
                  {trace.tool_name}
                </code>
                <span className="text-stone-500 truncate">{trace.summary}</span>
              </span>
              <span className="flex items-center gap-1.5 text-[11px] text-stone-400 shrink-0">
                {trace.duration_ms > 0 && <span>{trace.duration_ms}ms</span>}
                {isOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
              </span>
            </button>
            {isOpen && (
              <div className="border-t border-[#E6DFD3] bg-white px-3 py-2 text-[11px] font-mono space-y-1.5 overflow-x-auto">
                <div>
                  <span className="text-stone-400 uppercase font-sans font-semibold text-[10px]">
                    Arguments
                  </span>
                  <pre className="text-stone-700 mt-0.5 whitespace-pre-wrap">
                    {JSON.stringify(trace.arguments, null, 2)}
                  </pre>
                </div>
                {trace.result_preview !== undefined && (
                  <div>
                    <span className="text-stone-400 uppercase font-sans font-semibold text-[10px]">
                      Result
                    </span>
                    <pre className="text-stone-700 mt-0.5 whitespace-pre-wrap max-h-40 overflow-y-auto">
                      {JSON.stringify(trace.result_preview, null, 2)}
                    </pre>
                  </div>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
