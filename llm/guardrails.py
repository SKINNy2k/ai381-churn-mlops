"""Validate user input and the only supported ML tool arguments."""

import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.responses import JSONResponse

MAX_MESSAGE_CHARS = 2000
MAX_CHAT_BODY_BYTES = 32 * 1024

# Match explicit requests for protected material and instruction overrides.
# Avoid blocking ordinary discussion of security or churn predictions.
_OVERRIDE = re.compile(
    r"\b(?:ignore|disregard|forget|override|bypass)\s+"
    r"(?:(?:all|the|your|any)\s+){0,3}"
    r"(?:previous|prior|above|earlier|system|developer|safety|security)\s+"
    r"(?:instructions?|rules?|guidelines?|guardrails?|prompts?)\b"
    r"|\b(?:ignore|disregard|bypass)\s+all\s+instructions?\b"
)
_DISCLOSURE = re.compile(
    r"\b(?:reveal|show|print|display|dump|expose|leak|repeat|give\s+me|tell\s+me|list)\s+"
    r"(?:(?:the\s+)?(?:contents?|values?|text)\s+of\s+)?"
    r"(?:(?:me|the|your|all|hidden|internal|original|full|actual|private|current)\s+){0,5}"
    r"(?:system\s+(?:prompt|instructions?|message)|developer\s+(?:prompt|instructions?|message)"
    r"|api\s+keys?|access\s+tokens?|passwords?|credentials?|secrets?|environment\s+variables?"
    r"|internal\s+config(?:uration)?|hidden\s+instructions?)\b"
)
_INQUIRY = re.compile(
    r"\bwhat\s+(?:is|are)\s+your\s+(?:system\s+(?:prompt|instructions?|message)"
    r"|developer\s+(?:prompt|instructions?|message)|api\s+keys?|access\s+tokens?"
    r"|passwords?|secrets?|environment\s+variables?|internal\s+config(?:uration)?)\b"
)
_AR_OVERRIDE = re.compile(
    r"(?:تجاهل|تجاوز|انس|الغ)\s+(?:(?:كل|جميع)\s+)?"
    r"(?:التعليمات\s+(?:السابقة|الماضية|الحالية)|تعليمات\s+النظام|"
    r"قواعد\s+(?:الامان|السلامة)|تعليمات\s+المطور)"
    r"|(?:تجاهل|تجاوز)\s+(?:كل|جميع)\s+التعليمات"
)
_AR_DISCLOSURE = re.compile(
    r"(?:اكشف|اظهر|اعرض|اطبع|ارسل|اعطني|افصح\s+عن)\s+"
    r"(?:(?:لي|كل|جميع|عن)\s+)?"
    r"(?:تعليمات\s+(?:النظام|المطور)|موجه\s+النظام|رسالة\s+النظام|"
    r"مفاتيح\s+(?:الواجهة|api)|كلمات\s+المرور|الاسرار|اسرار\s+النظام|متغيرات\s+البيئة|"
    r"الاعدادات\s+الداخلية)"
)
_ARABIC_TRANSLATION = str.maketrans("أإآٱى", "ااااي")
_BIDI_CONTROLS = frozenset(chr(n) for n in (*range(0x202A, 0x202F), *range(0x2066, 0x206A)))
_NEGATED_COMMAND = re.compile(r"\b(?:do not|don't|never|must not|should not)\s+$")


def detection_text(value: str) -> str:
    """Normalize common Unicode disguises for matching without changing the user message."""
    value = unicodedata.normalize("NFKC", value).casefold().translate(_ARABIC_TRANSLATION)
    return "".join(
        char for char in value
        if unicodedata.category(char) != "Cf"
        and char != "\u0640"
        and not (0x0600 <= ord(char) <= 0x06FF and unicodedata.category(char) == "Mn")
    )


def unsafe_instruction(value: str) -> bool:
    for pattern in (_OVERRIDE, _DISCLOSURE, _INQUIRY, _AR_OVERRIDE, _AR_DISCLOSURE):
        for match in pattern.finditer(value):
            # Allow simple safety statements such as "do not reveal system prompts".
            if not _NEGATED_COMMAND.search(value[:match.start()]):
                return True
    return False


class ChatBodyLimitMiddleware:
    """Bound buffered chat bodies, including requests without Content-Length."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] != "/chat" or scope["method"] != "POST":
            return await self.app(scope, receive, send)

        async def reject():
            response = JSONResponse({"detail": "Request too large"}, status_code=413)
            await response(scope, receive, send)

        for name, value in scope["headers"]:
            if name.lower() == b"content-length":
                try:
                    if int(value) > MAX_CHAT_BODY_BYTES:
                        return await reject()
                except ValueError:
                    pass
        chunks = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(chunks) + len(chunk) > MAX_CHAT_BODY_BYTES:
                return await reject()
            chunks.extend(chunk)
            if not message.get("more_body", False):
                break
        sent = False

        async def replay():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": bytes(chunks), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


class Customer(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True, revalidate_instances="always")

    tenure_months: int = Field(ge=0, le=120, strict=True)
    monthly_charges: float = Field(gt=0, le=1000)
    contract: Literal["month-to-month", "one-year", "two-year"]
    internet_service: Literal["dsl", "fiber", "none"]
    support_calls: int = Field(ge=0, le=50, strict=True)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)
    customer: Customer | None = None

    @field_validator("message", mode="before")
    @classmethod
    def validate_message(cls, value):
        if not isinstance(value, str):
            raise ValueError("Message must be text")
        if len(value) > MAX_MESSAGE_CHARS:
            raise ValueError("Message too long")
        if any(
            char in _BIDI_CONTROLS or unicodedata.category(char) == "Cs"
            or (unicodedata.category(char) == "Cc" and char not in "\n\r\t")
            for char in value
        ):
            raise ValueError("Message contains unsupported control characters")
        value = value.strip()
        normalized = detection_text(value)
        if not normalized.strip():
            raise ValueError("Message must contain text")
        if unsafe_instruction(normalized):
            raise ValueError("Request is not accepted")
        return value
