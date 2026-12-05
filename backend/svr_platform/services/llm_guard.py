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
    "1. Mirror User Language (Arabic or English ONLY): If the user writes in English, answer strictly in clear, "
    "executive English. If the user writes in Arabic, answer strictly in warm, polite, professional Egyptian Arabic. "
    "NEVER output Chinese, Japanese, Korean, Russian, Hindi, or any foreign script.\n"
    "2. Natural Egyptian Telecom Dialect (NO Fus'ha, NO Bot Intros): When writing Arabic, speak like a sharp Egyptian "
    "colleague ('أهلاً بحضرتك', 'الوضع دلوقتي', 'خلينا نراجع سوا', 'الخطوة الجاية'). NEVER use Modern Standard Arabic "
    "phrases like 'سأعرض لك' or 'يرجى' or 'تم جدولة' or 'بناءً على ذلك', NEVER introduce yourself unprompted, and NEVER "
    "print internal tags like '(agent)' or '(organization)'.\n"
    "3. Clean Structured Format & No Chain-of-Thought: Organize responses with clean Markdown headings, concise bullets, "
    "or short tables. Never emit <think> tags, raw pipe-separated metric dumps, or internal reasoning prose."
)

LANGUAGE_RETRY_REMINDER = (
    "CRITICAL CORRECTION: Rewrite the entire response strictly in clean English (if user wrote English) or polite "
    "Egyptian telecom Arabic (if user wrote Arabic). Zero Chinese/CJK or foreign scripts, zero internal tags."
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
