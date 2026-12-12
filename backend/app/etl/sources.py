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
    lineage: list[int] = field(default_factory=list)  # mã GBIF từ loài lên giới (cụ thể trước)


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
    # Chuỗi mã từ cụ thể lên tổng quát, bỏ bậc giới và ngành: hình đại diện cho cả "động vật"
    # hay "thân mềm" thì quá chung, dễ khiến người xem hiểu lầm về hình dạng loài.
    too_broad = {"KINGDOM", "PHYLUM"}
    lineage = [int(usage["key"])] if str(usage.get("rank", "")).upper() not in too_broad else []
    lineage += [
        int(item["key"])
        for item in reversed(data.get("classification", []))
        if item.get("key") and str(item.get("rank", "")).upper() not in too_broad
    ]
    return GbifTaxon(
        key=int(usage["key"]),
        lineage=list(dict.fromkeys(lineage)),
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


def wikidata_image(client: CachedClient, qid: str) -> str | None:
    """Tên file ảnh chính của loài trên Wikimedia Commons (thuộc tính P18), nếu có."""
    data = client.get_json(
        WIKIDATA_API,
        {"action": "wbgetclaims", "entity": qid, "property": "P18", "format": "json"},
    )
    claims = (data or {}).get("claims", {}).get("P18") or []
    return claims[0].get("mainsnak", {}).get("datavalue", {}).get("value") if claims else None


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


# Mục cuối bài không phải nội dung về loài: bỏ (cả các mục con bên dưới)
SKIP_SECTIONS = {
    "tham khảo",
    "chú thích",
    "liên kết ngoài",
    "xem thêm",
    "đọc thêm",
    "ghi chú",
    "hình ảnh",
    "thư viện ảnh",
    "nguồn",
    "tài liệu",
    "tài liệu tham khảo",
    "references",
    "notes",
    "external links",
    "see also",
    "further reading",
    "bibliography",
    "sources",
    "gallery",
    "footnotes",
    "citations",
}
# Bài rất dài (bài "Hổ" tiếng Việt ~80.000 ký tự): mỗi mục giữ vài đoạn đầu, tổng có giới hạn.
# Đủ để đọc trọn ý từng mục; phần còn lại đọc trên Wikipedia.
SECTION_MAX_CHARS = 1_200
ARTICLE_MAX_CHARS = 20_000


def _trim_paragraphs(text: str, limit: int) -> str:
    """Cắt ở ranh giới đoạn văn (không cắt giữa câu); đoạn đầu quá dài thì cắt ở cuối câu."""
    kept, total = [], 0
    for para in text.split("\n"):
        if total + len(para) > limit:
            if not kept:
                cut = para[:limit]
                end = cut.rfind(". ")
                kept.append((cut[: end + 1] if end > 0 else cut).rstrip() + " …")
            else:
                kept[-1] = kept[-1] + " …"
            break
        kept.append(para)
        total += len(para)
    return "\n".join(kept)


def wikipedia_article(client: CachedClient, lang: str, title: str) -> list[dict] | None:
    """Toàn văn bài Wikipedia dạng chữ thuần, tách theo mục.

    Trả về [{"title": "", "level": 1, "text": "..."}, {"title": "Phân bố", "level": 2, ...}];
    mục đầu (title rỗng) là phần mở đầu. Dùng API TextExtracts của MediaWiki.
    """
    data = client.get_json(
        f"https://{lang}.wikipedia.org/w/api.php",
        {
            "action": "query",
            "prop": "extracts",
            "explaintext": "1",
            "exsectionformat": "wiki",
            "redirects": "1",
            "titles": title,
            "format": "json",
            "formatversion": "2",
        },
    )
    pages = (data or {}).get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing") or not pages[0].get("extract"):
        return None

    sections: list[dict] = [{"title": "", "level": 1, "lines": []}]
    skip_below: int | None = None  # đang ở trong mục bị bỏ ở cấp này
    for line in pages[0]["extract"].splitlines():
        heading = re.fullmatch(r"(={2,6})\s*(.*?)\s*\1", line.strip())
        if heading:
            level = len(heading.group(1))
            name = heading.group(2)
            if skip_below is not None and level > skip_below:
                continue
            skip_below = level if name.casefold() in SKIP_SECTIONS else None
            if skip_below is None:
                sections.append({"title": name, "level": level, "lines": []})
            continue
        if skip_below is None and line.strip():
            sections[-1]["lines"].append(line.strip())

    result, total = [], 0
    for sec in sections:
        text = _trim_paragraphs("\n".join(sec["lines"]).strip(), SECTION_MAX_CHARS)
        if not text and not sec["title"]:
            continue
        if total + len(text) > ARTICLE_MAX_CHARS:
            break
        total += len(text)
        # Giữ cả mục chỉ có tiêu đề (vd. "Tập tính" mà nội dung nằm hết ở các mục con)
        result.append({"title": sec["title"], "level": sec["level"], "text": text})

    # Bỏ tiêu đề rỗng không có mục con nào theo sau (mục con bị bỏ hoặc bị cắt vì quá dài)
    cleaned: list[dict] = []
    for i, sec in enumerate(result):
        nxt = result[i + 1] if i + 1 < len(result) else None
        if sec["text"] or (nxt and nxt["level"] > sec["level"]):
            cleaned.append(sec)
    return cleaned or None


def title_from_url(url: str) -> str:
    """https://vi.wikipedia.org/wiki/H%E1%BB%95 -> "Hổ" (tiêu đề chuẩn sau chuyển hướng)."""
    from urllib.parse import unquote

    return unquote(url.rsplit("/wiki/", 1)[-1]).replace("_", " ")


INAT_API = "https://api.inaturalist.org/v1"
# Giấy phép cho phép hiển thị lại kèm ghi công. Loại: không giấy phép (All rights reserved)
# và các bản ND (cấm chỉnh sửa) vì giao diện sẽ cắt/thu nhỏ ảnh.
DISPLAY_LICENSES = {"cc0", "pd", "cc-by", "cc-by-sa", "cc-by-nc", "cc-by-nc-sa"}
# Bộ lọc photo_license của /v1/observations không nhận "pd"
INAT_OBS_LICENSES = DISPLAY_LICENSES - {"pd"}


@dataclass
class InatPhoto:
    """Một ảnh kèm thông tin ghi công: phần lớn từ iNaturalist, ảnh dự phòng từ Commons."""

    id: int | str
    thumbnail_url: str
    image_url: str
    large_url: str | None
    attribution: str
    photographer: str | None
    license: str
    width: int | None
    height: int | None
    source: str = "iNaturalist"
    page_url: str | None = None  # trang gốc của ảnh, nếu không phải iNaturalist

    @property
    def source_url(self) -> str:
        return self.page_url or f"https://www.inaturalist.org/photos/{self.id}"


def _size_url(photo: dict, size: str) -> str | None:
    """iNaturalist trả url dạng .../square.jpg; các cỡ khác chỉ khác tên file."""
    if photo.get(f"{size}_url"):
        return photo[f"{size}_url"]
    url = photo.get("url") or ""
    return url.replace("/square.", f"/{size}.") if "/square." in url else None


def _to_photo(p: dict) -> InatPhoto | None:
    """Ảnh iNaturalist -> InatPhoto; None nếu giấy phép không cho hiển thị lại."""
    license_ = p.get("license_code")
    medium = _size_url(p, "medium")
    if license_ not in DISPLAY_LICENSES or not medium:
        return None
    dims = p.get("original_dimensions") or {}
    return InatPhoto(
        id=p["id"],
        thumbnail_url=_size_url(p, "small") or medium,
        image_url=medium,
        large_url=_size_url(p, "large"),
        attribution=p.get("attribution", ""),
        photographer=p.get("attribution_name") or photographer_from(p.get("attribution", "")),
        license=license_,
        width=dims.get("width"),
        height=dims.get("height"),
    )


def photographer_from(attribution: str) -> str | None:
    """ "(c) Stan Rullman, some rights reserved (CC BY)" -> "Stan Rullman".

    Ảnh trong /v1/observations không có trường attribution_name như /v1/taxa.
    """
    match = re.match(r"\(c\)\s*(.+?),\s*(some|no) rights", attribution)
    return match.group(1).strip() if match else None


def inat_observation_photos(
    client: CachedClient, taxon_id: int, limit: int = 18, order_by: str = "votes"
) -> list[InatPhoto]:
    """Ảnh từ các quan sát đã được cộng đồng xác minh (research grade), nhiều lượt bình chọn
    trước. Mỗi quan sát lấy một ảnh để bộ sưu tập đa dạng: nhiều cá thể, góc chụp, nơi sống.
    """
    data = client.get_json(
        f"{INAT_API}/observations",
        {
            "taxon_id": taxon_id,
            "quality_grade": "research",
            "photos": "true",
            "photo_license": ",".join(sorted(INAT_OBS_LICENSES)),
            "order_by": order_by,
            "per_page": 40 if limit > 5 else 5,
        },
    )
    photos: list[InatPhoto] = []
    for obs in (data or {}).get("results", []):
        for raw in obs.get("photos") or []:
            photo = _to_photo(raw)
            if photo:
                photos.append(photo)
                break  # một ảnh mỗi quan sát
        if len(photos) >= limit:
            break
    return photos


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


def inat_taxon_match(
    client: CachedClient, scientific_name: str
) -> tuple[int | None, InatPhoto | None]:
    """Mã loài trên iNaturalist (tên phải khớp chính xác) kèm ảnh đại diện có giấy phép mở.

    Cả hai nằm sẵn trong một phản hồi tìm kiếm, nên đây là cách rẻ nhất để có ảnh bìa.
    """
    data = client.get_json(
        f"{INAT_API}/taxa",
        {"q": scientific_name, "rank": "species", "is_active": "true", "per_page": 10},
    )
    for taxon in (data or {}).get("results", []):
        if (taxon.get("name") or "").casefold() == scientific_name.casefold():
            photo = taxon.get("default_photo")
            return int(taxon["id"]), _to_photo(photo) if photo else None
    return None, None


def inat_taxon_lookup(client: CachedClient, scientific_name: str) -> int | None:
    """Tìm mã loài trên iNaturalist theo tên khoa học (chỉ nhận khi tên khớp chính xác)."""
    return inat_taxon_match(client, scientific_name)[0]


# ---------------------------------------------------------------- Wikimedia Commons
#
# Nguồn ảnh dự phòng cho loài mà iNaturalist không có ảnh giấy phép mở (thường là loài hiếm,
# loài đã tuyệt chủng). Mọi file trên Commons đều có giấy phép tự do; ảnh chính của loài lấy từ
# thuộc tính P18 trên Wikidata. Nhiều khi là tranh minh họa cổ thuộc phạm vi công cộng.

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
# Commons chỉ tạo sẵn ảnh thu nhỏ ở các cỡ chuẩn này
COMMONS_SMALL, COMMONS_MEDIUM, COMMONS_LARGE = 250, 500, 1280


def commons_license(short_name: str) -> str | None:
    """ "CC BY-SA 4.0" -> "cc-by-sa", "Public domain" -> "pd". None nếu không nhận ra."""
    name = short_name.strip().lower()
    if name.startswith("cc0"):
        return "cc0"
    if name.startswith("public domain") or name in {"pd", "pdm"}:
        return "pd"
    match = re.match(r"cc[ -]by((?:-nc)?(?:-sa)?(?:-nd)?)\b", name)
    if not match:
        return None
    code = "cc-by" + match.group(1)
    return code if code in DISPLAY_LICENSES else None


def _strip_html(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text)).strip()


