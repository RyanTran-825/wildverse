"""Hàm đọc từng nguồn dữ liệu. Mỗi hàm trả về dữ liệu đã chuẩn hóa, hoặc None nếu không có.

GBIF       phân loại học chuẩn + hạng IUCN + tên thường đa ngôn ngữ   (CC0 / CC BY)
Wikidata   tên tiếng Việt, liên kết tới bài Wikipedia                  (CC0)
Wikipedia  đoạn mô tả tóm tắt                                          (CC BY-SA 4.0)
"""

import re
from dataclasses import dataclass, field
from urllib.parse import quote

from app.etl.http import CachedClient

GBIF_API = "https://api.gbif.org"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
WIKIDATA_GBIF_PROPERTY = "P846"  # thuộc tính "GBIF taxon ID" trên Wikidata

# Mã ngôn ngữ ISO 639-2 của GBIF -> mã dùng trong hệ thống
GBIF_LANGUAGES = {"vie": "vi", "eng": "en"}


@dataclass
class GbifTaxon:
    key: int
    scientific_name: str  # tên chính tắc, không kèm tác giả
    match_type: str  # EXACT | FUZZY | HIGHERRANK | NONE
    is_synonym: bool
    ranks: dict[str, str] = field(default_factory=dict)  # kingdom -> Animalia, ...
    iucn_code: str | None = None


def gbif_match(
    client: CachedClient, scientific_name: str, kingdom: str | None = "Animalia"
) -> GbifTaxon | None:
    """Khớp tên với GBIF. kingdom giúp tránh nhầm khi động vật và thực vật trùng tên."""
    params = {"scientificName": scientific_name}
    if kingdom:
        params["kingdom"] = kingdom
    data = client.get_json(f"{GBIF_API}/v2/species/match", params)
    if not data or "usage" not in data:
        return None
    usage = data["usage"]
    ranks = {
        item["rank"].lower(): item["name"]
        for item in data.get("classification", [])
        if item.get("rank") and item.get("name")
    }
    iucn = next(
        (
            s.get("statusCode")
            for s in data.get("additionalStatus", [])
            if "iucn" in (s.get("datasetAlias") or "").lower()
        ),
        None,
    )
    return GbifTaxon(
        key=int(usage["key"]),
        scientific_name=usage.get("canonicalName") or usage["name"],
        match_type=data.get("diagnostics", {}).get("matchType", "NONE"),
        is_synonym=bool(data.get("synonym")),
        ranks=ranks,
        iucn_code=iucn,
    )


def gbif_vernacular_names(client: CachedClient, key: int) -> list[tuple[str, str]]:
    """Danh sách (tên, ngôn ngữ) cho tiếng Việt và tiếng Anh.

    Bỏ trùng KHÔNG phân biệt hoa/thường ("Tree Sparrow" = "tree sparrow"),
    giữ cách viết xuất hiện nhiều nhất.
    """
    data = client.get_json(f"{GBIF_API}/v1/species/{key}/vernacularNames", {"limit": 300})
    counts: dict[tuple[str, str], dict[str, int]] = {}
    for item in (data or {}).get("results", []):
        lang = GBIF_LANGUAGES.get(item.get("language", ""))
        name = " ".join((item.get("vernacularName") or "").split())
        if lang and name:
            spellings = counts.setdefault((name.casefold(), lang), {})
            spellings[name] = spellings.get(name, 0) + 1
    return sorted(
        (max(spellings, key=spellings.get), lang) for (_, lang), spellings in counts.items()
    )


def vi_name_from_extract(extract: str, scientific_name: str) -> str | None:
    """Đoán tên tiếng Việt từ câu mở đầu Wikipedia tiếng Việt.

    "Sẻ là một loài chim..."                        -> "Sẻ"
    "Sáo nâu, là một loài chim..."                  -> "Sáo nâu"
    "Cò trắng (danh pháp hai phần: ...) là loài..." -> "Cò trắng"
    Chỉ nhận cụm ngắn (<= 7 từ), không phải tên khoa học; không chắc thì trả về None.
    """
    head = extract.split(" là ", 1)[0] if " là " in extract else ""
    head = head.split("(", 1)[0].split(",", 1)[0].strip()
    words = head.split()
    if not words or len(words) > 7:
        return None
    if head.casefold() == scientific_name.casefold() or not head[0].isupper():
        return None
    if words[0].casefold() in NOT_A_NAME or looks_scientific(head):
        return None
    return head


def looks_scientific(name: str) -> bool:
    """'Python molurus bivittatus' -> True; 'Trăn đất', 'Nai' -> False."""
    return re.fullmatch(r"[A-Z][a-z]+( [a-z]+){1,2}", name.strip()) is not None


def clean_vi_name(name: str) -> str:
    """Chuẩn hóa tên tiếng Việt để hiển thị: gộp khoảng trắng, viết hoa chữ cái đầu."""
    name = " ".join(name.split())
    return name[:1].upper() + name[1:]


# Câu mở đầu kiểu "Đây là...", "Loài này là..." không chứa tên loài
NOT_A_NAME = {"đây", "đó", "nó", "chúng", "loài", "này", "chi", "họ"}


@dataclass
class WikidataEntity:
    qid: str
    labels: dict[str, str]  # vi/en -> nhãn
    wiki_titles: dict[str, str]  # vi/en -> tiêu đề bài Wikipedia


