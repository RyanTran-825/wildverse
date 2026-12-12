import json

import httpx
import pytest

from app.api import species as species_api
from app.etl import enrich
from app.etl.translate import (
    SYSTEM_PROMPT,
    TOOL_SCHEMA,
    TranslationError,
    gemini_caller,
    translate_article,
)
from app.main import app
from app.models import Species, SpeciesName

ARTICLE_EN = [
    {"title": "", "level": 1, "text": "The tiger is the largest living cat species.\nSecond."},
    {"title": "Description", "level": 2, "text": "The tiger has a striped coat. " * 10},
    {"title": "Size", "level": 3, "text": "Males weigh up to 300 kg."},
]


def fake_caller(seen: list | None = None, drop_last: bool = False):
    """Mô hình giả: "dịch" đúng các mục được gửi tới bằng cách gắn tiền tố [vi]."""

    def call(system: str, content: str, schema: dict) -> dict:
        if seen is not None:
            seen.append((system, content))
        source = json.loads(content.split("Bài cần dịch (JSON):\n", 1)[1])
        sections = [
            {"title": f"[vi] {s['title']}", "level": s["level"], "text": f"[vi] {s['text']}"}
            for s in source["sections"]
        ]
        description = f"[vi] {source['description']}" if source["description"] else ""
        return {"description": description, "sections": sections[:-1] if drop_last else sections}

    return call


def test_translate_article_keeps_structure_and_passes_known_names():
    seen: list = []
    result = translate_article(
        fake_caller(seen), "model-x", "Panthera tigris", ["Hổ"], "The tiger...", ARTICLE_EN
    )
    assert [(s["title"], s["level"]) for s in result.sections] == [
        ("[vi] ", 1),
        ("[vi] Description", 2),
        ("[vi] Size", 3),
    ]
    assert result.description == "[vi] The tiger..."
    assert result.model == "model-x"
    system, content = seen[0]
    assert system == SYSTEM_PROMPT
    assert "Tên tiếng Việt đã biết: Hổ" in content
    assert "Panthera tigris" in content


def test_translate_article_rejects_missing_sections():
    with pytest.raises(TranslationError):
        translate_article(fake_caller(drop_last=True), "m", "Panthera tigris", [], None, ARTICLE_EN)


@pytest.fixture
def tiger(db_session, monkeypatch):
    monkeypatch.setattr(enrich, "translation_enabled", lambda: True)
    species = Species(
        slug="panthera-tigris",
        scientific_name="Panthera tigris",
        rank="species",
        status="published",
        is_cv_supported=False,
        description_en="The tiger is the largest living cat species.",
        article_en=ARTICLE_EN,
        content_version=enrich.CONTENT_VERSION,
    )
    species.names.append(SpeciesName(name="Hổ", language="vi", source="COL"))
    db_session.add(species)
    db_session.commit()
    with enrich._state_lock:
        enrich._translating.clear()
        enrich._translate_failed_at.clear()
        enrich._translate_budget.clear()
    return species


def test_needs_translation(tiger, monkeypatch):
    assert enrich.needs_translation(tiger)
    tiger.article_vi = [{"title": "", "level": 1, "text": "Hổ là loài mèo lớn nhất. " * 40}]
    assert not enrich.needs_translation(tiger)  # bài tiếng Việt đủ dài: không cần dịch
    tiger.article_vi = None
    monkeypatch.setattr(enrich, "translation_enabled", lambda: False)
    assert not enrich.needs_translation(tiger)  # chưa có API key: tắt tính năng


def test_run_translation_saves_result(db_session, tiger):
    def session_factory():
        return db_session

    enrich.schedule_translation(tiger.id)
    enrich.run_translation(tiger.id, session_factory, caller=(fake_caller(), "model-x"))
    tiger = db_session.get(Species, tiger.id)  # run_translation đóng session khi xong
    assert tiger.article_vi_ai[1]["title"] == "[vi] Description"
    assert tiger.description_vi_ai == "[vi] The tiger is the largest living cat species."
    assert tiger.translation_model == "model-x"
    assert tiger.translated_at is not None
    assert not enrich.translation_pending(tiger.id)
    assert not enrich.needs_translation(tiger)  # đã dịch: không dịch lại


def test_detail_schedules_translation_only_for_vietnamese_page(api_client, tiger):
    calls: list = []
    app.dependency_overrides[species_api.get_translation_runner] = lambda: calls.append
    api_client.get("/api/v1/species/panthera-tigris", params={"lang": "en"})
    assert calls == []
    body = api_client.get("/api/v1/species/panthera-tigris", params={"lang": "vi"}).json()
    assert calls == [tiger.id]
    assert body["translation_pending"] is True
    api_client.get("/api/v1/species/panthera-tigris", params={"lang": "vi"})
    assert calls == [tiger.id]  # đang dịch: không xếp hàng lần nữa


def test_daily_limit(tiger, monkeypatch):
    monkeypatch.setattr(
        enrich, "get_settings", lambda: type("S", (), {"translate_daily_limit": 0})()
    )
    assert enrich.schedule_translation(tiger.id) is False


