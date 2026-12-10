"""Đếm số quan sát có ảnh dùng được trên iNaturalist cho từng loài ứng viên.

Mục đích: chọn 30–40 loài cho mô hình nhận diện DỰA TRÊN SỐ LIỆU, không đoán.

Với mỗi loài trong data/species_candidates_input.csv, script lấy:
  - taxon id, tên tiếng Anh, tên tiếng Việt (nếu iNaturalist có), tình trạng bảo tồn
  - số quan sát research-grade có ảnh giấy phép CC0 / CC-BY / CC-BY-NC trên toàn cầu
  - số quan sát như trên ở Việt Nam
Kết quả ghi ra data/species_candidates.csv, sắp xếp theo số ảnh giảm dần.

Chạy (từ thư mục gốc dự án, chỉ cần Python, không cần cài thêm gì):
    python ai/data_collection/count_species_photos.py

Lưu ý:
  - "Quan sát" (observation) có thể có nhiều ảnh, nên số ảnh thật >= số quan sát.
  - Script gọi chậm (~2 giây/lần) để tôn trọng giới hạn của iNaturalist và có cache:
    chạy lại sẽ không gọi lại những gì đã lấy được.
"""

from __future__ import annotations

import csv
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.inaturalist.org/v1"
USER_AGENT = "wildverse-student-project/0.1 (github.com/RyanTran-825/wildverse)"
SECONDS_BETWEEN_CALLS = 2.0  # ~30 lần/phút, thấp hơn mức 60/phút iNaturalist khuyến nghị
PHOTO_LICENSES = "cc0,cc-by,cc-by-nc"

ROOT = Path(__file__).resolve().parents[2]
INPUT_CSV = ROOT / "data" / "species_candidates_input.csv"
OUTPUT_CSV = ROOT / "data" / "species_candidates.csv"
CACHE_FILE = ROOT / "data" / "raw" / "inat_count_cache.json"

_last_call = 0.0


def get_json(path: str, params: dict) -> dict:
    """GET tới iNaturalist, có giãn cách và tự thử lại khi bị giới hạn (HTTP 429)."""
    global _last_call
    url = f"{API}{path}?{urllib.parse.urlencode(params)}"
    for attempt in range(5):
        wait = SECONDS_BETWEEN_CALLS - (time.monotonic() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.monotonic()
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as err:
            if err.code in (429, 500, 502, 503):
                backoff = 10 * (attempt + 1)
                print(f"    HTTP {err.code}, chờ {backoff}s rồi thử lại...")
                time.sleep(backoff)
                continue
            raise
        except urllib.error.URLError as err:
            print(f"    Lỗi mạng ({err.reason}), chờ 10s rồi thử lại...")
            time.sleep(10)
    raise RuntimeError(f"Gọi thất bại sau 5 lần: {url}")


def load_cache() -> dict:
    if CACHE_FILE.exists():
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    return {}


def save_cache(cache: dict) -> None:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")


def find_country_place_id(name: str) -> int:
    """Tìm place_id của một quốc gia trên iNaturalist (admin_level 0 = cấp quốc gia)."""
    data = get_json("/places/autocomplete", {"q": name})
    for place in data.get("results", []):
        if place.get("admin_level") == 0 and place.get("name", "").lower() == name.lower():
            return place["id"]
    raise RuntimeError(f"Không tìm thấy quốc gia '{name}' trên iNaturalist")


def find_taxon(scientific_name: str, locale: str) -> dict | None:
    """Tìm đúng loài theo tên khoa học (khớp chính xác, cấp species)."""
    data = get_json(
        "/taxa",
        {"q": scientific_name, "rank": "species", "is_active": "true", "locale": locale},
    )
    for taxon in data.get("results", []):
        if taxon.get("name", "").lower() == scientific_name.lower():
            return taxon
    return None


def count_observations(taxon_id: int, place_id: int | None = None) -> int:
    """per_page=0: chỉ lấy tổng số (total_results), không tải dữ liệu từng quan sát."""
    params = {
        "taxon_id": taxon_id,
        "quality_grade": "research",
        "photo_license": PHOTO_LICENSES,
        "per_page": 0,
    }
    if place_id is not None:
        params["place_id"] = place_id
    return get_json("/observations", params)["total_results"]


def main() -> None:
    cache = load_cache()

    if "vietnam_place_id" not in cache:
        cache["vietnam_place_id"] = find_country_place_id("Vietnam")
        save_cache(cache)
    vn_place = cache["vietnam_place_id"]
    print(f"Việt Nam trên iNaturalist: place_id={vn_place}\n")

    with INPUT_CSV.open(encoding="utf-8") as f:
        candidates = list(csv.DictReader(f))

    rows = []
    for i, cand in enumerate(candidates, start=1):
        name = cand["scientific_name"].strip()
        print(f"[{i}/{len(candidates)}] {name}")
        species = cache.setdefault("species", {})

        if name not in species:
            taxon_en = find_taxon(name, "en")
            if taxon_en is None:
                print("    KHÔNG TÌM THẤY - kiểm tra lại tên khoa học")
                species[name] = {"missing": True}
                save_cache(cache)
                continue
            taxon_vi = find_taxon(name, "vi")
            status = (taxon_en.get("conservation_status") or {}).get("status", "")
            species[name] = {
                "taxon_id": taxon_en["id"],
                "common_name_en": taxon_en.get("preferred_common_name", ""),
                "common_name_vi": (taxon_vi or {}).get("preferred_common_name", ""),
                "conservation_status": status.upper(),
                "obs_global": count_observations(taxon_en["id"]),
                "obs_vietnam": count_observations(taxon_en["id"], vn_place),
            }
            save_cache(cache)  # lưu ngay: bị ngắt giữa chừng cũng không mất

        info = species[name]
        if info.get("missing"):
            continue
        # Tên tiếng Việt chỉ hợp lệ nếu khác tên tiếng Anh (iNat trả về tên Anh khi thiếu)
        vi_name = info["common_name_vi"] if info["common_name_vi"] != info["common_name_en"] else ""
        rows.append(
            {
                "scientific_name": name,
                "group": cand["group"],
                "common_name_en": info["common_name_en"],
                "common_name_vi": vi_name,
                "conservation_status": info["conservation_status"],
                "obs_global": info["obs_global"],
                "obs_vietnam": info["obs_vietnam"],
                "inat_taxon_id": info["taxon_id"],
                "note": cand.get("note", ""),
            }
        )
        print(f"    toàn cầu={info['obs_global']:,}  Việt Nam={info['obs_vietnam']:,}")

    rows.sort(key=lambda r: r["obs_global"], reverse=True)
    # utf-8-sig: Excel trên Windows đọc đúng tiếng Việt
    with OUTPUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nĐã ghi {len(rows)} loài vào {OUTPUT_CSV.relative_to(ROOT)}")
    enough = [r for r in rows if r["obs_global"] >= 500]
    print(f"Số loài có >= 500 quan sát dùng được: {len(enough)}")


if __name__ == "__main__":
    main()
