"""Test API /api/v1/species với dữ liệu nạp qua pipeline (API nguồn giả)."""

import pytest

from app.etl.http import CachedClient
from app.etl.load_species import run
from tests.fake_sources import fake_http_client


@pytest.fixture
def loaded_tiger(db_session, tmp_path):
    csv_path = tmp_path / "species.csv"
    csv_path.write_text(
        "scientific_name,group,common_name_en,inat_taxon_id\nPanthera tigris,Mammals,Tiger,41944\n",
        encoding="utf-8",
    )
    client = CachedClient(tmp_path / "cache", min_interval=0, client=fake_http_client())
    run(db_session, client, csv_path)


def test_list_species(api_client, loaded_tiger):
    body = api_client.get("/api/v1/species").json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["common_name_vi"] == "Hổ"
    assert item["conservation_status"] == "EN"
    assert item["primary_image"]["thumbnail_url"].endswith("/101/small.jpg")


@pytest.mark.parametrize("query", ["tigris", "TIGR", "Hổ", "tiger"])
def test_search_by_scientific_or_common_name(api_client, loaded_tiger, query):
    body = api_client.get("/api/v1/species", params={"q": query}).json()
    assert body["total"] == 1


def test_search_and_filter_without_match(api_client, loaded_tiger):
    assert api_client.get("/api/v1/species", params={"q": "elephant"}).json()["total"] == 0
    assert api_client.get("/api/v1/species", params={"group": "Birds"}).json()["total"] == 0


def test_species_detail_includes_sources(api_client, loaded_tiger):
    body = api_client.get("/api/v1/species/panthera-tigris").json()
    assert body["taxonomy"]["family"] == "Felidae"
    assert body["description_vi"].startswith("Hổ là")
    licenses = {s["provider"]: s["license"] for s in body["sources"]}
    assert licenses["Wikipedia"] == "CC BY-SA 4.0"
    assert [img["license"] for img in body["images"]] == ["cc-by-nc", "cc-by-sa", "cc-by", "cc0"]
    assert body["images"][0]["attribution"].startswith("(c) Người chụp 101")


def test_species_detail_404(api_client, db_session):
    assert api_client.get("/api/v1/species/khong-ton-tai").status_code == 404
