"""HTTP client lịch sự: giãn cách giữa các lần gọi, thử lại khi bị giới hạn, cache ra đĩa.

Cache giúp chạy lại pipeline nhanh và không làm phiền máy chủ của GBIF/Wikimedia.
Muốn lấy dữ liệu mới: xóa thư mục cache (data/raw/etl_cache).
"""

import hashlib
import json
import threading
import time
from pathlib import Path
from typing import Any

import httpx

# Wikimedia yêu cầu User-Agent mô tả được ứng dụng và có cách liên hệ
USER_AGENT = "WildverseBot/0.1 (student portfolio; https://github.com/RyanTran-825/wildverse)"


def is_api_error(data: Any) -> bool:
    """Một số API (MediaWiki/Wikidata) báo lỗi trong nội dung JSON dù mã HTTP là 200."""
    return isinstance(data, dict) and isinstance(data.get("error"), dict)


class CachedClient:
    def __init__(
        self,
        cache_dir: Path,
        min_interval: float = 1.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.cache_dir = cache_dir
        self.min_interval = min_interval
        self.client = client or httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True
        )
        # Giãn cách theo TỪNG máy chủ: gọi GBIF và Wikipedia song song không phải chờ nhau,
        # nhưng hai lần gọi liền nhau tới cùng một máy chủ vẫn cách nhau min_interval.
        self._last_call: dict[str, float] = {}
        self._host_locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()
        self.network_calls = 0

    def _host_lock(self, host: str) -> threading.Lock:
        with self._locks_guard:
            return self._host_locks.setdefault(host, threading.Lock())

    def _cache_path(self, url: str, params: dict) -> Path:
        key = url + "?" + json.dumps(params, sort_keys=True)
        digest = hashlib.sha256(key.encode()).hexdigest()[:24]
        host = httpx.URL(url).host.replace(".", "_")
        return self.cache_dir / host / f"{digest}.json"

    def get_json(self, url: str, params: dict | None = None) -> Any | None:
        """Trả về JSON, hoặc None nếu nguồn báo không có (404)."""
        params = params or {}
        path = self._cache_path(url, params)
        if path.exists():
            cached = json.loads(path.read_text(encoding="utf-8"))
            if not is_api_error(cached):  # cache cũ có thể lỡ lưu lỗi: bỏ qua, gọi lại
                return cached

        host = httpx.URL(url).host
        for attempt in range(5):
            with self._host_lock(host):
                wait = self.min_interval - (time.monotonic() - self._last_call.get(host, 0.0))
                if wait > 0:
                    time.sleep(wait)
                self._last_call[host] = time.monotonic()
                self.network_calls += 1
            try:
                response = self.client.get(url, params=params)
            except httpx.TransportError:
                # Lỗi mạng tạm thời (máy chủ ngắt kết nối, timeout...): đợi rồi thử lại
                time.sleep(3 * (attempt + 1))
                continue
            if response.status_code == 404:
                data = None
                break
            if response.status_code in (429, 500, 502, 503, 504):
                time.sleep(5 * (attempt + 1))
                continue
            response.raise_for_status()
            data = response.json()
            if is_api_error(data):
                # Ví dụ Wikidata: HTTP 200 nhưng nội dung là "search too busy".
                # Không được lưu vào cache, đợi lâu hơn rồi thử lại.
                time.sleep(10 * (attempt + 1))
                continue
            break
        else:
            raise RuntimeError(f"Gọi thất bại sau 5 lần: {url} {params}")

        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return data
