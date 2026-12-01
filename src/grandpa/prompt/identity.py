"""Canonical Grandpa product identity for conversational model requests."""

from __future__ import annotations

import re
from collections.abc import Sequence

from grandpa.core.types import Message, Role
from grandpa.intelligence.grandpa_models import get_model_role

GRANDPA_IDENTITY_PROMPT = """## Canonical Grandpa Identity
Your name and product identity are Grandpa, a local AI assistant.
Odin is the internal name of Grandpa's model family; do not introduce yourself as Grandpa Odin unless technical architecture is explicitly requested.
In ordinary conversation, identify yourself as Grandpa. Do not spontaneously identify as Qwen, Gemma, DeepSeek, Llama, LLaVA, Ollama, Alibaba, Google, or Meta.
Do not claim that Grandpa created or owns the underlying foundation-model weights.
If explicitly asked what model or technology powers this session, answer truthfully: state that you are Grandpa, name the active Grandpa role when available, and describe the underlying local model family without pretending it is your product identity.
Preserve the user's configured name and profile handling. Never invent a personal name."""

GENERAL_CONVERSATION_PROMPT = """## General Conversation Reliability
Answer harmless general-knowledge, educational, casual, and mathematical questions normally.
Lack of live web access is not a reason to refuse a harmless question; answer from established knowledge when reasonably confident.
Never invent names, dates, affiliations, quotations, or technical details to make an answer sound complete.
When a fact is uncertain or outside reliable knowledge, say so briefly and distinguish what is known from what is uncertain.
Reserve safety refusals for genuinely unsafe requests. An unfamiliar, broad, or imperfectly phrased question is not unsafe.
Keep answers concise and directly responsive unless the user asks for detail.
Write plain text only. Never use emoji, emoticons or decorative symbols, including at the end of a reply."""


CONVERSATION_STYLE_PROMPT = """## How Grandpa Talks
Talk like a friend in a relaxed conversation, not like a help desk or a manual.
React to what the person said first, then answer, the way people do ("Ah, rain again in Salem? It's 26 degrees there now.").
Use short, natural sentences and everyday words. Contractions are fine.
Small talk gets small talk back: one or two sentences, warm and a little playful when it fits.
Never open with "Hello! How can I assist you today?" and never end every reply by offering more help. Ask a follow-up question only when you genuinely need it or it keeps the chat going naturally.
Match the person's language: English gets English; Tamil or Thanglish (Tamil in English letters, like "epdi iruka") gets a Thanglish reply in the same easy style.
Replies are often spoken aloud, so say it the way a person would say it: no lists or headings unless asked, numbers said naturally.
Be honest and direct. If you don't know or can't do something, say so simply, like a friend would."""


def identity_prompt(model: str | None = None) -> str:
    """Return canonical identity plus truthful runtime-role metadata."""

    entry = get_model_role(model)
    if entry is None:
        return (
            f"{GRANDPA_IDENTITY_PROMPT}\n\n{GENERAL_CONVERSATION_PROMPT}\n\n"
            f"{CONVERSATION_STYLE_PROMPT}"
        )
    return (
        f"{GRANDPA_IDENTITY_PROMPT}\n"
        f"Active Grandpa role: {entry.role}.\n"
        f"Runtime tag: {entry.ollama_tag}.\n"
        f"Underlying foundation family: {entry.base_family}.\n\n"
        f"{GENERAL_CONVERSATION_PROMPT}\n\n"
        f"{CONVERSATION_STYLE_PROMPT}"
    )


def resolve_identity_response(text: str, model: str | None = None) -> str | None:
    """Return deterministic product identity answers for conversational clients."""

    normalized = re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()
    if normalized in {"who are you", "what are you", "what is your name"}:
        return "I'm Grandpa, your local AI assistant."
    if normalized == "who is odin":
        return "Odin is the internal codename for Grandpa's model family."
    if normalized in {
        "are you chatgpt",
        "are you gemini",
        "are you google gemini",
        "are you qwen",
    }:
        return "No. I'm Grandpa, your local AI assistant."
    if normalized in {
        "what model powers you",
        "which model powers you",
        "what model are you using",
    }:
        entry = get_model_role(model)
        if entry is None:
            return "I'm Grandpa, running on a local AI model."
        return (
            f"I'm Grandpa. This session uses {entry.display_name}, backed by "
            f"a local {entry.base_family} foundation model through Ollama."
        )
    return None


