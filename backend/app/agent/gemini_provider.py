"""Primary LLM provider: Google Gemini via the official google-genai SDK."""

from __future__ import annotations

import logging
from typing import Any, Callable, Optional

from app.agent.mcp_bridge import MCP_TOOL_SPECS, MCPToolRunner
from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _to_gemini_schema_declarations():
    """Convert MCP JSON-schema specs to google.genai Tool declarations."""
    from google.genai import types

    def _convert_type(t: str) -> types.Type:
        mapping = {
            "string": types.Type.STRING,
            "integer": types.Type.INTEGER,
            "number": types.Type.NUMBER,
            "boolean": types.Type.BOOLEAN,
            "array": types.Type.ARRAY,
            "object": types.Type.OBJECT,
        }
        return mapping.get(t, types.Type.STRING)

    def _convert_prop(prop: dict[str, Any]) -> types.Schema:
        t = prop.get("type", "string")
        if t == "array":
            return types.Schema(
                type=types.Type.ARRAY,
                description=prop.get("description", ""),
                items=_convert_prop(prop.get("items", {"type": "string"})),
            )
        return types.Schema(
            type=_convert_type(t),
            description=prop.get("description", ""),
        )

    declarations = []
    for spec in MCP_TOOL_SPECS:
        params = spec.get("parameters", {})
        props = {k: _convert_prop(v) for k, v in params.get("properties", {}).items()}
        schema = types.Schema(
            type=types.Type.OBJECT,
            properties=props,
            required=params.get("required", []),
        )
        declarations.append(
            types.FunctionDeclaration(
                name=spec["name"],
                description=spec["description"],
                parameters=schema,
            )
        )
    return [types.Tool(function_declarations=declarations)]


def run_gemini_turn(
    *,
    system_prompt: str,
    history: list[dict[str, str]],
    user_message: str,
    tool_runner: MCPToolRunner,
    allow_place_order: bool,
    high_value_confirm: bool,
    on_trace: Optional[Callable[[dict[str, Any]], None]] = None,
    max_rounds: int = 8,
) -> dict[str, Any]:
    """Execute a multi-step Gemini tool-calling turn against the 8 MCP tools."""
    from google import genai
    from google.genai import types

    settings = get_settings()
    client = genai.Client(api_key=settings.gemini_api_key)
    tools = _to_gemini_schema_declarations()

    contents: list[types.Content] = []
    for msg in history[-14:]:
        role = "user" if msg["role"] == "user" else "model"
        text = (msg.get("content") or "").strip()
        if text:
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text)]))
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message)]))

    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        tools=tools,
        temperature=0.25,
    )

    total_prompt_tokens = 0
    total_output_tokens = 0
    final_text = ""

    for _round in range(max_rounds):
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=contents,
            config=config,
        )

        usage = getattr(response, "usage_metadata", None)
        if usage is not None:
            total_prompt_tokens += int(getattr(usage, "prompt_token_count", 0) or 0)
            total_output_tokens += int(getattr(usage, "candidates_token_count", 0) or 0)

        candidate = response.candidates[0] if response.candidates else None
        if not candidate or not candidate.content:
            break

        contents.append(candidate.content)
        fn_calls = [p.function_call for p in (candidate.content.parts or []) if p.function_call]

        if not fn_calls:
            texts = [p.text for p in (candidate.content.parts or []) if getattr(p, "text", None)]
            final_text = "\n".join(texts).strip()
            break

        tool_response_parts: list[types.Part] = []
        for fc in fn_calls:
            tname = fc.name
            targs = dict(fc.args or {})

            # Defense-in-depth: block agent from calling place_order without explicit user confirmation
            if tname == "place_order" and not allow_place_order:
                result_data = {
                    "ok": False,
                    "error": (
                        "Blocked by confirmation policy: place_order requires explicit user confirmation "
                        "after showing preview_order. Present the preview and ask the user to confirm."
                    ),
                }
                trace = {
                    "id": "tr_guard",
                    "tool_name": tname,
                    "arguments": targs,
                    "status": "error",
                    "duration_ms": 0,
                    "summary": "Blocked: explicit user confirmation required",
                    "result_preview": result_data,
                }
                tool_runner.traces.append(trace)
                if on_trace:
                    on_trace(trace)
            else:
                if tname == "place_order" and high_value_confirm:
                    targs["high_value_confirmed"] = True
                result_data, trace = tool_runner.call(tname, targs)
                if on_trace:
                    on_trace(trace)

            tool_response_parts.append(
                types.Part.from_function_response(
                    name=tname,
                    response={"result": result_data},
                )
            )

        contents.append(types.Content(role="user", parts=tool_response_parts))

    if not final_text:
        final_text = "I checked the available options for you. Let me know how you'd like to proceed!"

    # Estimate API cost (Gemini 2.5 Flash rough pricing: $0.15/1M input, $0.60/1M output)
    est_cost_usd = (total_prompt_tokens * 0.15 + total_output_tokens * 0.60) / 1_000_000.0
    return {
        "text": final_text,
        "provider": "gemini",
        "model": settings.gemini_model,
        "prompt_tokens": total_prompt_tokens,
        "output_tokens": total_output_tokens,
        "estimated_cost_usd": round(est_cost_usd, 6),
    }
