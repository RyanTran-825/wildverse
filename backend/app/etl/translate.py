"""Dịch bài Wikipedia tiếng Anh sang tiếng Việt bằng AI: Gemini (gói miễn phí) hoặc Claude.

Dùng khi loài chưa có bài Wikipedia tiếng Việt, hoặc bài tiếng Việt quá ngắn so với bản tiếng Anh.
Bản dịch lưu ở cột riêng (article_vi_ai, description_vi_ai), không ghi đè nội dung gốc, và giao
diện ghi rõ đây là bản dịch máy (giấy phép CC BY-SA của Wikipedia yêu cầu nêu rõ đã thay đổi).

Mô hình trả kết quả theo một JSON schema cố định (Claude: qua "tool"; Gemini: chế độ JSON),
rồi được kiểm tra lại: đúng số mục, đúng cấp mục như bản gốc mới được nhận.
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)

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
- BẮT BUỘC dịch cả tiêu đề mục ("title") sang tiếng Việt, ví dụ "Description" -> "Mô tả", \
"Habitat" -> "Môi trường sống", "Subspecies" -> "Phân loài". Trả về ĐÚNG số mục, đúng thứ tự, \
đúng "level" như bản gốc.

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
        caller = gemini_caller(s.gemini_api_key or "", s.gemini_model, thinking=s.gemini_thinking)
        return caller, s.gemini_model
    return anthropic_caller(s.claude_model), s.claude_model


# ---------------------------------------------------------------- Gemini (Google AI Studio)

GEMINI_API = "https://generativelanguage.googleapis.com/v1beta"


def _strip_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text.strip()


def _retry_delay(response: httpx.Response, attempt: int) -> float:
    """Số giây cần chờ khi Gemini báo hết lượt: theo RetryInfo trong lỗi nếu có (vd. "37s")."""
    try:
        for detail in response.json().get("error", {}).get("details", []):
            match = re.fullmatch(r"(\d+(?:\.\d+)?)s", str(detail.get("retryDelay", "")))
            if match:
                return min(float(match.group(1)) + 1, 65)
    except ValueError:
        pass
    return 15.0 * (attempt + 1)


def gemini_caller(
    api_key: str, model: str, client: httpx.Client | None = None, thinking: str | None = None
) -> ModelCaller:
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
        if thinking:
            # Gemini 3 mặc định "suy nghĩ" ở mức medium trước khi trả lời: chậm mà dịch thì
            # không cần. Đặt mức thấp nhất model hỗ trợ (3.8 Flash: low; Flash-Lite: minimal).
            body["generationConfig"]["thinkingConfig"] = {"thinkingLevel": thinking}
        url = f"{GEMINI_API}/models/{model}:generateContent"
        for attempt in range(5):
            started = time.monotonic()
            response = http.post(url, json=body, headers={"x-goog-api-key": api_key})
            log.info(
                "Gemini %s: HTTP %s sau %.1fs (%s ký tự gửi đi)",
                model,
                response.status_code,
                time.monotonic() - started,
                len(content),
            )
            config = body["generationConfig"]
            if response.status_code == 400 and "thinkingConfig" in config:
                config.pop("thinkingConfig")  # model không nhận mức này: dùng mặc định của model
                continue
            if response.status_code in (429, 500, 503) and attempt < 4:
                wait = _retry_delay(response, attempt)
                log.warning(
                    "Gemini HTTP %s (hết lượt/quá tải): chờ %.0fs rồi thử lại",
                    response.status_code,
                    wait,
                )
                time.sleep(wait)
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


# Tiêu đề mục hay gặp trên Wikipedia: phòng khi mô hình quên dịch tiêu đề
TITLE_GLOSSARY = {
    "description": "Mô tả",
    "habitat": "Môi trường sống",
    "subspecies": "Phân loài",
    "taxonomy": "Phân loại học",
    "systematics": "Hệ thống học",
    "taxonomy and systematics": "Phân loại và hệ thống học",
    "distribution": "Phân bố",
    "distribution and habitat": "Phân bố và môi trường sống",
    "range": "Phạm vi phân bố",
    "behaviour": "Tập tính",
    "behavior": "Tập tính",
    "behaviour and ecology": "Tập tính và sinh thái",
    "behavior and ecology": "Tập tính và sinh thái",
    "ecology": "Sinh thái học",
    "diet": "Thức ăn",
    "feeding": "Kiếm ăn",
    "diet and feeding": "Thức ăn và kiếm ăn",
    "breeding": "Sinh sản",
    "reproduction": "Sinh sản",
    "conservation": "Bảo tồn",
    "status": "Tình trạng",
    "conservation status": "Tình trạng bảo tồn",
    "threats": "Mối đe dọa",
    "etymology": "Từ nguyên",
    "evolution": "Tiến hóa",
    "anatomy": "Giải phẫu",
    "morphology": "Hình thái",
    "life cycle": "Vòng đời",
    "voice": "Tiếng kêu",
    "vocalizations": "Tiếng kêu",
    "in culture": "Trong văn hóa",
    "relationship with humans": "Quan hệ với con người",
    "uses": "Công dụng",
}


def _fix_title(original: str, translated: str) -> str:
    if translated.strip().lower() == original.strip().lower():
        return TITLE_GLOSSARY.get(original.strip().lower(), translated)
    return translated


CHUNK_CHARS = 5000  # bài dài chia thành nhiều phần cỡ này, dịch song song
PARALLEL = 4  # số phần dịch cùng lúc (gói miễn phí của Gemini giới hạn vài yêu cầu mỗi phút)


def _chunks(sections: list[dict], limit: int = CHUNK_CHARS) -> list[list[dict]]:
    """Gom các mục liền nhau thành từng phần không quá `limit` ký tự (giữ nguyên thứ tự)."""
    chunks: list[list[dict]] = [[]]
    size = 0
    for section in sections:
        length = len(section["title"]) + len(section["text"])
        if chunks[-1] and size + length > limit:
            chunks.append([])
            size = 0
        chunks[-1].append(section)
        size += length
    return chunks


def _translate_chunk(
    call: ModelCaller, header: str, description: str, sections: list[dict]
) -> tuple[str, list[dict]]:
    source = {"description": description, "sections": sections}
    content = f"{header}Bài cần dịch (JSON):\n{json.dumps(source, ensure_ascii=False)}"
    result = call(SYSTEM_PROMPT, content, TOOL_SCHEMA)

    out_sections = result.get("sections") or []
    if len(out_sections) != len(sections):
        raise TranslationError(f"Số mục không khớp: gốc {len(sections)}, dịch {len(out_sections)}")
    for original, translated in zip(sections, out_sections, strict=True):
        if translated.get("level") != original["level"]:
            raise TranslationError("Cấp mục không khớp bản gốc")
        if original["text"].strip() and not str(translated.get("text", "")).strip():
            raise TranslationError("Một mục có nội dung bị dịch thành rỗng")
    clean = [
        {
            "title": _fix_title(o["title"], str(t.get("title", ""))),
            "level": int(t["level"]),
            "text": str(t["text"]),
        }
        for o, t in zip(sections, out_sections, strict=True)
    ]
    return str(result.get("description") or "").strip(), clean


def translate_article(
    call: ModelCaller,
    model: str,
    scientific_name: str,
    vi_names: list[str],
    description: str | None,
    sections: list[dict] | None,
    on_first: Callable[[str | None, list[dict]], None] | None = None,
) -> Translation:
    """Dịch đoạn tóm tắt và các mục của bài tiếng Anh. Kiểm tra cấu trúc trước khi nhận.

    Bài dài được chia thành nhiều phần (theo ranh giới mục) và dịch song song, nên thời gian chờ
    bằng phần lâu nhất chứ không phải cả bài. Mỗi phần gửi kèm tên loài và tên tiếng Việt đã biết
    để cách gọi thống nhất giữa các phần.
    """
    source = [
        {"title": s.get("title", ""), "level": s.get("level", 2), "text": s.get("text", "")}
        for s in sections or []
    ]
    known = ", ".join(vi_names) if vi_names else "(chưa có, giữ tên khoa học)"
    header = f"Loài: {scientific_name}\nTên tiếng Việt đã biết: {known}\n\n"
    chunks = _chunks(source) if source else [[]]
    # Đoạn tóm tắt đi cùng phần đầu tiên
    jobs = [((description or "") if i == 0 else "", chunk) for i, chunk in enumerate(chunks)]
    with ThreadPoolExecutor(min(PARALLEL, len(jobs))) as pool:
        futures = [pool.submit(_translate_chunk, call, header, *job) for job in jobs]
        first = futures[0].result()
        if on_first and len(futures) > 1:
            # Phần đầu (tóm tắt + mở bài) xong trước: cho người đọc xem ngay
            on_first(first[0] or None, first[1])
        results = [first] + [f.result() for f in futures[1:]]

    translated_description = results[0][0] or None
    out_sections = [section for _, part in results for section in part]
    return Translation(
        description=translated_description if description else None,
        sections=out_sections or None,
        model=model,
    )
