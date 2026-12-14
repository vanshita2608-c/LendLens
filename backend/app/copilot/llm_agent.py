"""
Claude-powered Copilot: the model chooses which controlled analytics tools to call,
reads their outputs, and submits a structured answer.

Safety properties carried over from the deterministic Copilot:
- The model can only call the read-only, parameterized tools in ControlledAnalyticsToolkit.
  There is no SQL or code execution tool.
- Every number shown to the user under `supporting_metrics` comes from a tool output,
  not from the model's text, and the full tool trace is returned for auditing.
"""
import json
import logging
from typing import Any, Callable, Dict, List, Optional

import anthropic
from sqlalchemy.orm import Session

from app.copilot.tools import ControlledAnalyticsToolkit
from app.core.config import settings

logger = logging.getLogger(__name__)

MAX_TURNS = 6
SEGMENTS = ["All", "Salaried", "Self-Employed", "New-to-Credit", "Gig Worker"]

SYSTEM_PROMPT = """You are the LendLens Product Copilot, an analytics partner for product managers at a digital personal-loan lender in India.

Answer the user's question using only numbers returned by the tools. Call whichever tools you need (several in parallel is fine), then call submit_answer exactly once with your final answer. Do not reply with plain text instead of submit_answer.

Rules:
- Never invent or estimate a metric that no tool returned. If the tools cannot answer the question, say so in direct_answer and suggest where in LendLens the user could look.
- The data is synthetic and the platform is a prototype; note material caveats in limitations.
- Write for a product manager: plain language, specific numbers, a concrete next step that names a LendLens page (/customer-journey, /credit-intelligence, /portfolio, /strategy-lab, /experiments)."""


def _strict(props: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "type": "object",
        "properties": props,
        "required": list(props.keys()),
        "additionalProperties": False,
    }


TOOLS: List[Dict[str, Any]] = [
    {
        "name": "get_funnel_metrics",
        "description": "Loan application funnel: total applicants, overall conversion to disbursal, per-stage conversion and drop-off counts, and the biggest drop-off stage. Optionally filtered to one customer segment.",
        "input_schema": _strict({"segment": {"type": "string", "enum": SEGMENTS}}),
        "strict": True,
    },
    {
        "name": "get_channel_metrics",
        "description": "Per acquisition channel: applications, conversion to disbursal (%), unit CAC (INR) and PAR30 delinquency (%).",
        "input_schema": _strict({}),
        "strict": True,
    },
    {
        "name": "get_credit_model_performance",
        "description": "Champion credit-risk model metrics: version, ROC-AUC, recall, precision and the top risk driver feature.",
        "input_schema": _strict({}),
        "strict": True,
    },
    {
        "name": "get_portfolio_indicators",
        "description": "Loan book health: active loans, disbursed and outstanding principal (INR), on-time repayment rate, PAR30 and default rates.",
        "input_schema": _strict({}),
        "strict": True,
    },
    {
        "name": "get_saved_strategies_summary",
        "description": "The five most recent Strategy Lab scenarios with their type and projected net contribution (INR).",
        "input_schema": _strict({}),
        "strict": True,
    },
    {
        "name": "submit_answer",
        "description": "Submit the final answer to the user. Call once, after gathering data.",
        "input_schema": _strict({
            "direct_answer": {"type": "string", "description": "2-4 sentences answering the question with specific numbers."},
            "apm_interpretation": {"type": "string", "description": "What this means for product decisions."},
            "limitations": {"type": "string", "description": "Caveats about the data or method."},
            "recommended_next_step": {"type": "string", "description": "One concrete action, naming a LendLens page."},
            "time_period": {"type": "string", "description": "Time window the numbers cover, as far as the tools indicate."},
            "sample_size": {"type": "string", "description": "Population the numbers are based on, e.g. '10,000 applications'."},
        }),
        "strict": True,
    },
]


def _tool_registry(db: Session) -> Dict[str, Callable[[Dict[str, Any]], Any]]:
    tk = ControlledAnalyticsToolkit
    return {
        "get_funnel_metrics": lambda i: tk.get_funnel_metrics(
            db, segment=None if i.get("segment") in (None, "All") else i["segment"]),
        "get_channel_metrics": lambda i: tk.get_channel_metrics(db),
        "get_credit_model_performance": lambda i: tk.get_credit_model_performance(),
        "get_portfolio_indicators": lambda i: tk.get_portfolio_indicators(db),
        "get_saved_strategies_summary": lambda i: tk.get_saved_strategies_summary(db),
    }


class CopilotLLMUnavailable(Exception):
    """Raised when the Claude path cannot produce an answer; the caller falls back."""


def answer_with_claude(db: Session, query: str, client: Optional[anthropic.Anthropic] = None) -> Dict[str, Any]:
    client = client or anthropic.Anthropic()
    registry = _tool_registry(db)
    messages: List[Dict[str, Any]] = [{"role": "user", "content": query}]
    trace: List[Dict[str, Any]] = []

    for _ in range(MAX_TURNS):
        try:
            response = client.beta.messages.create(
                model=settings.COPILOT_MODEL,
                max_tokens=16000,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                output_config={"effort": "low"},
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                messages=messages,
            )
        except anthropic.APIStatusError as e:
            raise CopilotLLMUnavailable(f"Claude API error {e.status_code}: {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise CopilotLLMUnavailable(f"Could not reach Claude API: {e}") from e

        if response.stop_reason == "refusal":
            raise CopilotLLMUnavailable("Claude declined this request")
        if response.stop_reason == "max_tokens":
            raise CopilotLLMUnavailable("Claude response was cut off")

        tool_uses = [b for b in response.content if b.type == "tool_use"]
        submit = next((b for b in tool_uses if b.name == "submit_answer"), None)
        if submit is not None:
            return _build_response(query, dict(submit.input), trace, response.model)

        if not tool_uses:
            # Model answered in plain text instead of submit_answer; keep the text, mark the gaps.
            text = "\n".join(b.text for b in response.content if b.type == "text").strip()
            if not text:
                raise CopilotLLMUnavailable("Claude returned no answer")
            return _build_response(query, {"direct_answer": text}, trace, response.model)

        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in tool_uses:
            fn = registry.get(block.name)
            try:
                if fn is None:
                    raise ValueError(f"Unknown tool {block.name}")
                output = fn(dict(block.input))
                trace.append({"tool": block.name, "input": dict(block.input), "output": output})
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": json.dumps(output, default=str)})
            except Exception as e:
                logger.warning("Copilot tool %s failed: %s", block.name, e)
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": f"Tool error: {e}", "is_error": True})
        messages.append({"role": "user", "content": results})

    raise CopilotLLMUnavailable(f"No answer after {MAX_TURNS} turns")


def _build_response(query: str, answer: Dict[str, Any], trace: List[Dict[str, Any]], model: str) -> Dict[str, Any]:
    tools_used = [t["tool"] for t in trace]
    return {
        "query": query,
        "intent": "llm_tool_calling",
        "engine": "claude",
        "model": model,
        "direct_answer": answer.get("direct_answer", ""),
        # Numbers come straight from tool outputs, never from model text.
        "supporting_metrics": {t["tool"]: t["output"] for t in trace},
        "tool_calls": trace,
        "time_period": answer.get("time_period") or "See tool outputs",
        "sample_size": answer.get("sample_size") or "See tool outputs",
        "apm_interpretation": answer.get("apm_interpretation", ""),
        "limitations": answer.get("limitations")
            or ("No analytics tools were called; this answer is not grounded in LendLens data."
                if not tools_used else "Synthetic prototype data."),
        "recommended_next_step": answer.get("recommended_next_step", ""),
    }
