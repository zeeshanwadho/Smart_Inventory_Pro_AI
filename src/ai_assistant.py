# language: Python, file: src/ai_assistant.py, target: Smart Inventory Pro (Streamlit + SQLite), Python 3.10+
"""OpenAI integration for the Smart Inventory Pro AI Assistant.

Architecture (secure by construction):
- The API key is read from the environment only: ``OPENAI_API_KEY`` (OpenAI)
  or ``GEMINI_API_KEY`` (Google Gemini through its OpenAI-compatible endpoint),
  selected via ``AI_PROVIDER`` or auto-detected. Nothing is ever hard-coded or
  sent to the frontend; the UI only sees whether a key exists.
- The model never writes SQL. It calls a fixed whitelist of read-only tools
  implemented in :mod:`src.ai_tools`, each scoped to the authenticated user.
- A verified data snapshot (fetched from the database by Python) is embedded
  in the system prompt so answers stay grounded in real records.
- Failures are translated into friendly :class:`AssistantError` messages:
  missing key, connection failure, rate limit, bad auth.
"""
import json
import os
import time

from src import ai_tools
from src.ai_tools import ToolError

try:  # optional at runtime; the app works without it as long as the env var is set
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

DEFAULT_MODEL = "gpt-4o-mini"
DEFAULT_GEMINI_MODEL = "gemini-3-flash-preview"   # verified live with the tool loop
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
MAX_QUESTION_CHARS = 2000
MAX_HISTORY_MESSAGES = 12      # prior turns passed back for context
MAX_TOOL_ROUNDS = 6            # tool-call loop safety cap
REQUEST_TIMEOUT_SECONDS = 60.0   # Gemini thinking models can exceed 30s per round
TRANSIENT_RETRIES = 2             # extra attempts on 5xx / timeouts / dropped connections
RETRY_BACKOFF_SECONDS = (2, 5)    # pause before the 1st and 2nd retry


# --------------------------------------------------------------------------- #
# Friendly error surface — these messages are safe to show in the UI
# --------------------------------------------------------------------------- #

class AssistantError(Exception):
    """Base class for assistant failures with a user-presentable message."""


class MissingAPIKeyError(AssistantError):
    pass


class ConnectionFailedError(AssistantError):
    pass


class RateLimitedError(AssistantError):
    pass


class AuthFailedError(AssistantError):
    pass


def get_api_key():
    return (os.environ.get("OPENAI_API_KEY") or "").strip() or None


def get_gemini_key():
    return (os.environ.get("GEMINI_API_KEY") or "").strip() or None


def get_provider():
    """Which AI backend to use: explicit AI_PROVIDER wins, otherwise the
    first configured key decides (OpenAI preferred, Gemini as alternative)."""
    explicit = (os.environ.get("AI_PROVIDER") or "").strip().lower()
    if explicit in ("openai", "gemini"):
        return explicit
    if get_api_key():
        return "openai"
    if get_gemini_key():
        return "gemini"
    return "openai"


def get_model():
    """Model for the active provider — each provider has its own override var."""
    if get_provider() == "gemini":
        return (os.environ.get("GEMINI_MODEL") or "").strip() or DEFAULT_GEMINI_MODEL
    return (os.environ.get("OPENAI_MODEL") or "").strip() or DEFAULT_MODEL


def has_api_key():
    return bool(get_api_key() or get_gemini_key())


def _client(api_key=None):
    from openai import OpenAI  # imported lazily so tests can run without the SDK

    if get_provider() == "gemini":
        # Google's OpenAI-compatible endpoint: same SDK, same tool-calling loop.
        key = api_key or get_gemini_key()
        if not key:
            raise MissingAPIKeyError(
                "GEMINI_API_KEY is not set. Copy .env.example to .env, add your "
                "Google AI Studio key, and restart the app."
            )
        return OpenAI(api_key=key, base_url=GEMINI_BASE_URL,
                      timeout=REQUEST_TIMEOUT_SECONDS)
    key = api_key or get_api_key()
    if not key:
        raise MissingAPIKeyError(
            "OPENAI_API_KEY is not set. Copy .env.example to .env, add your key, "
            "and restart the app."
        )
    return OpenAI(api_key=key, timeout=REQUEST_TIMEOUT_SECONDS)


# --------------------------------------------------------------------------- #
# Tool schemas — mirror ai_tools.TOOL_FUNCTIONS exactly
# --------------------------------------------------------------------------- #

def _tool(name, description, properties=None, required=None):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties or {},
                "required": required or [],
            },
        },
    }


_LIMIT_PROP = {"limit": {"type": "integer", "description": "Maximum rows to return.", "minimum": 1, "maximum": 100}}

