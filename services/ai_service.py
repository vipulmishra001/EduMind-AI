"""
EduMind AI - Gemini AI Service
--------------------------------
The only module that communicates with Google Gemini.
"""

import logging
import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

logger = logging.getLogger(__name__)

FALLBACK_MODELS = ("gemini-flash-lite-latest", "gemini-3.5-flash")

_client = None
_client_key = None


def get_config(key: str, default: str | None = None) -> str | None:
    """Read configuration from environment variables first, then Streamlit secrets."""
    value = os.getenv(key)
    if value:
        return value
    try:
        import streamlit as st
        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return default


def get_model_name() -> str:
    return get_config("GEMINI_MODEL", "gemini-3.5-flash-lite") or "gemini-3.5-flash-lite"


class AIServiceError(Exception):
    """Friendly error raised when the Gemini service cannot complete a request."""
    pass


PROMPTS = {
    "summarize": {
        "system": (
            "You are an AI study assistant helping college students understand "
            "academic material. Be accurate, concise, and student-friendly."
        ),
        "user": (
            "Summarize the following study notes.\n\n"
            "Requirements:\n"
            "- Give a concise summary\n"
            "- Extract the most important points\n"
            "- List important terms\n"
            "- Do not invent information\n"
            "- Use simple student-friendly language\n\n"
            "Format the response with clear headings and bullet points:\n"
            "## Summary\n## Key Points\n## Important Terms\n\n"
            "Study notes:\n{content}"
        ),
    },
    "explain": {
        "system": (
            "You are a patient AI tutor helping college students understand "
            "technical concepts. Explain ideas accurately using simple language."
        ),
        "user": (
            "Explain the following concept in simple language.\n\n"
            "Concept:\n{content}\n\n"
            "Return the response with these headings:\n"
            "## Simple Definition\n"
            "## How It Works\n"
            "## Real-World Example\n"
            "## Simple Example\n"
            "## Key Takeaway\n\n"
            "Avoid unnecessarily complicated terminology."
        ),
    },
    "improve": {
        "system": (
            "You are an academic answer improvement assistant. Preserve the "
            "student's intended meaning and do not invent unsupported facts."
        ),
        "user": (
            "Improve the following student answer.\n\n"
            "Student answer:\n{content}\n\n"
            "Return the response with these headings:\n"
            "## Improved Answer\n"
            "## What Could Be Improved\n"
            "## Suggestions\n\n"
            "Keep the meaning of the student's original answer.\n"
            "Do not add unsupported facts.\n"
            "Use clear academic language."
        ),
    },
}


def _get_client():
    """Create the Gemini client only when it is first needed."""
    global _client, _client_key

    api_key = get_config("GEMINI_API_KEY")
    if not api_key:
        raise AIServiceError(
            "Gemini API is not configured. Add GEMINI_API_KEY to .env or Streamlit Secrets."
        )

    if _client is not None and _client_key == api_key:
        return _client

    try:
        _client = genai.Client(api_key=api_key)
        _client_key = api_key
        return _client
    except Exception as exc:
        logger.exception("Failed to initialize Gemini client: %s", type(exc).__name__)
        raise AIServiceError("Could not initialize the Gemini AI service.") from exc


def get_gemini_client():
    """Public shared client accessor for quiz and RAG services."""
    return _get_client()


def generate_with_gemini(user_prompt: str, system_instruction: str, max_output_tokens: int = 900,
                         temperature: float = 0.4, response_mime_type: str | None = None) -> str:
    """Shared safe text-generation wrapper so services use one configuration path."""
    client = _get_client()
    config_kwargs = {
        "system_instruction": system_instruction,
        "temperature": temperature,
        "max_output_tokens": max_output_tokens,
    }
    if response_mime_type:
        config_kwargs["response_mime_type"] = response_mime_type
    config = types.GenerateContentConfig(**config_kwargs)
    model_name = get_model_name()
    candidates = [model_name] + [m for m in FALLBACK_MODELS if m != model_name]
    response = None
    last_exc = None
    for idx, model in enumerate(candidates):
        try:
            response = client.models.generate_content(
                model=model, contents=user_prompt, config=config,
            )
            last_exc = None
            break
        except Exception as exc:
            last_exc = exc
            message = str(exc).lower()
            is_transient = "503" in message or "unavailable" in message or "high demand" in message
            is_missing = "404" in message or "not_found" in message or "no longer available" in message
            if (is_transient or (idx > 0 and is_missing)) and idx < len(candidates) - 1:
                logger.warning("Model %s unavailable (%s), falling back to next model.", model, type(exc).__name__)
                time.sleep(0.5)
                continue
            logger.exception("Gemini API request failed: %s", type(exc).__name__)
            if "api key" in message or "authentication" in message or "unauthenticated" in message:
                raise AIServiceError("Gemini authentication failed. Please check your API key.") from exc
            if is_missing:
                raise AIServiceError(f"Configured Gemini model '{model_name}' is unavailable. Please update GEMINI_MODEL.") from exc
            if is_transient:
                raise AIServiceError("Gemini is temporarily busy due to high demand. Please try again in a moment.") from exc
            if "quota" in message or "rate limit" in message or "resource exhausted" in message:
                raise AIServiceError("Gemini API quota/rate limit reached. Please try again later.") from exc
            if "timeout" in message:
                raise AIServiceError("Gemini took too long to respond. Please try again.") from exc
            if "connection" in message or "network" in message:
                raise AIServiceError("Could not connect to Gemini. Please check your internet connection.") from exc
            raise AIServiceError("The Gemini AI service returned an error. Please try again.") from exc
    if last_exc is not None or response is None:
        raise AIServiceError("The Gemini AI service returned an error. Please try again.")
    text = getattr(response, "text", None)
    if not text or not text.strip():
        raise AIServiceError("Gemini returned an empty response. Please try again.")
    return text.strip()


def generate_ai_response(mode: str, content: str, reference_context: str | None = None) -> str:
    """Generate a response from Gemini using the selected structured prompt."""
    if mode not in PROMPTS:
        raise AIServiceError("Unknown study mode selected.")

    prompt = PROMPTS[mode]
    if reference_context is None:
        user_prompt = prompt["user"].format(content=content)
    elif mode == "summarize":
        focus_note = f"\n\nStudent focus request:\n{content}" if content else ""
        user_prompt = prompt["user"].format(content=f"{reference_context}{focus_note}")
    elif mode == "explain":
        if content:
            user_prompt = prompt["user"].format(
                content=f"{content}\n\nRelevant study material context:\n{reference_context}"
            )
        else:
            user_prompt = (
                "Explain the core concepts from the uploaded study material below in simple language.\n\n"
                f"Study material:\n{reference_context}\n\n"
                "Return the response with these headings:\n"
                "## Simple Definition\n"
                "## How It Works\n"
                "## Real-World Example\n"
                "## Simple Example\n"
                "## Key Takeaway\n\n"
                "Base the explanation on the uploaded study material and avoid unnecessarily complicated terminology."
            )
    else:
        user_prompt = prompt["user"].format(
            content=f"{content}\n\nReference study material (use to verify accuracy without inventing facts):\n{reference_context}"
        )
    return generate_with_gemini(user_prompt, prompt["system"], 1500, 0.5)