def test_gemini_caller_sends_schema_and_parses_json():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        answer = {"description": "Hổ.", "sections": []}
        # Gemini đôi khi bọc JSON trong khối ```json ... ```
        text = "```json\n" + json.dumps(answer, ensure_ascii=False) + "\n```"
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]})

    call = gemini_caller(
        "key-123", "gemini-x", httpx.Client(transport=httpx.MockTransport(handler))
    )
    assert call("hệ thống", "nội dung", TOOL_SCHEMA) == {"description": "Hổ.", "sections": []}
    request = seen[0]
    assert request.url.path.endswith("/models/gemini-x:generateContent")
    assert request.headers["x-goog-api-key"] == "key-123"
    body = json.loads(request.content)
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    assert body["generationConfig"]["responseJsonSchema"] == TOOL_SCHEMA
    assert body["systemInstruction"]["parts"][0]["text"] == "hệ thống"


def test_provider_choice(monkeypatch):
    from app.etl import translate

    def settings(**kw):
        base = {"translate_provider": "auto", "gemini_api_key": None, "anthropic_api_key": None}
        return lambda: type("S", (), base | kw)()

    monkeypatch.setattr(translate, "get_settings", settings())
    assert translate.provider() is None  # không có key: tắt dịch
    monkeypatch.setattr(translate, "get_settings", settings(anthropic_api_key="a"))
    assert translate.provider() == "claude"
    monkeypatch.setattr(
        translate, "get_settings", settings(anthropic_api_key="a", gemini_api_key="g")
    )
    assert translate.provider() == "gemini"  # có cả hai: ưu tiên gói miễn phí


def test_long_article_is_split_and_reassembled_in_order():
    from app.etl import translate

    long = [
        {"title": f"Mục {i}", "level": 2, "text": "x" * 1500} for i in range(7)
    ]  # ~10.500 ký tự, 5.000 mỗi phần -> 3 phần
    seen: list = []
    result = translate.translate_article(
        fake_caller(seen), "m", "Panthera tigris", [], "Tóm tắt", long
    )
    assert len(seen) == 3  # gửi 3 yêu cầu (chạy song song)
    assert [s["title"] for s in result.sections] == [f"[vi] Mục {i}" for i in range(7)]
    assert result.description == "[vi] Tóm tắt"  # tóm tắt chỉ đi cùng phần đầu
    with_description = [c for _, c in seen if '"description": "Tóm tắt"' in c]
    assert len(with_description) == 1


def test_gemini_thinking_level_and_fallback_when_rejected():
    bodies = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        bodies.append(body)
        if "thinkingConfig" in body["generationConfig"]:
            return httpx.Response(400, json={"error": {"message": "unsupported thinking level"}})
        text = json.dumps({"description": "", "sections": []})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    call = gemini_caller("k", "gemini-x", client, thinking="low")
    assert call("s", "c", TOOL_SCHEMA) == {"description": "", "sections": []}
    assert bodies[0]["generationConfig"]["thinkingConfig"] == {"thinkingLevel": "low"}
    assert "thinkingConfig" not in bodies[1]["generationConfig"]  # gửi lại không kèm mức suy nghĩ


def test_translation_starts_right_after_enrichment(db_session, tiger, monkeypatch):
    started = []
    monkeypatch.setattr(enrich, "submit_translation", lambda sid, factory: started.append(sid))
    monkeypatch.setattr(enrich, "needs_work", lambda species: False)

    def session_factory():
        return db_session

    enrich.request_translation_after_enrichment(tiger.id)
    enrich.schedule(tiger.id)
    enrich.run_enrichment(tiger.id, session_factory)
    assert started == [tiger.id]


def test_first_part_is_shown_before_the_rest():
    from app.etl import translate

    long = [{"title": f"Mục {i}", "level": 2, "text": "x" * 3000} for i in range(4)]
    shown = []
    result = translate.translate_article(
        fake_caller(),
        "m",
        "Panthera tigris",
        [],
        "Tóm tắt",
        long,
        on_first=lambda description, sections: shown.append((description, sections)),
    )
    assert len(shown) == 1
    description, first_sections = shown[0]
    assert description == "[vi] Tóm tắt"
    assert first_sections == result.sections[: len(first_sections)]
    assert len(first_sections) < len(result.sections)


def test_untranslated_common_titles_are_fixed():
    def lazy(system, content, schema):  # mô hình "quên" dịch tiêu đề
        source = json.loads(content.split("Bài cần dịch (JSON):\n", 1)[1])
        return {
            "description": "",
            "sections": [
                {"title": s["title"], "level": s["level"], "text": "đã dịch"}
                for s in source["sections"]
            ],
        }

    sections = [
        {"title": "Habitat", "level": 2, "text": "Lives in reeds."},
        {"title": "Zoo history", "level": 2, "text": "Kept in zoos."},
    ]
    result = translate_article(lazy, "m", "X y", [], None, sections)
    assert [s["title"] for s in result.sections] == ["Môi trường sống", "Zoo history"]


def test_retry_delay_follows_gemini_retry_info():
    from app.etl.translate import _retry_delay

    body = {"error": {"details": [{"@type": "RetryInfo", "retryDelay": "37s"}]}}
    assert _retry_delay(httpx.Response(429, json=body), 0) == 38
    assert _retry_delay(httpx.Response(503, text="quá tải"), 1) == 30


def test_partial_translation_still_needs_the_rest(tiger):
    tiger.article_vi_ai = [{"title": "Mở đầu", "level": 1, "text": "..."}]  # mới có phần đầu
    assert enrich.needs_translation(tiger)