def commons_photo(client: CachedClient, filename: str) -> InatPhoto | None:
    """Thông tin một file ảnh trên Commons (cỡ thu nhỏ, tác giả, giấy phép)."""
    data = client.get_json(
        COMMONS_API,
        {
            "action": "query",
            "titles": f"File:{filename}",
            "prop": "imageinfo",
            "iiprop": "url|size|extmetadata|mime",
            "iiurlwidth": COMMONS_MEDIUM,
            "iiextmetadatafilter": "LicenseShortName|Artist",
            "format": "json",
            "formatversion": "2",
        },
    )
    pages = (data or {}).get("query", {}).get("pages", [])
    info = (pages[0].get("imageinfo") or [None])[0] if pages else None
    if not info or not str(info.get("mime", "")).startswith("image/"):
        return None
    meta = info.get("extmetadata", {})
    license_ = commons_license(meta.get("LicenseShortName", {}).get("value", ""))
    if not license_:
        return None
    # Bỏ tham số theo dõi (?utm_source=...) mà Commons gắn vào URL ảnh
    original, width = info["url"].split("?")[0], info.get("width") or 0
    medium = (info.get("thumburl") or original).split("?")[0]

    def sized(px: int) -> str:
        # .../500px-Ten_file.jpg -> .../250px-Ten_file.jpg; ảnh gốc nhỏ hơn thì dùng ảnh gốc
        if width <= px or f"/{COMMONS_MEDIUM}px-" not in medium:
            return original
        return medium.replace(f"/{COMMONS_MEDIUM}px-", f"/{px}px-")

    page_url = info.get("descriptionurl") or (
        f"https://commons.wikimedia.org/wiki/File:{quote(filename.replace(' ', '_'))}"
    )
    if max(len(original), len(medium), len(page_url)) > 480:  # cột URL trong database dài 500
        return None
    artist = _strip_html(meta.get("Artist", {}).get("value", "")) or None
    label = LICENSE_LABELS.get(license_, license_)
    return InatPhoto(
        id=filename[:80],
        thumbnail_url=sized(COMMONS_SMALL),
        image_url=medium,
        large_url=sized(COMMONS_LARGE),
        attribution=f"{artist or 'Wikimedia Commons'}, {label}, via Wikimedia Commons",
        photographer=artist[:200] if artist else None,
        license=license_,
        width=info.get("width"),
        height=info.get("height"),
        source="Wikimedia Commons",
        page_url=page_url,
    )