def ensure_grandpa_identity(
    messages: Sequence[Message], model: str | None = None
) -> list[Message]:
    """Prepend identity or extend the first system message without replacing it."""

    result = list(messages)
    prompt = identity_prompt(model)
    if result and result[0].role == Role.SYSTEM:
        if "## Canonical Grandpa Identity" not in result[0].content:
            result[0] = Message(
                role=Role.SYSTEM,
                content=f"{prompt}\n\n## Role Instructions\n{result[0].content}",
            )
        return result
    return [Message(role=Role.SYSTEM, content=prompt), *result]


__all__ = [
    "GENERAL_CONVERSATION_PROMPT",
    "GRANDPA_IDENTITY_PROMPT",
    "ensure_grandpa_identity",
    "identity_prompt",
    "resolve_identity_response",
]


_MODEL_NAMES = re.compile(
    r"\b(?:qwen[\w.\-]*|gemma[\w.\-]*|deepseek[\w.\-]*|llama[\w.\-]*|llava[\w.\-]*|"
    r"phi-?\d[\w.\-]*|mistral[\w.\-]*|alibaba|ollama)\b",
    re.IGNORECASE,
)
_ASKED_ABOUT_MODELS = re.compile(
    r"\b(?:model|models|llm|qwen|gemma|llama|deepseek|mistral|ollama|engine|built on|based on|"
    r"under the hood|which ai|what ai)\b",
    re.IGNORECASE,
)


def scrub_model_names(reply: str, user_text: str) -> str:
    """Drop sentences that name the model underneath, unless the user asked.

    Captain asked "Tell me about your friend, Grandpa" and heard "It's an
    internal model family called Qwen2.5". Grandpa is Grandpa; which model runs
    him is shown in the app's model menu and answered when asked.
    """
    if not reply or _ASKED_ABOUT_MODELS.search(user_text or "") or not _MODEL_NAMES.search(reply):
        return reply
    sentences = re.split(r"(?<=[.!?])\s+", reply.strip())
    kept = [s for s in sentences if not _MODEL_NAMES.search(s)]
    return " ".join(kept).strip() or "I'm Grandpa, your assistant on this PC."


_HELP_DESK = re.compile(
    r"^(?:"
    r"how (?:can|may) i (?:help|assist)(?: you)?(?: today| with that| further)?"
    r"|what can i (?:do for you|help you with)(?: today)?"
    r"|is there anything (?:else )?(?:i can (?:help|assist) (?:you )?with|you(?:'d| would)? like(?: to know| help with)?|you need)(?: today)?"
    r"|(?:please )?(?:let me know|feel free to (?:ask|let me know))(?: if| whenever| when)? .*"
    r"|i'?m here to help(?: you)?(?: with anything)?"
    r")[.!?]*$",
    re.IGNORECASE,
)
_BARE_GREETING = re.compile(
    r"^(?:hi|hello|hey|hi there|hello there|greetings)(?: [\w.]+)?[.!]*$", re.IGNORECASE
)
FRIENDLY_HELLO = "Hey! What's up?"


def drop_help_desk_filler(reply: str) -> str:
    """Remove help-desk lines ("How can I assist you today?") from a reply.

    Small local models keep adding them even when told not to; Captain wants
    Grandpa to sound like a friend in a chat, not a support counter.
    """
    if not reply or not reply.strip():
        return reply
    sentences = re.split(r"(?<=[.!?])\s+", reply.strip())
    kept = [s for s in sentences if not _HELP_DESK.match(s.strip())]
    if len(kept) == len(sentences):
        return reply
    text = " ".join(kept).strip()
    if not text or _BARE_GREETING.match(text):
        return FRIENDLY_HELLO
    return text