def _wikidata_search(client: CachedClient, statement: str) -> list[str]:
    found = client.get_json(
        WIKIDATA_API,
        {"action": "query", "list": "search", "srsearch": statement, "format": "json"},
    )
    return [hit["title"] for hit in (found or {}).get("query", {}).get("search", [])]


def _wikidata_entity(client: CachedClient, qid: str) -> WikidataEntity:
    data = client.get_json(
        WIKIDATA_API,
        {
            "action": "wbgetentities",
            "ids": qid,
            "props": "labels|sitelinks",
            "languages": "vi|en",
            "sitefilter": "viwiki|enwiki",
            "format": "json",
        },
    )
    entity = (data or {}).get("entities", {}).get(qid, {})
    labels = {lang: v["value"] for lang, v in entity.get("labels", {}).items()}
    titles = {
        site.removesuffix("wiki"): v["title"] for site, v in entity.get("sitelinks", {}).items()
    }
    return WikidataEntity(qid=qid, labels=labels, wiki_titles=titles)


def wikidata_lookup(
    client: CachedClient, gbif_key: int | None, scientific_name: str
) -> WikidataEntity | None:
    """Tìm bản ghi Wikidata của loài.

    1. Theo mã GBIF (thuộc tính P846) — chính xác nhất.
    2. Nếu không thấy, hoặc bản ghi tìm được không có bài Wikipedia nào (thường là bản ghi phụ),
       tìm theo tên khoa học (thuộc tính P225 "taxon name").
    """
    candidates = (
        _wikidata_search(client, f"haswbstatement:{WIKIDATA_GBIF_PROPERTY}={gbif_key}")
        if gbif_key
        else []
    )
    first: WikidataEntity | None = None
    for qid in candidates[:3]:
        entity = _wikidata_entity(client, qid)
        first = first or entity
        if entity.wiki_titles:
            return entity

    for qid in _wikidata_search(client, f'haswbstatement:"P225={scientific_name}"')[:3]:
        entity = _wikidata_entity(client, qid)
        first = first or entity
        if entity.wiki_titles:
            return entity
    return first


@dataclass
class WikipediaSummary:
    extract: str
    url: str


def wikipedia_summary(client: CachedClient, lang: str, title: str) -> WikipediaSummary | None:
    url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{quote(title.replace(' ', '_'))}"
    data = client.get_json(url)
    if not data or data.get("type") == "disambiguation" or not data.get("extract"):
        return None
    page_url = data.get("content_urls", {}).get("desktop", {}).get("page") or url
    return WikipediaSummary(extract=data["extract"].strip(), url=page_url)


INAT_API = "https://api.inaturalist.org/v1"
# Giấy phép cho phép hiển thị lại kèm ghi công. Loại: không giấy phép (All rights reserved)
# và các bản ND (cấm chỉnh sửa) vì giao diện sẽ cắt/thu nhỏ ảnh.
DISPLAY_LICENSES = {"cc0", "cc-by", "cc-by-sa", "cc-by-nc", "cc-by-nc-sa"}


@dataclass
class InatPhoto:
    id: int
    thumbnail_url: str
    image_url: str
    large_url: str | None
    attribution: str
    photographer: str | None
    license: str
    width: int | None
    height: int | None

    @property
    def source_url(self) -> str:
        return f"https://www.inaturalist.org/photos/{self.id}"


def _size_url(photo: dict, size: str) -> str | None:
    """iNaturalist trả url dạng .../square.jpg; các cỡ khác chỉ khác tên file."""
    if photo.get(f"{size}_url"):
        return photo[f"{size}_url"]
    url = photo.get("url") or ""
    return url.replace("/square.", f"/{size}.") if "/square." in url else None


def inat_taxon_photos(client: CachedClient, taxon_id: int, limit: int = 6) -> list[InatPhoto]:
    """Ảnh đại diện của loài trên iNaturalist (do cộng đồng chọn), chỉ giữ ảnh có giấy phép mở."""
    data = client.get_json(f"{INAT_API}/taxa/{taxon_id}")
    results = (data or {}).get("results", [])
    if not results:
        return []
    taxon = results[0]
    raw = [tp["photo"] for tp in taxon.get("taxon_photos", []) if tp.get("photo")]
    if not raw and taxon.get("default_photo"):
        raw = [taxon["default_photo"]]

    photos: list[InatPhoto] = []
    seen: set[int] = set()
    for p in raw:
        license_ = p.get("license_code")
        if license_ not in DISPLAY_LICENSES or p["id"] in seen:
            continue
        medium = _size_url(p, "medium")
        small = _size_url(p, "small") or medium
        if not medium:
            continue
        seen.add(p["id"])
        dims = p.get("original_dimensions") or {}
        photos.append(
            InatPhoto(
                id=p["id"],
                thumbnail_url=small,
                image_url=medium,
                large_url=_size_url(p, "large"),
                attribution=p.get("attribution", ""),
                photographer=p.get("attribution_name"),
                license=license_,
                width=dims.get("width"),
                height=dims.get("height"),
            )
        )
        if len(photos) >= limit:
            break
    return photos


def inat_taxon_lookup(client: CachedClient, scientific_name: str) -> int | None:
    """Tìm mã loài trên iNaturalist theo tên khoa học (chỉ nhận khi tên khớp chính xác)."""
    data = client.get_json(
        f"{INAT_API}/taxa",
        {"q": scientific_name, "rank": "species", "is_active": "true", "per_page": 10},
    )
    for taxon in (data or {}).get("results", []):
        if (taxon.get("name") or "").casefold() == scientific_name.casefold():
            return int(taxon["id"])
    return None
