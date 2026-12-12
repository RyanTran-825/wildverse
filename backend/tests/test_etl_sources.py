"""Test các hàm đọc nguồn với những trường hợp gặp phải khi chạy dữ liệu thật."""

import httpx
import pytest

from app.etl.http import CachedClient
from app.etl.sources import (
    clean_vi_name,
    commons_license,
    gbif_vernacular_names,
    looks_scientific,
    phylopic_license,
    vi_name_from_extract,
)


@pytest.mark.parametrize(
    ("extract", "expected"),
    [
        # Câu mở đầu thật trên Wikipedia tiếng Việt (12/2026)
        ("Sẻ là một loài chim trong họ Passeridae.", "Sẻ"),
        ("Sáo nâu, là một loài chim thuộc Họ Sáo, nguồn gốc châu Á.", "Sáo nâu"),
        ("Cò trắng (danh pháp hai phần: Egretta garzetta) là loài cò nhỏ.", "Cò trắng"),
        (
            "Bướm phượng xanh lớn đốm đỏ, còn gọi là bướm phượng lớn hại cam quýt "
            "là một loài bướm thuộc họ Bướm phượng (Papilionidae).",
            "Bướm phượng xanh lớn đốm đỏ",
        ),
        (
            "Bướm phượng cánh chim chấm liền, tên khoa học Troides helena, là một loài bướm ngày.",
            "Bướm phượng cánh chim chấm liền",
        ),
        # Không đoán khi không chắc
        ("Passer montanus là một loài chim.", None),  # chính là tên khoa học
        ("Đây là một loài chim sống ở rừng nhiệt đới châu Á và nhiều nơi khác.", None),
        ("Một loài chim nhỏ.", None),  # không có " là "
    ],
)
def test_vi_name_from_extract(extract, expected):
    assert vi_name_from_extract(extract, "Passer montanus") == expected


def test_gbif_vernacular_dedupes_case_insensitively(tmp_path):
    payload = {
        "results": [
            {"vernacularName": "Eurasian Tree Sparrow", "language": "eng"},
            {"vernacularName": "Eurasian Tree Sparrow", "language": "eng"},
            {"vernacularName": "Eurasian tree sparrow", "language": "eng"},
            {"vernacularName": "Tree Sparrow", "language": "eng"},
            {"vernacularName": "Moineau friquet", "language": "fra"},
        ]
    }
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=payload))
    client = CachedClient(tmp_path, min_interval=0, client=httpx.Client(transport=transport))

    names = gbif_vernacular_names(client, 5231198)

    # cách viết phổ biến nhất được giữ, tiếng Pháp bị bỏ
    assert names == [("Eurasian Tree Sparrow", "en"), ("Tree Sparrow", "en")]


def test_client_retries_when_server_disconnects(tmp_path, monkeypatch):
    monkeypatch.setattr("app.etl.http.time.sleep", lambda _: None)  # không chờ thật khi test
    calls = {"n": 0}

    def flaky(request):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
        return httpx.Response(200, json={"ok": True})

    client = CachedClient(
        tmp_path, min_interval=0, client=httpx.Client(transport=httpx.MockTransport(flaky))
    )

    assert client.get_json("https://api.gbif.org/v1/x") == {"ok": True}
    assert calls["n"] == 2


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Python molurus bivittatus", True),
        ("Passer montanus", True),
        ("Trăn đất", False),
        ("Nai", False),
        ("Chà vá chân đỏ", False),
    ],
)
def test_looks_scientific(name, expected):
    assert looks_scientific(name) is expected


def test_clean_vi_name_capitalizes_first_letter():
    assert clean_vi_name("cá  quả") == "Cá quả"
    assert clean_vi_name("lợn rừng") == "Lợn rừng"


def test_extract_with_scientific_name_and_comma_is_not_a_vi_name():
    # Câu mở đầu thật của bài "Hypolimnas bolina" trên Wikipedia tiếng Việt (12/2026)
    extract = (
        "Hypolimnas bolina, cũng gọi là Bướm Mặt Trăng xanh ở New Zealand hay Common Eggfly, "
        "là một loài bướm ngày thuộc Họ Bướm giáp."
    )
    assert vi_name_from_extract(extract, "Hypolimnas bolina") is None


def test_api_error_in_200_response_is_retried_and_not_cached(tmp_path, monkeypatch):
    monkeypatch.setattr("app.etl.http.time.sleep", lambda _: None)
    busy = {"error": {"code": "cirrussearch-too-busy-error", "info": "Search is too busy."}}
    responses = iter([busy, {"query": {"search": []}}])
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=next(responses)))
    client = CachedClient(tmp_path, min_interval=0, client=httpx.Client(transport=transport))

    assert client.get_json("https://www.wikidata.org/w/api.php") == {"query": {"search": []}}
    assert client.network_calls == 2


def test_error_already_in_cache_is_ignored(tmp_path):
    client = CachedClient(
        tmp_path,
        min_interval=0,
        client=httpx.Client(
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"ok": True}))
        ),
    )
    path = client._cache_path("https://www.wikidata.org/w/api.php", {})
    path.parent.mkdir(parents=True)
    path.write_text('{"error": {"code": "cirrussearch-too-busy-error"}}', encoding="utf-8")

    assert client.get_json("https://www.wikidata.org/w/api.php") == {"ok": True}


def test_trim_paragraphs_cuts_at_paragraph_or_sentence():
    from app.etl.sources import _trim_paragraphs

    assert _trim_paragraphs("Một.\nHai.", 100) == "Một.\nHai."
    assert _trim_paragraphs("Đoạn một dài.\nĐoạn hai dài.", 15) == "Đoạn một dài. …"
    assert _trim_paragraphs("Câu một. Câu hai rất dài.", 12) == "Câu một. …"


def test_photographer_from_attribution():
    from app.etl.sources import photographer_from

    assert photographer_from("(c) Stan Rullman, some rights reserved (CC BY)") == "Stan Rullman"
    assert photographer_from("(c) A, B, some rights reserved (CC BY-NC)") == "A, B"
    assert photographer_from("no rights reserved") is None


@pytest.mark.parametrize(
    ("short_name", "code"),
    [
        ("CC BY-SA 4.0", "cc-by-sa"),
        ("CC BY 2.0", "cc-by"),
        ("CC0", "cc0"),
        ("Public domain", "pd"),
        ("CC BY-NC-ND 4.0", None),  # không cho chỉnh sửa: không nằm trong danh sách hiển thị
        ("GFDL", None),
    ],
)
def test_commons_license(short_name, code):
    assert commons_license(short_name) == code


@pytest.mark.parametrize(
    ("url", "code"),
    [
        ("https://creativecommons.org/licenses/by/3.0/", "cc-by"),
        ("https://creativecommons.org/licenses/by-nc-sa/3.0/", "cc-by-nc-sa"),
        ("https://creativecommons.org/publicdomain/zero/1.0/", "cc0"),
        ("https://creativecommons.org/publicdomain/mark/1.0/", "pd"),
        ("https://creativecommons.org/licenses/by-nd/4.0/", None),
    ],
)
def test_phylopic_license(url, code):
    assert phylopic_license(url) == code
