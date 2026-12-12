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


def summary(lang: str, text: str) -> dict:
    return {
        "type": "standard",
        "extract": text,
        "content_urls": {"desktop": {"page": f"https://{lang}.wikipedia.org/wiki/X"}},
    }


def handler(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    params = request.url.params
    if "api.gbif.org/v2/species/match" in url:
        if params.get("scientificName") == "Panthera tigris":
            return httpx.Response(200, json=GBIF_MATCH)
        return httpx.Response(200, json={"diagnostics": {"matchType": "NONE"}})
    if "vernacularNames" in url:
        return httpx.Response(200, json=GBIF_VERNACULAR)
    if "wikidata.org" in url:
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
                json={"results": [{"id": 41945, "name": "Panthera tigris altaica"},
                                  {"id": 41944, "name": "Panthera tigris"}]},
            )
        return httpx.Response(200, json={"results": []})
    if "api.inaturalist.org/v1/taxa/41944" in url:
        return httpx.Response(200, json=INAT_TAXON)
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
