"""Loài "stub" từ Catalogue of Life: hiện trong danh sách, làm giàu khi mở trang."""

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
    assert [i.license for i in tiger.images] == ["cc-by-nc", "cc-by-sa"]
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
