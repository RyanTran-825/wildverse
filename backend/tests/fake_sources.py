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
            return httpx.Response(200, json=WIKIDATA_SEARCH)
        return httpx.Response(200, json=WIKIDATA_ENTITY)
    if "vi.wikipedia.org" in url:
        return httpx.Response(200, json=summary("vi", "Hổ là loài thú lớn nhất họ Mèo."))
    if "en.wikipedia.org" in url:
        return httpx.Response(200, json=summary("en", "The tiger is the largest living cat."))
    return httpx.Response(404)


def fake_http_client() -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))
