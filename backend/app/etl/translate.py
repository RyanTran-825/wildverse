"""Dịch bài Wikipedia tiếng Anh sang tiếng Việt bằng AI: Gemini (gói miễn phí) hoặc Claude.

Dùng khi loài chưa có bài Wikipedia tiếng Việt, hoặc bài tiếng Việt quá ngắn so với bản tiếng Anh.
Bản dịch lưu ở cột riêng (article_vi_ai, description_vi_ai), không ghi đè nội dung gốc, và giao
diện ghi rõ đây là bản dịch máy (giấy phép CC BY-SA của Wikipedia yêu cầu nêu rõ đã thay đổi).

Mô hình trả kết quả theo một JSON schema cố định (Claude: qua "tool"; Gemini: chế độ JSON),
rồi được kiểm tra lại: đúng số mục, đúng cấp mục như bản gốc mới được nhận.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import get_settings

# Hàm gọi mô hình: (system, nội dung gửi, schema của tool) -> dữ liệu tool trả về.
# Test thay bằng bản giả; chạy thật dùng anthropic_caller().
ModelCaller = Callable[[str, str, dict], dict]

TOOL_NAME = "save_translation"

SYSTEM_PROMPT = """Bạn là biên dịch viên khoa học, dịch bài bách khoa về sinh vật từ tiếng Anh \
sang tiếng Việt cho WILDVERSE, một bách khoa đa dạng sinh học.

Yêu cầu:
- Tiếng Việt tự nhiên, chuẩn mực, văn phong bách khoa; dịch trọn ý, không thêm, không bớt, \
không bình luận.
- Giữ NGUYÊN tên khoa học (Latin) của mọi loài, chi, họ, bộ..., không phiên âm.
- Tên tiếng Việt của loài: CHỈ dùng tên có trong mục "Tên tiếng Việt đã biết". Không tự đặt \
hay đoán tên tiếng Việt cho bất kỳ loài nào khác; với loài khác, giữ tên khoa học, hoặc giữ \
tên tiếng Anh trong ngoặc kép nếu bản gốc chỉ có tên tiếng Anh.
- Bậc phân loại: dịch tên bậc và giữ tên khoa học, ví dụ "family Felidae" -> "họ Felidae", \
"order Squamata" -> "bộ Squamata", "genus" -> "chi", "species" -> "loài", \
"subspecies" -> "phân loài".
- Thuật ngữ sinh học dùng từ chuẩn trong sách giáo khoa và tài liệu khoa học tiếng Việt.
- Giữ nguyên số liệu, đơn vị đo, năm, tên người, tên địa danh quốc tế (địa danh Việt Nam \
viết đúng tiếng Việt).
- Giữ cách xuống dòng giữa các đoạn ("\\n").
- Dịch cả tiêu đề mục. Trả về ĐÚNG số mục, đúng thứ tự, đúng "level" như bản gốc.

