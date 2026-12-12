"""Kiểm thử nạp Catalogue of Life bằng một file ColDP tí hon dựng ngay trong test."""

import zipfile

from sqlalchemy import select

from app.etl.load_col import load
from app.models import Species, SpeciesName

HEADER = (
    "col:ID\tcol:parentID\tcol:status\tcol:rank\tcol:scientificName\tcol:authorship"
    "\tcol:extinct\tcol:environment"
)
# Cột environment (môi trường sống); giá trị lạ bị bỏ, giữ phần nhận ra được
ENVIRONMENT = {"TIG": "terrestrial", "DUP1": "marine,brackish", "LEO": "terrestrial,space"}
USAGES = [
    # Cây động vật: Biota > Animalia > Chordata > Mammalia > Carnivora > Felidae > Panthera
    ("B", "", "accepted", "unranked", "Biota", "", ""),
    ("A", "B", "accepted", "kingdom", "Animalia", "", ""),
    ("CH", "A", "accepted", "phylum", "Chordata", "", ""),
    ("MA", "CH", "accepted", "class", "Mammalia", "", ""),
    ("CA", "MA", "accepted", "order", "Carnivora", "", ""),
    ("FE", "CA", "accepted", "family", "Felidae", "", ""),
    ("PA", "FE", "accepted", "genus", "Panthera", "", ""),
    ("TIG", "PA", "accepted", "species", "Panthera tigris", "(Linnaeus, 1758)", "false"),
    ("LEO", "PA", "provisionally accepted", "species", "Panthera leo", "(Linnaeus, 1758)", ""),
    ("SYN", "TIG", "synonym", "species", "Felis tigris", "Linnaeus, 1758", ""),
    ("SMI", "FE", "accepted", "species", "Smilodon populator", "Lund, 1842", "true"),
    # Cây thực vật, có một loài trùng tên với... một loài động vật bên dưới
    ("P", "B", "accepted", "kingdom", "Plantae", "", ""),
    ("TR", "P", "accepted", "phylum", "Tracheophyta", "", ""),
    ("MG", "TR", "accepted", "class", "Magnoliopsida", "", ""),
    ("ROS", "MG", "accepted", "family", "Rosaceae", "", ""),
    ("ROSG", "ROS", "accepted", "genus", "Rosa", "", ""),
    ("ROSA", "ROSG", "accepted", "species", "Rosa chinensis", "Jacq.", ""),
    ("DUP1", "ROSG", "accepted", "species", "Homonymus duplex", "A", ""),
    ("DUP2", "PA", "accepted", "species", "Homonymus duplex", "B", ""),
]
VERNACULAR = [
    ("TIG", "Hổ", "vie", "true"),
    ("TIG", "Tiger", "eng", "true"),
    ("TIG", "tiger", "eng", ""),  # trùng khác hoa/thường -> bỏ
    ("TIG", "Tiger", "deu", ""),  # ngôn ngữ khác -> bỏ
    ("ROSA", "Hồng Trung Quốc", "vie", ""),
]


def make_zip(tmp_path):
    path = tmp_path / "coldp.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "NameUsage.tsv",
            HEADER
            + "\n"
            + "\n".join("\t".join((*r, ENVIRONMENT.get(r[0], ""))) for r in USAGES)
            + "\n",
        )
        z.writestr(
            "VernacularName.tsv",
            "col:taxonID\tcol:name\tcol:language\tcol:preferred\n"
            + "\n".join("\t".join(r) for r in VERNACULAR)
            + "\n",
        )
    return path


def test_load_builds_taxonomy_and_names(db_session, db_engine, tmp_path):
    stats = load(make_zip(tmp_path), engine=db_engine)

    rows = {s.col_id: s for s in db_session.scalars(select(Species))}
    # Loài được công nhận (kể cả "tạm công nhận"); bỏ đồng nghĩa và loài tuyệt chủng
    assert set(rows) == {"TIG", "LEO", "ROSA", "DUP1", "DUP2"}
    assert stats["skipped_not_accepted"] == 1
    assert stats["skipped_extinct"] == 1

    tiger = rows["TIG"]
    assert (tiger.kingdom, tiger.phylum, tiger.class_name, tiger.order_name) == (
        "Animalia",
        "Chordata",
        "Mammalia",
        "Carnivora",
    )
    assert (tiger.family, tiger.genus, tiger.authorship) == (
        "Felidae",
        "Panthera",
        "(Linnaeus, 1758)",
    )
    assert tiger.animal_group == "Mammals"
    assert tiger.environment == ["terrestrial"]
    assert rows["DUP1"].environment == ["brackish", "marine"]
    assert rows["LEO"].environment == ["terrestrial"]
    assert rows["ROSA"].environment is None
    assert tiger.status == "stub"
    assert tiger.slug == "panthera-tigris"

    rose = rows["ROSA"]
    assert (rose.kingdom, rose.animal_group) == ("Plantae", "Plants")

    # Hai loài trùng tên ở hai nhánh: slug được thêm mã COL để không đụng nhau
    assert {rows["DUP1"].slug, rows["DUP2"].slug} == {
        "homonymus-duplex-dup1",
        "homonymus-duplex-dup2",
    }

    names = {
        (n.species.col_id, n.language, n.name) for n in db_session.scalars(select(SpeciesName))
    }
    assert names == {("TIG", "vi", "Hổ"), ("TIG", "en", "Tiger"), ("ROSA", "vi", "Hồng Trung Quốc")}


def test_existing_species_is_linked_not_duplicated(db_session, db_engine, tmp_path):
    db_session.add(
        Species(
            slug="ho",  # slug cũ đã công khai, phải giữ nguyên
            scientific_name="Panthera tigris",
            animal_group="Mammals",
            kingdom="Animalia",
            description_vi="Hổ là loài mèo lớn nhất.",
            status="published",
        )
    )
    db_session.commit()

    load(make_zip(tmp_path), engine=db_engine)
    db_session.expire_all()

    tigers = db_session.scalars(
        select(Species).where(Species.scientific_name == "Panthera tigris")
    ).all()
    assert len(tigers) == 1
    tiger = tigers[0]
    assert (tiger.col_id, tiger.slug, tiger.status) == ("TIG", "ho", "published")
    assert tiger.description_vi == "Hổ là loài mèo lớn nhất."
    assert tiger.family == "Felidae"


def test_running_twice_is_idempotent(db_session, db_engine, tmp_path):
    path = make_zip(tmp_path)
    load(path, engine=db_engine)
    load(path, engine=db_engine)
    assert len(db_session.scalars(select(Species)).all()) == 5
    assert len(db_session.scalars(select(SpeciesName)).all()) == 3
    # Bảng tạm được dọn sau khi nạp
    from sqlalchemy import text

    assert db_session.scalar(text("SELECT to_regclass('col_usage')")) is None
