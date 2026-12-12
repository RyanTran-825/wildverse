"""API giả của GBIF / Wikidata / Wikipedia cho test: không cần mạng, kết quả luôn giống nhau."""

import httpx

TIGER_KEY = 5219416

GBIF_MATCH = {
    "usage": {
        "key": str(TIGER_KEY),
        "name": "Panthera tigris (Linnaeus, 1758)",
        "canonicalName": "Panthera tigris",
        "rank": "SPECIES",
    },
    "classification": [
        {"key": "1", "name": "Animalia", "rank": "KINGDOM"},
        {"key": "44", "name": "Chordata", "rank": "PHYLUM"},
        {"key": "359", "name": "Mammalia", "rank": "CLASS"},
        {"key": "732", "name": "Carnivora", "rank": "ORDER"},
        {"key": "9703", "name": "Felidae", "rank": "FAMILY"},
        {"key": "2435194", "name": "Panthera", "rank": "GENUS"},
        {"key": str(TIGER_KEY), "name": "Panthera tigris", "rank": "SPECIES"},
    ],
    "diagnostics": {"matchType": "EXACT", "confidence": 99},
    "additionalStatus": [{"datasetAlias": "IUCN", "status": "Endangered", "statusCode": "EN"}],
    "synonym": False,
}

GBIF_VERNACULAR = {
    "results": [
        {"vernacularName": "Tiger", "language": "eng"},
        {"vernacularName": "Hổ", "language": "vie"},
        {"vernacularName": "Tigre", "language": "fra"},
    ]
}

WIKIDATA_SEARCH = {"query": {"search": [{"title": "Q19939"}]}}
WIKIDATA_ENTITY = {
    "entities": {
        "Q19939": {
            "labels": {"vi": {"value": "Hổ"}, "en": {"value": "tiger"}},
            "sitelinks": {"viwiki": {"title": "Hổ"}, "enwiki": {"title": "Tiger"}},
        }
    }
}


def inat_photo(photo_id: int, license_code: str | None) -> dict:
    base = f"https://inaturalist-open-data.s3.amazonaws.com/photos/{photo_id}"
    return {
        "photo": {
            "id": photo_id,
            "license_code": license_code,
            "attribution": f"(c) Người chụp {photo_id}, some rights reserved",
            "attribution_name": f"Người chụp {photo_id}",
            "url": f"{base}/square.jpg",
            "medium_url": f"{base}/medium.jpg",
            "large_url": f"{base}/large.jpg",
            "original_dimensions": {"width": 2048, "height": 1366},
        }
    }


# Cấu trúc sao theo phản hồi thật của /v1/taxa/{id} (12/2026)
INAT_TAXON = {
    "results": [
        {
            "id": 41944,
            "name": "Panthera tigris",
            "taxon_photos": [
                inat_photo(101, "cc-by-nc"),
                inat_photo(102, None),  # All rights reserved -> phải bị loại
                inat_photo(103, "cc-by-nd"),  # cấm chỉnh sửa -> phải bị loại
                inat_photo(104, "cc-by-sa"),
            ],
        }
    ]
}


ARTICLE = {
    "vi": (
        "Hổ là loài thú lớn nhất họ Mèo.\nĐoạn mở đầu thứ hai.\n\n"
        "== Mô tả ==\nThân dài, lông vằn.\n\n=== Kích thước ===\nCon đực nặng tới 300 kg.\n\n"
        "== Tập tính ==\n=== Săn mồi ===\nSăn đêm.\n\n"
        "== Văn hóa ==\n=== Liên kết ngoài ===\nBỏ đi.\n\n"
        "== Tham khảo ==\nSách A.\n\n=== Mục con của tham khảo ===\nBỏ đi.\n\n"
        "== Phân bố ==\nChâu Á.\n"
    ),
    "en": "The tiger is the largest living cat.\n\n== Description ==\nStriped coat.\n",
}


# /v1/observations: mỗi quan sát có thể nhiều ảnh; chỉ lấy ảnh đầu có giấy phép mở
INAT_OBSERVATIONS = {
    "results": [
        {"id": 1, "photos": [inat_photo(201, "cc-by")["photo"], inat_photo(202, "cc-by")["photo"]]},
        {"id": 2, "photos": [inat_photo(203, None)["photo"], inat_photo(204, "cc0")["photo"]]},
        {"id": 3, "photos": [inat_photo(101, "cc-by-nc")["photo"]]},  # trùng ảnh đại diện
    ]
}