Trả về toàn bộ bản dịch theo đúng cấu trúc JSON được yêu cầu \
(khóa "description" và "sections")."""

TOOL_SCHEMA = {
    "type": "object",
    "properties": {
        "description": {
            "type": "string",
            "description": "Bản dịch đoạn tóm tắt (rỗng nếu bản gốc không có).",
        },
        "sections": {
            "type": "array",
            "description": "Các mục của bài, đúng số lượng và thứ tự như bản gốc.",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "level": {"type": "integer"},
                    "text": {"type": "string"},
                },
                "required": ["title", "level", "text"],
            },
        },
    },
    "required": ["description", "sections"],
}


class TranslationError(Exception):
    """Mô hình trả kết quả không khớp cấu trúc bài gốc."""


@dataclass
class Translation:
    description: str | None
    sections: list[dict] | None
    model: str


def provider() -> str | None:
    """Nhà cung cấp dùng để dịch, hoặc None nếu chưa cấu hình key nào (tắt tính năng)."""
    s = get_settings()
    choice = s.translate_provider.lower()
    if choice in ("gemini", "auto") and s.gemini_api_key:
        return "gemini"
    if choice in ("claude", "auto") and s.anthropic_api_key:
        return "claude"
    return None


def translation_enabled() -> bool:
    return provider() is not None


def default_caller() -> tuple[ModelCaller, str]:
    """(hàm gọi mô hình, tên mô hình) theo cấu hình hiện tại."""
    s = get_settings()
    if provider() == "gemini":
        return gemini_caller(s.gemini_api_key or "", s.gemini_model), s.gemini_model
    return anthropic_caller(s.claude_model), s.claude_model


# ---------------------------------------------------------------- Gemini (Google AI Studio)

GEMINI_API = "https://generativelanguage.googleapis.com/v1beta"


def _strip_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text.strip()


def gemini_caller(api_key: str, model: str, client: httpx.Client | None = None) -> ModelCaller:
    """Gọi Gemini qua REST, trả lời ở chế độ JSON theo schema.

    Gói miễn phí giới hạn vài yêu cầu mỗi phút: gặp 429 thì chờ rồi thử lại.
    """
    http = client or httpx.Client(timeout=240)

    def call(system: str, content: str, schema: dict) -> dict:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": content}]}],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 32000,
                "responseMimeType": "application/json",
                "responseJsonSchema": schema,
            },
        }
        url = f"{GEMINI_API}/models/{model}:generateContent"
        for attempt in range(4):
            response = http.post(url, json=body, headers={"x-goog-api-key": api_key})
            if response.status_code in (429, 500, 503) and attempt < 3:
                time.sleep(15 * (attempt + 1))  # hết lượt trong phút (gói miễn phí) / quá tải
                continue
            response.raise_for_status()
            break
        data = response.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise TranslationError(f"Gemini không trả kết quả: {data.get('promptFeedback')}")
        parts = candidates[0].get("content", {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        try:
            return json.loads(_strip_fence(text))
        except json.JSONDecodeError as exc:
            reason = candidates[0].get("finishReason")
            raise TranslationError(f"Gemini trả JSON không hợp lệ (finishReason={reason})") from exc

    return call


# ---------------------------------------------------------------- Claude (Anthropic)


def anthropic_caller(model: str) -> ModelCaller:
    """Gọi Claude qua Anthropic API (dùng streaming: bài dài có thể mất hơn một phút)."""
    import anthropic  # chỉ cần khi dịch thật bằng Claude

    client = anthropic.Anthropic(api_key=get_settings().anthropic_api_key, max_retries=3)

    def call(system: str, content: str, schema: dict) -> dict:
        with client.messages.stream(
            model=model,
            max_tokens=32000,
            system=system,
            tools=[
                {
                    "name": TOOL_NAME,
                    "description": "Lưu bản dịch tiếng Việt của bài viết.",
                    "input_schema": schema,
                }
            ],
            tool_choice={"type": "tool", "name": TOOL_NAME},
            messages=[{"role": "user", "content": content}],
        ) as stream:
            message = stream.get_final_message()
        for block in message.content:
            if block.type == "tool_use" and block.name == TOOL_NAME:
                return dict(block.input)
        raise TranslationError(f"Mô hình không trả bản dịch (stop_reason={message.stop_reason})")

    return call


def translate_article(
    call: ModelCaller,
    model: str,
    scientific_name: str,
    vi_names: list[str],
    description: str | None,
    sections: list[dict] | None,
) -> Translation:
    """Dịch đoạn tóm tắt và các mục của bài tiếng Anh. Kiểm tra cấu trúc trước khi nhận."""
    source: dict[str, Any] = {
        "description": description or "",
        "sections": [
            {"title": s.get("title", ""), "level": s.get("level", 2), "text": s.get("text", "")}
            for s in sections or []
        ],
    }
    known = ", ".join(vi_names) if vi_names else "(chưa có, giữ tên khoa học)"
    content = (
        f"Loài: {scientific_name}\n"
        f"Tên tiếng Việt đã biết: {known}\n\n"
        "Bài cần dịch (JSON):\n"
        f"{json.dumps(source, ensure_ascii=False)}"
    )
    result = call(SYSTEM_PROMPT, content, TOOL_SCHEMA)

    out_sections = result.get("sections") or []
    if len(out_sections) != len(source["sections"]):
        raise TranslationError(
            f"Số mục không khớp: gốc {len(source['sections'])}, dịch {len(out_sections)}"
        )
    for original, translated in zip(source["sections"], out_sections, strict=True):
        if translated.get("level") != original["level"]:
            raise TranslationError("Cấp mục không khớp bản gốc")
        if original["text"].strip() and not str(translated.get("text", "")).strip():
            raise TranslationError("Một mục có nội dung bị dịch thành rỗng")

    translated_description = str(result.get("description") or "").strip() or None
    return Translation(
        description=translated_description if description else None,
        sections=[
            {"title": str(t.get("title", "")), "level": int(t["level"]), "text": str(t["text"])}
            for t in out_sections
        ]
        or None,
        model=model,
    )