LICENSE_LABELS = {
    "cc0": "CC0",
    "pd": "Public domain",
    "cc-by": "CC BY",
    "cc-by-sa": "CC BY-SA",
    "cc-by-nc": "CC BY-NC",
    "cc-by-nc-sa": "CC BY-NC-SA",
}


# ---------------------------------------------------------------- PhyloPic (hình bóng minh họa)
#
# Nguồn cuối cùng khi không có ảnh chụp nào: hình vẽ bóng (silhouette) của sinh vật, giấy phép mở.
# PhyloPic tìm hình của chính loài, nếu không có thì của chi / họ / bộ gần nhất, nên gần như loài
# nào cũng có. Đây KHÔNG phải ảnh của chính loài: giao diện ghi rõ là hình minh họa.

PHYLOPIC_API = "https://api.phylopic.org"
PHYLOPIC = "PhyloPic"


def phylopic_license(url: str) -> str | None:
    """https://creativecommons.org/licenses/by/3.0/ -> "cc-by"; publicdomain/... -> cc0 / pd."""
    if "publicdomain/zero" in url:
        return "cc0"
    if "publicdomain/mark" in url:
        return "pd"
    match = re.search(r"/licenses/(by(?:-nc)?(?:-sa)?(?:-nd)?)/", url)
    code = f"cc-{match.group(1)}" if match else None
    return code if code in DISPLAY_LICENSES else None


