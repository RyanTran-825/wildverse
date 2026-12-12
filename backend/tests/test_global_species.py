"""Loài "stub" từ Catalogue of Life: hiện trong danh sách, làm giàu khi mở trang."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.api import species as species_api
from app.etl import enrich
from app.etl.enrich import enrich_species
from app.etl.http import CachedClient
from app.main import app
from app.models import Species, SpeciesName
from tests.fake_sources import TIGER_KEY, fake_http_client


def stub(**kw) -> Species:
    defaults = {"status": "stub", "rank": "species", "is_cv_supported": False}
    return Species(**(defaults | kw))


@pytest.fixture
def world(db_session):
    """Một loài đã có nội dung và vài loài mới có tên, thuộc các giới khác nhau."""
    published = stub(
        slug="ga-rung",
        scientific_name="Gallus gallus",
        col_id="GAL",
        animal_group="Birds",
        kingdom="Animalia",
        status="published",
        description_vi="Gà rừng.",
        article_fetched_at=datetime.now(UTC),
        content_version=enrich.CONTENT_VERSION,
    )
    tiger = stub(
        slug="panthera-tigris",
        scientific_name="Panthera tigris",
        col_id="TIG",
        animal_group="Mammals",
        kingdom="Animalia",
    )
    rose = stub(
        slug="rosa-chinensis",
        scientific_name="Rosa chinensis",
        col_id="ROSA",
        animal_group="Plants",
        kingdom="Plantae",
    )
    amanita = stub(
        slug="amanita-muscaria",
        scientific_name="Amanita muscaria",
        col_id="AMA",
        animal_group="Fungi",
        kingdom="Fungi",
    )
    rose.names.append(SpeciesName(name="Hồng Trung Quốc", language="vi", source="COL"))
    db_session.add_all([published, tiger, rose, amanita])
    db_session.commit()
    species_api._stats_cache = None
    with enrich._state_lock:
        enrich._pending.clear()
        enrich._failed_at.clear()
        enrich._cover_tried.clear()
    return {"tiger": tiger, "rose": rose}


def test_list_includes_stubs_with_published_first(api_client, world):
    body = api_client.get("/api/v1/species").json()
    assert body["total"] == 4
    assert body["total_capped"] is False
    names = [i["scientific_name"] for i in body["items"]]
    assert names == ["Gallus gallus", "Amanita muscaria", "Panthera tigris", "Rosa chinensis"]
    assert body["items"][1]["status"] == "stub"


def test_filters_by_group_and_kingdom(api_client, world):
    plants = api_client.get("/api/v1/species", params={"group": "Plants"}).json()
    assert [i["slug"] for i in plants["items"]] == ["rosa-chinensis"]
    fungi = api_client.get("/api/v1/species", params={"kingdom": "Fungi"}).json()
    assert [i["slug"] for i in fungi["items"]] == ["amanita-muscaria"]


def test_search_finds_vietnamese_name_of_stub(api_client, world):
    body = api_client.get("/api/v1/species", params={"q": "hồng trung"}).json()
    assert [i["slug"] for i in body["items"]] == ["rosa-chinensis"]
    assert body["items"][0]["common_name_vi"] == "Hồng Trung Quốc"


def test_list_by_slugs(api_client, world):
    body = api_client.get(
        "/api/v1/species", params={"slugs": "rosa-chinensis, panthera-tigris,khong-co"}
    ).json()
    assert body["total"] == 2
    assert {i["slug"] for i in body["items"]} == {"rosa-chinensis", "panthera-tigris"}


def test_count_is_capped(api_client, world, monkeypatch):
    monkeypatch.setattr(species_api, "COUNT_CAP", 2)
    body = api_client.get("/api/v1/species").json()
    assert (body["total"], body["total_capped"]) == (2, True)
    assert len(body["items"]) == 4  # giới hạn chỉ áp cho việc đếm, không cho trang kết quả


def test_stats(api_client, world):
    body = api_client.get("/api/v1/species/stats").json()
    assert body["total"] == 4
    assert body["by_group"] == {"Birds": 1, "Mammals": 1, "Plants": 1, "Fungi": 1}


def test_opening_stub_schedules_enrichment_once(api_client, world):
    calls = []
    app.dependency_overrides[species_api.get_enrichment_runner] = lambda: calls.append
    first = api_client.get("/api/v1/species/panthera-tigris").json()
    api_client.get("/api/v1/species/panthera-tigris")  # vẫn đang chờ: không xếp hàng lần nữa
    assert first["status"] == "stub"
    assert first["col_id"] == "TIG"
    assert calls == [world["tiger"].id]


def test_published_page_does_not_schedule(api_client, world):
    calls = []
    app.dependency_overrides[species_api.get_enrichment_runner] = lambda: calls.append
    assert api_client.get("/api/v1/species/ga-rung").status_code == 200
    assert calls == []


def test_enrich_species_fills_content(db_session, world, tmp_path):
    client = CachedClient(tmp_path / "cache", min_interval=0, client=fake_http_client())
    tiger = world["tiger"]
    enrich_species(db_session, client, tiger)
    db_session.refresh(tiger)

    assert tiger.status == "published"
    assert tiger.gbif_taxon_key == TIGER_KEY
    assert tiger.inat_taxon_id == 41944  # khớp đúng tên, không lấy phân loài altaica
    assert tiger.description_vi.startswith("Hổ là")
    assert tiger.conservation[0].category == "EN"
    assert {(n.language, n.name) for n in tiger.names} >= {("vi", "Hổ"), ("en", "Tiger")}
    assert [i.license for i in tiger.images] == ["cc-by-nc", "cc-by-sa", "cc-by", "cc0"]
    assert tiger.content_version == enrich.CONTENT_VERSION
    # Toàn văn bài Wikipedia theo mục; bỏ mục "Tham khảo" và mục con của nó
    assert [(s["title"], s["level"]) for s in tiger.article_vi] == [
        ("", 1),
        ("Mô tả", 2),
        ("Kích thước", 3),
        ("Tập tính", 2),  # chỉ có tiêu đề, nội dung ở mục con: vẫn giữ
        ("Săn mồi", 3),
        ("Phân bố", 2),  # "Văn hóa" rỗng sau khi bỏ mục con: bị bỏ
    ]
    assert tiger.article_vi[0]["text"] == "Hổ là loài thú lớn nhất họ Mèo.\nĐoạn mở đầu thứ hai."
    assert tiger.article_en[1] == {"title": "Description", "level": 2, "text": "Striped coat."}
    assert tiger.article_fetched_at is not None
    providers = {s.data_source.provider for s in tiger.sources}
    assert {"Catalogue of Life", "GBIF", "Wikipedia"} <= providers


def test_enrich_without_sources_marks_enriched(db_session, world, tmp_path):
    client = CachedClient(tmp_path / "cache", min_interval=0, client=fake_http_client())
    amanita = db_session.scalar(select(Species).where(Species.col_id == "AMA"))
    enrich_species(db_session, client, amanita)
    assert amanita.status == "enriched"  # đã thử, nguồn chưa có gì: không gọi lại mỗi lần xem


def test_failed_enrichment_waits_before_retry(db_session, world):
    tiger_id = world["tiger"].id

    def broken_client():
        raise RuntimeError("mất mạng")

    assert enrich.schedule(tiger_id)
    enrich.run_enrichment(tiger_id, lambda: db_session, broken_client)
    assert not enrich.schedule(tiger_id)  # vừa lỗi: chưa thử lại ngay


def test_short_query_matches_exact_name(api_client, world):
    world["rose"].names.append(SpeciesName(name="Hồ", language="vi", source="manual"))
    from sqlalchemy.orm import object_session

    object_session(world["rose"]).commit()
    body = api_client.get("/api/v1/species", params={"q": "hồ"}).json()
    assert [i["slug"] for i in body["items"]] == ["rosa-chinensis"]
    assert api_client.get("/api/v1/species", params={"q": "h"}).json()["total"] == 0


def test_published_without_article_fetches_it(api_client, db_session, world, tmp_path):
    rose = world["rose"]
    rose.status, rose.wikipedia_url_vi = "published", "https://vi.wikipedia.org/wiki/X"
    db_session.commit()
    calls = []
    app.dependency_overrides[species_api.get_enrichment_runner] = lambda: calls.append
    body = api_client.get("/api/v1/species/rosa-chinensis").json()
    assert body["article_pending"] is True
    assert calls == [rose.id]

    client = CachedClient(tmp_path / "cache", min_interval=0, client=fake_http_client())
    rose_id = rose.id
    enrich.run_enrichment(rose_id, lambda: db_session, lambda: client)
    rose = db_session.get(Species, rose_id)  # run_enrichment đóng session: đọc lại
    assert rose.article_vi[1]["title"] == "Mô tả"
    assert rose.status == "published"  # chỉ lấy bài, không làm lại từ đầu


def test_list_fetches_covers_for_stubs_on_page(api_client, world):
    calls = []
    app.dependency_overrides[species_api.get_cover_runner] = lambda: calls.append
    api_client.get("/api/v1/species", params={"group": "Plants"})
    assert calls == [world["rose"].id]
    # Mỗi loài chỉ thử một lần, kể cả khi danh sách được tải lại
    api_client.get("/api/v1/species", params={"group": "Plants"})
    assert calls == [world["rose"].id]
    with enrich._state_lock:
        enrich._pending.clear()
    body = api_client.get("/api/v1/species").json()
    # Mọi loài chưa có ảnh (kể cả loài đã có nội dung như gà rừng); rose đã thử rồi
    without_image = [i for i in body["items"] if i["primary_image"] is None]
    assert len(calls) == len(without_image) == 4


def test_add_cover_keeps_species_a_stub(db_session, world, tmp_path):
    client = CachedClient(tmp_path / "cache", min_interval=0, client=fake_http_client())
    tiger = world["tiger"]
    assert enrich.add_cover(db_session, client, tiger) is True
    db_session.refresh(tiger)
    assert tiger.status == "stub"  # nội dung đầy đủ lấy khi có người mở trang
    assert tiger.inat_taxon_id == 41944
    assert [i.license for i in tiger.images] == ["cc-by-nc"]
    assert enrich.add_cover(db_session, client, tiger) is False  # đã có ảnh: không làm lại


def test_cover_falls_back_to_open_observation_then_commons(db_session, world, tmp_path):
    client = CachedClient(tmp_path / "cache", min_interval=0, client=fake_http_client())
    amanita = db_session.scalar(select(Species).where(Species.col_id == "AMA"))
    # Ảnh đại diện iNaturalist giữ bản quyền -> lấy ảnh từ một quan sát có giấy phép mở
    assert enrich.add_cover(db_session, client, amanita) is True
    assert [(i.source, i.external_id, i.license) for i in amanita.images] == [
        ("iNaturalist", "501", "cc-by")
    ]
    # iNaturalist không biết loài -> ảnh chính trên Wikimedia Commons (Wikidata P18)
    rose = world["rose"]
    assert enrich.add_cover(db_session, client, rose) is True
    img = rose.images[0]
    assert (img.source, img.license, img.photographer) == (
        "Wikimedia Commons",
        "pd",
        "John Keulemans",
    )
    # Máy chủ ảnh thu nhỏ mới của Commons, đã bỏ ?utm_source=...
    assert img.image_url == (
        "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/Rosa.jpg/500px-Rosa.jpg"
    )
    assert img.thumbnail_url.endswith("/250px-Rosa.jpg")
    assert img.large_url.endswith("/1280px-Rosa.jpg")
    assert img.source_url == "https://commons.wikimedia.org/wiki/File:Rosa.jpg"
    providers = {s.data_source.provider for s in rose.sources}
    assert "Wikimedia Commons" in providers


def test_old_content_without_images_is_refreshed(db_session, world):
    gallus = db_session.scalar(select(Species).where(Species.col_id == "GAL"))
    gallus.content_version = enrich.FULL_TEXT_VERSION
    assert enrich.needs_work(gallus)  # không có ảnh: thử lại với các nguồn dự phòng
    gallus.content_version = enrich.CONTENT_VERSION
    assert not enrich.needs_work(gallus)


def test_cover_falls_back_to_phylopic_silhouette(db_session, world, tmp_path):
    client = CachedClient(tmp_path / "cache", min_interval=0, client=fake_http_client())
    snail = stub(
        slug="aaadonta-angaurana",
        scientific_name="Aaadonta angaurana",
        col_id="SNAIL",
        animal_group="OtherAnimals",
        kingdom="Animalia",
    )
    db_session.add(snail)
    db_session.commit()
    # Không có ảnh chụp ở đâu: hình bóng của bộ Ốc cạn, ghi rõ là hình minh họa
    assert enrich.add_cover(db_session, client, snail) is True
    img = snail.images[0]
    assert (img.source, img.license, img.photographer) == ("PhyloPic", "cc-by", "Gareth Monger")
    assert img.attribution.startswith("Hình bóng Helix aspersa (đại diện Stylommatophora)")
    # Bản PNG nhỏ nhất có cạnh dài không dưới cỡ cần (500px, 1000px)
    assert img.image_url.endswith("/393x512.png")
    assert img.large_url.endswith("/785x1024.png")
    assert img.external_id.endswith(f"/{snail.id}")  # cùng một hình dùng được cho nhiều loài


def test_silhouette_never_comes_from_too_broad_a_group(db_session, world, tmp_path):
    client = CachedClient(tmp_path / "cache", min_interval=0, client=fake_http_client())
    # GBIF chỉ khớp tới "Animalia": không lấy hình đại diện cho cả giới Động vật
    lost = stub(slug="novogenus-novus", scientific_name="Novogenus novus", col_id="NEW1")
    db_session.add(lost)
    db_session.commit()
    assert enrich.add_cover(db_session, client, lost) is False
    # ...nhưng tên bộ trong Catalogue of Life thì GBIF biết: lấy hình theo bộ
    found = stub(
        slug="novogenus-alter",
        scientific_name="Novogenus novus",
        col_id="NEW2",
        genus="Novogenus",
        order_name="Stylommatophora",
    )
    db_session.add(found)
    db_session.commit()
    assert enrich.add_cover(db_session, client, found) is True
    assert found.images[0].source == "PhyloPic"


def test_enrichment_adds_commons_when_few_photos(db_session, world, tmp_path):
    client = CachedClient(tmp_path / "cache", min_interval=0, client=fake_http_client())
    rose = world["rose"]
    enrich_species(db_session, client, rose)
    assert [i.source for i in rose.images] == ["Wikimedia Commons"]


def test_filter_by_environment_and_sort(api_client, db_session, world):
    from app.models import ConservationAssessment

    world["tiger"].environment = ["terrestrial"]
    world["rose"].environment = ["terrestrial"]
    amanita = db_session.scalar(select(Species).where(Species.col_id == "AMA"))
    amanita.environment = ["freshwater", "terrestrial"]
    db_session.add_all(
        [
            ConservationAssessment(species=world["tiger"], source="IUCN", category="EN"),
            ConservationAssessment(species=world["rose"], source="IUCN", category="LC"),
            ConservationAssessment(species=amanita, source="IUCN", category="CR"),
        ]
    )
    db_session.commit()

    def names(**params):
        body = api_client.get("/api/v1/species", params=params).json()
        return [i["scientific_name"] for i in body["items"]]

    assert names(env="freshwater") == ["Amanita muscaria"]
    assert names(env="terrestrial", sort="name") == [
        "Amanita muscaria",
        "Panthera tigris",
        "Rosa chinensis",
    ]
    assert names(sort="name_desc")[0] == "Rosa chinensis"
    # Nguy cấp nhất trước, chỉ loài đã có đánh giá (gà rừng chưa có: không hiện)
    assert names(sort="threat") == ["Amanita muscaria", "Panthera tigris", "Rosa chinensis"]
    assert api_client.get("/api/v1/species", params={"env": "space"}).status_code == 422