def summary(lang: str, text: str) -> dict:
    return {
        "type": "standard",
        "extract": text,
        "content_urls": {"desktop": {"page": f"https://{lang}.wikipedia.org/wiki/X"}},
    }


# Ảnh dự phòng trên Wikimedia Commons cho hoa hồng (iNaturalist giả không biết loài này)
ROSE_QID = "Q2"
COMMONS_FILE = "Rosa chinensis Keulemans.jpg"
COMMONS_INFO = {
    "query": {
        "pages": [
            {
                "title": f"File:{COMMONS_FILE}",
                "imageinfo": [
                    {
                        "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Rosa.jpg",
                        "thumburl": "https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/Rosa.jpg/500px-Rosa.jpg?utm_source=commons.wikimedia.org",
                        "descriptionurl": "https://commons.wikimedia.org/wiki/File:Rosa.jpg",
                        "width": 2000,
                        "height": 1500,
                        "mime": "image/jpeg",
                        "extmetadata": {
                            "LicenseShortName": {"value": "Public domain"},
                            "Artist": {"value": '<a href="//x">John Keulemans</a>'},
                        },
                    }
                ],
            }
        ]
    }
}


# Ốc cạn hiếm: không có ảnh chụp ở đâu cả -> hình bóng PhyloPic của bộ Ốc cạn
SNAIL = "Aaadonta angaurana"
SNAIL_MATCH = {
    "usage": {"key": 5783633, "name": SNAIL, "canonicalName": SNAIL, "rank": "SPECIES"},
    "classification": [
        {"key": 1, "name": "Animalia", "rank": "KINGDOM"},
        {"key": 52, "name": "Mollusca", "rank": "PHYLUM"},
        {"key": 1012, "name": "Stylommatophora", "rank": "ORDER"},
        {"key": 7000, "name": "Aaadonta", "rank": "GENUS"},
        {"key": 5783633, "name": SNAIL, "rank": "SPECIES"},
    ],
    "diagnostics": {"matchType": "EXACT"},
}
NEW_GENUS_SPECIES = "Novogenus novus"
ANIMALIA_ONLY = {
    "usage": {"key": 1, "name": "Animalia", "canonicalName": "Animalia", "rank": "KINGDOM"},
    "classification": [{"key": 1, "name": "Animalia", "rank": "KINGDOM"}],
    "diagnostics": {"matchType": "HIGHERRANK"},
}
SILHOUETTE_UUID = "cdc067a4-c2cc-4962-b330-2c9d02d245cb"
_RASTER = f"https://images.phylopic.org/images/{SILHOUETTE_UUID}/raster"
# Cấu trúc sao theo phản hồi thật của /resolve/gbif.org/species (12/2026)
PHYLOPIC_RESOLVE = {
    "names": [
        [
            {"class": "scientific", "text": "Stylommatophora"},
            {"class": "citation", "text": "A. Schmidt 1855"},
        ]
    ],
    "_embedded": {
        "primaryImage": {
            "uuid": SILHOUETTE_UUID,
            "attribution": "Gareth Monger",
            "_links": {
                "self": {"href": f"/images/{SILHOUETTE_UUID}?build=564", "title": "Helix aspersa"},
                "license": {"href": "https://creativecommons.org/licenses/by/3.0/"},
                "rasterFiles": [
                    {"href": f"{_RASTER}/1178x1536.png", "sizes": "1178x1536"},
                    {"href": f"{_RASTER}/785x1024.png", "sizes": "785x1024"},
                    {"href": f"{_RASTER}/393x512.png", "sizes": "393x512"},
                ],
            },
        }
    },
}