TOOL_SCHEMAS = [
    _tool("stock_summary", "Totals for the current user: product count, units in stock, inventory value, low-stock and out-of-stock counts."),
    _tool("list_low_stock", "Products at or below their minimum stock level with suggested reorder quantities.", _LIMIT_PROP, []),
    _tool("list_out_of_stock", "Products with zero units on hand.", _LIMIT_PROP, []),
    _tool("today_sales", "Today's sales: revenue, units sold, transaction count and per-product detail."),
    _tool("total_purchases", "All-time purchase spend, units purchased and purchase line count."),
    _tool("total_sales", "All-time sales revenue, units sold and sale line count."),
    _tool("sales_summary", "Month-to-date and all-time sales/purchase totals plus a monthly revenue series."),
    _tool("supplier_summary", "Supplier count and supplier directory for the current user."),
    _tool("inventory_value", "Total stock valuation with a per-category breakdown."),
    _tool("top_products", "Best-selling products ranked by revenue.", _LIMIT_PROP, []),
    _tool("restock_recommendations", "Products below twice their minimum stock with a suggested reorder quantity.", _LIMIT_PROP, []),
    _tool("performance_summary", "Complete inventory performance digest: stock, purchases, sales, suppliers, top products, restock list."),
]


# --------------------------------------------------------------------------- #
# Prompt construction
# --------------------------------------------------------------------------- #

SYSTEM_PROMPT = """You are the built-in AI Assistant of Smart Inventory Pro, an inventory \
management dashboard. You answer questions about the signed-in user's own inventory.

Ground rules:
- All figures come from the VERIFIED DATA SNAPSHOT below and from the read-only \
tools you may call. Never invent, estimate or assume a number that is not in \
the data. If the data does not cover a question, say so plainly.
- You have read-only access. You cannot and must not modify records; never \
claim that you changed, added or deleted anything.
- Currency is PKR, formatted like Rs. 48,500.
- Be concise and friendly. Use short paragraphs or bullet lists. Round large \
numbers for readability but keep totals exact when asked directly.
- Only discuss the current user's data. Never reference other accounts.

To answer, call the provided tools as needed (you may call several in one \
turn). Prefer tools over guessing when a question involves quantities, money, \
dates, products, suppliers or stock status.

VERIFIED DATA SNAPSHOT (fetched live from this user's database):
{snapshot}"""


def build_snapshot(user_id):
    """Verified context fetched by Python — the model can never drift from it."""
    try:
        snapshot = ai_tools.performance_summary(user_id)
    except ToolError as exc:
        return json.dumps({"error": str(exc)})
    return ai_tools.dump(snapshot)


def build_system_prompt(user_id):
    return SYSTEM_PROMPT.replace("{snapshot}", build_snapshot(user_id))


# --------------------------------------------------------------------------- #
# Validation and helpers
# --------------------------------------------------------------------------- #

def validate_question(question):
    text = (question or "").strip()
    if not text:
        raise AssistantError("Please type a question before sending.")
    if len(text) > MAX_QUESTION_CHARS:
        raise AssistantError(
            f"That question is too long ({len(text)} characters). "
            f"Please keep it under {MAX_QUESTION_CHARS} characters."
        )
    return text


def _trim_history(history):
    """Keep only prior user/assistant turns, newest last, within the cap."""
    clean = [
        {"role": m["role"], "content": str(m["content"])}
        for m in (history or [])
        if m.get("role") in ("user", "assistant") and m.get("content")
    ]
    return clean[-MAX_HISTORY_MESSAGES:]


def _assistant_message_payload(message):
    """Normalise an SDK (or fake) assistant message into a plain dict.

    Any provider-specific extras on the tool calls (Gemini's
    ``extra_content.google.thought_signature``) are echoed back verbatim —
    Gemini 3.x rejects a tool round-trip whose signature is missing, while
    OpenAI responses carry no such field, so its payload is unchanged.
    """
    payload = {"role": "assistant", "content": message.content or ""}
    tool_calls = getattr(message, "tool_calls", None)
    if tool_calls:
        calls = []
        for tc in tool_calls:
            call = {
                "id": tc.id,
                "type": "function",
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments or "{}",
                },
            }
            extra = getattr(tc, "extra_content", None)
            if extra:
                call["extra_content"] = extra
            calls.append(call)
        payload["tool_calls"] = calls
    return payload


def _execute_tool_call(tool_call, user_id):
    """Run one whitelisted tool and return JSON for the model."""
    name = tool_call.function.name
    raw_args = tool_call.function.arguments or "{}"
    try:
        arguments = json.loads(raw_args)
    except json.JSONDecodeError:
        return ai_tools.dump({"error": f"Invalid JSON arguments for tool '{name}'."})
    if not isinstance(arguments, dict):
        return ai_tools.dump({"error": f"Arguments for '{name}' must be an object."})
    try:
        return ai_tools.dump(ai_tools.run_tool(name, user_id, arguments))
    except ToolError as exc:
        return ai_tools.dump({"error": str(exc)})
    except Exception as exc:  # defensive: a tool bug must never crash the chat
        return ai_tools.dump({"error": f"Tool '{name}' failed: {exc}"})


