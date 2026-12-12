"""Test pipeline nạp loài: đúng dữ liệu, đúng nguồn, và chạy lại không tạo bản trùng."""

from sqlalchemy import func, select

from app.etl.http import CachedClient
from app.etl.load_species import run, slugify
from app.models import DataSource, Species, SpeciesImage, SpeciesName
from tests.fake_sources import TIGER_KEY, fake_http_client

CSV_HEADER = "scientific_name,group,common_name_en,inat_taxon_id\n"


def make_csv(tmp_path, *rows: str):
    path = tmp_path / "species.csv"
    path.write_text(CSV_HEADER + "".join(r + "\n" for r in rows), encoding="utf-8")
    return path


def make_client(tmp_path) -> CachedClient:
    return CachedClient(tmp_path / "cache", min_interval=0, client=fake_http_client())


def test_slugify_removes_accents_and_spaces():
    assert slugify("Panthera tigris") == "panthera-tigris"
    assert slugify("Hổ Đông Dương") == "ho-dong-duong"


def test_load_species_fills_taxonomy_names_and_sources(db_session, tmp_path):
    csv_path = make_csv(tmp_path, "Panthera tigris,Mammals,Tiger,41944")

    report = run(db_session, make_client(tmp_path), csv_path)

    assert report.loaded == ["Panthera tigris"]
    tiger = db_session.scalar(select(Species).where(Species.gbif_taxon_key == TIGER_KEY))
    assert tiger.slug == "panthera-tigris"
    assert (tiger.class_name, tiger.family, tiger.genus) == ("Mammalia", "Felidae", "Panthera")
    assert tiger.conservation[0].category == "EN"
    assert tiger.description_vi.startswith("Hổ là")
    assert tiger.status == "published"

    names = {(n.name, n.language) for n in tiger.names}
    assert ("Hổ", "vi") in names
    assert ("Tiger", "en") in names
    assert ("Tigre", "fr") not in names  # chỉ giữ tiếng Việt và tiếng Anh

    providers = {s.data_source.provider for s in tiger.sources}
    assert providers == {"GBIF", "Wikidata", "Wikipedia", "iNaturalist"}


def test_running_twice_does_not_duplicate(db_session, tmp_path):
    csv_path = make_csv(tmp_path, "Panthera tigris,Mammals,Tiger,41944")
    client = make_client(tmp_path)

    run(db_session, client, csv_path)
    counts_first = [
        db_session.scalar(select(func.count()).select_from(m))
        for m in (Species, SpeciesName, DataSource)
    ]
    calls_first = client.network_calls

    run(db_session, client, csv_path)
    counts_second = [
        db_session.scalar(select(func.count()).select_from(m))
        for m in (Species, SpeciesName, DataSource)
    ]

    assert counts_first == counts_second
    assert client.network_calls == calls_first  # lần 2 đọc hoàn toàn từ cache


def test_unknown_name_is_reported_not_loaded(db_session, tmp_path):
    csv_path = make_csv(tmp_path, "Fakeus notrealus,Mammals,,")

    report = run(db_session, make_client(tmp_path), csv_path)

    assert report.loaded == []
    assert any("không khớp" in w for w in report.warnings)


def test_rerun_removes_wrong_names_from_previous_runs(db_session, tmp_path):
    csv_path = make_csv(tmp_path, "Panthera tigris,Mammals,Tiger,41944")
    client = make_client(tmp_path)
    run(db_session, client, csv_path)

    tiger = db_session.scalar(select(Species).where(Species.gbif_taxon_key == TIGER_KEY))
    tiger.names.append(SpeciesName(name="Tên sai", language="vi", source="GBIF"))
    db_session.commit()

    run(db_session, client, csv_path)

    db_session.refresh(tiger)
    assert "Tên sai" not in {n.name for n in tiger.names}
    assert "Hổ" in {n.name for n in tiger.names}


def test_manual_vi_name_in_csv_wins(db_session, tmp_path):
    path = tmp_path / "species.csv"
    path.write_text(
        "scientific_name,group,common_name_en,inat_taxon_id,common_name_vi\n"
        "Panthera tigris,Mammals,Tiger,41944,hổ đông dương\n",
        encoding="utf-8",
    )
    run(db_session, make_client(tmp_path), path)

    tiger = db_session.scalar(select(Species).where(Species.gbif_taxon_key == TIGER_KEY))
    preferred_vi = [n.name for n in tiger.names if n.language == "vi" and n.is_preferred]
    assert preferred_vi == ["Hổ đông dương"]


def test_images_keep_only_open_licenses(db_session, tmp_path):
    csv_path = make_csv(tmp_path, "Panthera tigris,Mammals,Tiger,41944")
    run(db_session, make_client(tmp_path), csv_path)

    tiger = db_session.scalar(select(Species).where(Species.gbif_taxon_key == TIGER_KEY))
    # Ảnh đại diện trước, rồi ảnh từ các quan sát: mỗi quan sát một ảnh, bỏ ảnh không có
    # giấy phép mở và ảnh trùng
    assert [(i.external_id, i.license) for i in tiger.images] == [
        ("101", "cc-by-nc"),
        ("104", "cc-by-sa"),
        ("201", "cc-by"),
        ("204", "cc0"),
    ]
    assert [i.position for i in tiger.images] == [0, 1, 2, 3]
    first = tiger.images[0]
    assert first.is_primary
    assert first.image_url.endswith("/101/medium.jpg")
    assert first.source_url == "https://www.inaturalist.org/photos/101"
    assert first.photographer == "Người chụp 101"


def test_images_are_not_duplicated_on_rerun(db_session, tmp_path):
    csv_path = make_csv(tmp_path, "Panthera tigris,Mammals,Tiger,41944")
    client = make_client(tmp_path)
    run(db_session, client, csv_path)
    run(db_session, client, csv_path)

    assert db_session.scalar(select(func.count()).select_from(SpeciesImage)) == 4