def handler(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    params = request.url.params
    if "api.phylopic.org/resolve/gbif.org/species" in url:
        # Hình của bộ Ốc cạn (mã 1012) nằm trong chuỗi mã gửi lên
        if "1012" in params.get("objectIDs", "").split(","):
            return httpx.Response(200, json=PHYLOPIC_RESOLVE)
        return httpx.Response(404, json={})
    if "api.gbif.org/v2/species/match" in url:
        if params.get("scientificName") in (SNAIL, "Stylommatophora"):
            return httpx.Response(200, json=SNAIL_MATCH)
        if params.get("scientificName") == NEW_GENUS_SPECIES:
            # Chi mới mô tả, GBIF chưa biết: chỉ khớp tới giới Động vật
            return httpx.Response(200, json=ANIMALIA_ONLY)
        if params.get("scientificName") == "Panthera tigris":
            return httpx.Response(200, json=GBIF_MATCH)
        return httpx.Response(200, json={"diagnostics": {"matchType": "NONE"}})
    if "vernacularNames" in url:
        return httpx.Response(200, json=GBIF_VERNACULAR)
    if "commons.wikimedia.org" in url:
        if params.get("titles") == f"File:{COMMONS_FILE}":
            return httpx.Response(200, json=COMMONS_INFO)
        return httpx.Response(200, json={"query": {"pages": [{"missing": True}]}})
    if "wikidata.org" in url:
        if params.get("action") == "wbgetclaims":
            if params.get("entity") == ROSE_QID:
                snak = {"mainsnak": {"datavalue": {"value": COMMONS_FILE}}}
                return httpx.Response(200, json={"claims": {"P18": [snak]}})
            return httpx.Response(200, json={"claims": {}})
        if params.get("action") == "query" and "Rosa chinensis" in params.get("srsearch", ""):
            return httpx.Response(200, json={"query": {"search": [{"title": ROSE_QID}]}})
        if params.get("action") == "query":
            # Chỉ biết con hổ (theo mã GBIF hoặc tên khoa học); loài khác: không có kết quả
            search = params.get("srsearch", "")
            if str(TIGER_KEY) in search or "Panthera tigris" in search:
                return httpx.Response(200, json=WIKIDATA_SEARCH)
            return httpx.Response(200, json={"query": {"search": []}})
        return httpx.Response(200, json=WIKIDATA_ENTITY)
    if url.startswith("https://api.inaturalist.org/v1/taxa?"):
        if params.get("q") == "Panthera tigris":
            return httpx.Response(
                200,
                json={
                    "results": [
                        {"id": 41945, "name": "Panthera tigris altaica"},
                        {
                            "id": 41944,
                            "name": "Panthera tigris",
                            "default_photo": inat_photo(101, "cc-by-nc")["photo"],
                        },
                    ]
                },
            )
        if params.get("q") == "Amanita muscaria":
            default = inat_photo(500, None)["photo"]  # ảnh đại diện giữ bản quyền
            return httpx.Response(
                200,
                json={
                    "results": [{"id": 500, "name": "Amanita muscaria", "default_photo": default}]
                },
            )
        return httpx.Response(200, json={"results": []})
    if url.startswith("https://api.inaturalist.org/v1/observations?"):
        if params.get("taxon_id") == "41944":
            return httpx.Response(200, json=INAT_OBSERVATIONS)
        if params.get("taxon_id") == "500":
            return httpx.Response(
                200, json={"results": [{"id": 9, "photos": [inat_photo(501, "cc-by")["photo"]]}]}
            )
        return httpx.Response(200, json={"results": []})
    if "api.inaturalist.org/v1/taxa/41944" in url:
        return httpx.Response(200, json=INAT_TAXON)
    if request.url.path == "/w/api.php":
        # Toàn văn bài (TextExtracts). Trang tóm tắt giả trỏ tới /wiki/X nên tiêu đề là "X"
        if params.get("titles") != "X":
            return httpx.Response(200, json={"query": {"pages": [{"missing": True}]}})
        lang = request.url.host.split(".")[0]
        return httpx.Response(
            200, json={"query": {"pages": [{"title": "X", "extract": ARTICLE[lang]}]}}
        )
    if "wikipedia.org" in url and not any(
        t in request.url.path for t in ("H%E1%BB%95", "Hổ", "Tiger", "Panthera")
    ):
        return httpx.Response(404)
    if "vi.wikipedia.org" in url:
        return httpx.Response(200, json=summary("vi", "Hổ là loài thú lớn nhất họ Mèo."))
    if "en.wikipedia.org" in url:
        return httpx.Response(200, json=summary("en", "The tiger is the largest living cat."))
    return httpx.Response(404)


def fake_http_client() -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))
