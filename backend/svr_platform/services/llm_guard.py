"""Language lock, reasoning-strip, and Egyptian telecom tone guards for all local LLM & ASR outputs."""

from __future__ import annotations

import re
from typing import Any

# Detect non-Arabic / non-Latin scripts such as CJK, Kana, Hangul, Cyrillic, Devanagari, Thai.
_FORBIDDEN_SCRIPT_RE = re.compile(
    r"[\u3000-\u303f\u3040-\u309f\u30a0-\u30ff\u3400-\u4dbf\u4e00-\u9fff"
    r"\uac00-\ud7af\u1100-\u11ff\u0400-\u04ff\u0900-\u097f\u0e00-\u0e7f\uff00-\uffef]+"
)
_THINK_BLOCK_RE = re.compile(
    r"<(?:think|thinking|reasoning|thought)>[\s\S]*?</(?:think|thinking|reasoning|thought)>",
    flags=re.IGNORECASE,
)
_UNCLOSED_THINK_RE = re.compile(
    r"<(?:think|thinking|reasoning|thought)>[\s\S]*$",
    flags=re.IGNORECASE,
)
_ACOUSTIC_MARKER_RE = re.compile(r"@{1,3}[\w\u0600-\u06ff_-]+")

STRICT_LANGUAGE_AND_TONE_RULES = (
    "\n\nMANDATORY LANGUAGE, TONE & OUTPUT RULES:\n"
    "1. Strictly Arabic or English ONLY: Respond ONLY in Arabic or English matching the user or ticket language. "
    "NEVER output Chinese, Japanese, Korean, Russian, Hindi, or any other language or script.\n"
    "2. Human Egyptian Telecom Arabic: Whenever writing Arabic (greetings, diagnostics, summaries, insights), "
    "use natural, polite, respectful Egyptian telecom customer-care Arabic (e.g. 'أهلاً بحضرتك', 'تحت أمرك', "
    "'خلينا نراجع الخدمة مع بعض خطوة بخطوة'). Never sound like a robotic translation or an automated bot, "
    "and never use street slang.\n"
    "3. No Chain-of-Thought or Reasoning Dump: Output only clean direct guidance or valid JSON. "
    "Never emit <think> tags or internal reasoning prose."
)

LANGUAGE_RETRY_REMINDER = (
    "CRITICAL CORRECTION: Your previous output contained non-Arabic/non-English characters. "
    "Rewrite the entire response STRICTLY in clean Arabic (polite Egyptian telecom care style) "
    "or English ONLY. Zero Chinese/CJK or foreign script characters."
)


def has_forbidden_script(text: str | None) -> bool:
    """Return True if text contains CJK, Kana, Hangul, Cyrillic, or other disallowed scripts."""
    if not text:
        return False
    return bool(_FORBIDDEN_SCRIPT_RE.search(text))


def strip_thinking_tags(text: str | None) -> str:
    """Remove any <think>/<reasoning>/<thought> tags if emitted by a model."""
    cleaned = _THINK_BLOCK_RE.sub("", text or "")
    cleaned = _UNCLOSED_THINK_RE.sub("", cleaned)
    return cleaned.strip()


def strip_acoustic_markers(text: str | None) -> str:
    """Remove Cohere ASR acoustic placeholder tags such as @@@فراغ or @@@ضوضاء."""
    if not text:
        return ""
    cleaned = _ACOUSTIC_MARKER_RE.sub(" ", text)
    return re.sub(r"\s+", " ", cleaned).strip()


def sanitize_ar_en_text(text: str | None) -> str:
    """Strip reasoning blocks, Cohere acoustic markers, and disallowed scripts while keeping AR/EN clean."""
    if not text:
        return ""
    cleaned = strip_thinking_tags(text)
    cleaned = _ACOUSTIC_MARKER_RE.sub(" ", cleaned)
    cleaned = _FORBIDDEN_SCRIPT_RE.sub(" ", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip(" \t\r\n。、，")


def sanitize_nested_strings(obj: Any) -> Any:
    """Recursively apply sanitize_ar_en_text to every string inside dict/list structures."""
    if isinstance(obj, str):
        return sanitize_ar_en_text(obj)
    if isinstance(obj, list):
        items = [sanitize_nested_strings(x) for x in obj]
        return [x for x in items if not (isinstance(x, str) and not x)]
    if isinstance(obj, tuple):
        return tuple(sanitize_nested_strings(x) for x in obj)
    if isinstance(obj, dict):
        return {k: sanitize_nested_strings(v) for k, v in obj.items()}
    return obj