def _is_transient(exc):
    """5xx, timeouts and dropped connections are worth retrying; 4xx and 429 are not."""
    import openai

    return isinstance(exc, (openai.InternalServerError, openai.APIConnectionError))


def _create_with_retry(client, **kwargs):
    """One create call with bounded retries on transient provider failures."""
    for attempt in range(1 + TRANSIENT_RETRIES):
        try:
            return client.chat.completions.create(**kwargs)
        except Exception as exc:
            if _is_transient(exc) and attempt < TRANSIENT_RETRIES:
                time.sleep(RETRY_BACKOFF_SECONDS[min(attempt, len(RETRY_BACKOFF_SECONDS) - 1)])
                continue
            raise


def _friendly(exc):
    """Translate an SDK exception into an AssistantError with a UI-safe message."""
    import openai

    if isinstance(exc, openai.AuthenticationError):
        raise AuthFailedError(
            "OpenAI rejected the API key. Check OPENAI_API_KEY in your .env file."
        ) from exc
    if isinstance(exc, openai.RateLimitError):
        provider = "Gemini" if get_provider() == "gemini" else "OpenAI"
        raise RateLimitedError(
            f"{provider} rate limit reached or your account is out of quota. "
            f"Wait a moment and try again, or check your {provider} usage and billing."
        ) from exc
    if isinstance(exc, openai.APIConnectionError):
        provider = "Gemini" if get_provider() == "gemini" else "OpenAI"
        raise ConnectionFailedError(
            f"Could not reach {provider}. Check your internet connection and try again."
        ) from exc
    if isinstance(exc, openai.NotFoundError):
        # Google/OpenAI answer 404 when a model name is retired or unknown, and
        # the upstream message names the replacement — worth showing verbatim.
        detail = ""
        body = getattr(exc, "body", None)
        if isinstance(body, dict):
            err = body.get("error", body)
            detail = err.get("message", "") if isinstance(err, dict) else str(err)
        elif isinstance(body, list) and body and isinstance(body[0], dict):
            detail = body[0].get("error", {}).get("message", "")
        raise AssistantError(
            "The configured AI model isn't available for this key. "
            "Update GEMINI_MODEL or OPENAI_MODEL in .env to a model your "
            "account supports."
            + (f" Upstream said: {detail}" if detail else "")
        ) from exc
    if isinstance(exc, openai.BadRequestError):
        raise AssistantError(
            "The AI provider rejected the request. Check that GEMINI_MODEL or "
            "OPENAI_MODEL in .env names a model your account can use."
        ) from exc
    if isinstance(exc, openai.InternalServerError):
        raise AssistantError(
            "The AI provider is under heavy load right now (server error). "
            "Please try again in a moment."
        ) from exc
    raise AssistantError(
        f"The assistant hit an unexpected error: {exc.__class__.__name__}. "
        "Please try again."
    ) from exc


# --------------------------------------------------------------------------- #
# Main entry point
# --------------------------------------------------------------------------- #

def ask(user_id, question, history=None, client=None):
    """Answer one inventory question. Returns the assistant's reply text.

    ``history`` is the prior conversation (user/assistant turns only).
    ``client`` may be injected for testing; otherwise a real OpenAI client is
    created from the environment.
    """
    text = validate_question(question)
    if client is None and not has_api_key():
        raise MissingAPIKeyError(
            "No AI key configured. Copy .env.example to .env, add "
            "OPENAI_API_KEY or GEMINI_API_KEY, and restart the app."
        )

    messages = [{"role": "system", "content": build_system_prompt(user_id)}]
    messages.extend(_trim_history(history))
    messages.append({"role": "user", "content": text})

    if client is None:
        client = _client()

    for _ in range(MAX_TOOL_ROUNDS):
        try:
            response = _create_with_retry(
                client,
                model=get_model(),
                messages=messages,
                tools=TOOL_SCHEMAS,
                temperature=0.2,
            )
        except Exception as exc:
            _friendly(exc)          # always raises a friendly AssistantError
            raise                   # pragma: no cover — _friendly never returns

        if not response.choices:
            raise AssistantError("OpenAI returned an empty response. Please try again.")

        message = response.choices[0].message
        payload = _assistant_message_payload(message)
        messages.append(payload)

        if payload.get("tool_calls"):
            for tool_call in message.tool_calls:
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": _execute_tool_call(tool_call, user_id),
                })
            continue

        content = (message.content or "").strip()
        if content:
            return content
        raise AssistantError("The assistant returned an empty reply. Please try again.")

    raise AssistantError(
        "The assistant needed too many data lookups to answer. "
        "Please simplify your question."
    )