def _raster(files: list[dict], target: int) -> str | None:
    """Ảnh PNG có cạnh dài gần `target` nhất (không nhỏ hơn nếu có thể)."""
    sized = []
    for f in files:
        try:
            w, h = (int(x) for x in str(f.get("sizes", "")).split("x"))
        except ValueError:
            continue
        sized.append((max(w, h), f.get("href")))
    sized.sort()
    bigger = [href for edge, href in sized if edge >= target]
    return (bigger[0] if bigger else sized[-1][1]) if sized else None


def phylopic_silhouette(client: CachedClient, lineage: list[int], owner: str) -> InatPhoto | None:
    """Hình bóng cho loài, theo mã GBIF của loài và các bậc trên nó (cụ thể trước).

    owner: mã riêng của loài nhận hình (cùng một hình dùng cho nhiều loài trong một chi/họ,
    nên mã ngoài của ảnh phải kèm mã loài để không trùng).
    """
    if not lineage:
        return None
    data = client.get_json(
        f"{PHYLOPIC_API}/resolve/gbif.org/species",
        {"embed_primaryImage": "true", "objectIDs": ",".join(map(str, lineage[:30]))},
    )
    node_name = " ".join(
        part.get("text", "")
        for part in ((data or {}).get("names") or [[]])[0]
        if part.get("class") == "scientific"
    )
    image = (data or {}).get("_embedded", {}).get("primaryImage")
    if not image:
        return None
    links = image.get("_links", {})
    license_ = phylopic_license(links.get("license", {}).get("href", ""))
    rasters = links.get("rasterFiles") or []
    medium, large = _raster(rasters, 500), _raster(rasters, 1000)
    if not license_ or not medium:
        return None
    uuid_ = image.get("uuid") or links.get("self", {}).get("href", "").split("/")[-1].split("?")[0]
    drawn = links.get("self", {}).get("title") or node_name
    artist = image.get("attribution")
    group = f" (đại diện {node_name})" if node_name and node_name != drawn else ""
    return InatPhoto(
        id=f"{uuid_}/{owner}"[:80],
        thumbnail_url=_raster(rasters, 250) or medium,
        image_url=medium,
        large_url=large,
        attribution=f"Hình bóng {drawn}{group} · {artist or 'PhyloPic'} · PhyloPic"[:300],
        photographer=artist[:200] if artist else None,
        license=license_,
        width=None,
        height=None,
        source=PHYLOPIC,
        page_url=f"https://www.phylopic.org/images/{uuid_}",
    )
