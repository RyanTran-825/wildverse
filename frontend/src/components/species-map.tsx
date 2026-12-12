"use client";

// Bản đồ phân bố vẽ bằng MapLibre GL (bản đồ vector):
//  - Nền: tile vector OpenFreeMap (dữ liệu OpenStreetMap, miễn phí, không cần API key).
//    Vì là vector nên TA tự tô màu (theo bảng màu xanh rừng của web) và tự chọn ngôn ngữ nhãn.
//  - Ô lục giác: tile vector của GBIF, mỗi ô có thuộc tính `total` = số quan sát, tô màu cam
//    đậm dần theo số lượng.
// File này chỉ chạy trong trình duyệt, xem species-map-loader.tsx.
import "maplibre-gl/dist/maplibre-gl.css";

import {
  type ExpressionSpecification,
  type LngLatBoundsLike,
  Map as MapLibreMap,
  NavigationControl,
  Popup,
  setWorkerUrl,
  type StyleSpecification,
} from "maplibre-gl";
import { useEffect, useRef, useState } from "react";

// Worker được chép vào public/ bởi scripts/copy-maplibre-worker.mjs
setWorkerUrl("/maplibre-gl-worker.mjs");

export type MapLabels = { natural: string; dark: string; observations: string };
type Theme = "natural" | "dark";
type Props = {
  gbifTaxonKey: number;
  locale: "vi" | "en";
  labels: MapLabels;
  height?: string;
  zoom?: number;
};

// ---------- Bảng màu (khớp globals.css) ----------
const THEMES = {
  natural: {
    land: "#f3efe2", // paper
    green: "#dde7cc", // rừng, cỏ
    park: "#cfe0bb",
    water: "#b9d6cf", // xanh ngọc nhạt, hợp tông xanh lá
    border: "#2f6b4a",
    road: "#e6dcc4",
    label: "#0d2619", // forest-900
    labelMinor: "#35584a",
    halo: "#f7f3e8",
    waterLabel: "#4a7f75",
  },
  dark: {
    land: "#0f2a1d",
    green: "#133524",
    park: "#174029",
    water: "#071710", // forest-950
    border: "#6f9f80",
    road: "#1d4330",
    label: "#e6f4d8",
    labelMinor: "#a9c9b2",
    halo: "#071710",
    waterLabel: "#5f8f78",
  },
} as const;

// Tên địa danh theo ngôn ngữ đang chọn. OpenStreetMap lưu tên nhiều thứ tiếng (name:vi, name:en);
// thiếu thì dùng name:latin (phiên âm chữ Latin) để không bao giờ hiện chữ Thái, chữ Hán...
function nameExpr(locale: "vi" | "en"): ExpressionSpecification {
  return locale === "vi"
    ? ["coalesce", ["get", "name:vi"], ["get", "name:latin"], ["get", "name"]]
    : ["coalesce", ["get", "name:en"], ["get", "name_en"], ["get", "name:latin"], ["get", "name"]];
}

function buildStyle(theme: Theme, locale: "vi" | "en", taxonKey: number): StyleSpecification {
  const c = THEMES[theme];
  const name = nameExpr(locale);
  const font = ["Noto Sans Regular"];
  const fontBold = ["Noto Sans Bold"];

  return {
    version: 8,
    glyphs: "https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf",
    sources: {
      osm: { type: "vector", url: "https://tiles.openfreemap.org/planet" },
      occurrences: {
        type: "vector",
        // bin=hex: GBIF gộp quan sát vào ô lục giác -> không lộ toạ độ chính xác
        tiles: [
          `https://api.gbif.org/v2/map/occurrence/density/{z}/{x}/{y}.mvt?srs=EPSG:3857&taxonKey=${taxonKey}&bin=hex&hexPerTile=40`,
        ],
        attribution: 'Occurrences &copy; <a href="https://www.gbif.org">GBIF.org</a>',
        maxzoom: 14,
      },
    },
    layers: [
      { id: "land", type: "background", paint: { "background-color": c.land } },
      {
        id: "landcover",
        type: "fill",
        source: "osm",
        "source-layer": "landcover",
        filter: ["in", ["get", "class"], ["literal", ["wood", "grass", "farmland", "wetland"]]],
        paint: { "fill-color": c.green, "fill-opacity": 0.8 },
      },
      {
        id: "park",
        type: "fill",
        source: "osm",
        "source-layer": "park",
        paint: { "fill-color": c.park, "fill-opacity": 0.7 },
      },
      { id: "water", type: "fill", source: "osm", "source-layer": "water", paint: { "fill-color": c.water } },
      {
        id: "rivers",
        type: "line",
        source: "osm",
        "source-layer": "waterway",
        filter: ["==", ["get", "class"], "river"],
        paint: { "line-color": c.water, "line-width": ["interpolate", ["linear"], ["zoom"], 5, 0.5, 10, 2] },
      },
      {
        id: "roads",
        type: "line",
        source: "osm",
        "source-layer": "transportation",
        minzoom: 6,
        filter: ["in", ["get", "class"], ["literal", ["motorway", "trunk", "primary"]]],
        paint: { "line-color": c.road, "line-width": ["interpolate", ["linear"], ["zoom"], 6, 0.5, 12, 3] },
      },
      {
        id: "border-country",
        type: "line",
        source: "osm",
        "source-layer": "boundary",
        filter: ["all", ["==", ["get", "admin_level"], 2], ["!=", ["get", "maritime"], 1]],
        paint: { "line-color": c.border, "line-width": 1.1, "line-dasharray": [3, 2], "line-opacity": 0.8 },
      },
      // ----- Ô lục giác: cam nhạt -> cam đậm -> đỏ nâu theo số quan sát -----
      {
        id: "hex-fill",
        type: "fill",
        source: "occurrences",
        "source-layer": "occurrence",
        paint: {
          "fill-color": [
            "interpolate",
            ["linear"],
            ["get", "total"],
            1, "#fbd5a5",
            5, "#f9a04a",
            25, "#f0832a",
            100, "#c2410c",
            500, "#7c2d12",
          ],
          "fill-opacity": 0.85,
        },
      },
      {
        id: "hex-line",
        type: "line",
        source: "occurrences",
        "source-layer": "occurrence",
        paint: { "line-color": theme === "dark" ? "#071710" : "#ffffff", "line-width": 0.6, "line-opacity": 0.8 },
      },
      // ----- Nhãn -----
      {
        id: "water-names",
        type: "symbol",
        source: "osm",
        "source-layer": "water_name",
        filter: ["==", ["geometry-type"], "Point"],
        layout: { "text-field": name, "text-font": font, "text-size": 11, "text-letter-spacing": 0.1 },
        paint: { "text-color": c.waterLabel, "text-halo-color": c.halo, "text-halo-width": 1 },
      },
      {
        id: "cities",
        type: "symbol",
        source: "osm",
        "source-layer": "place",
        minzoom: 4,
        filter: ["in", ["get", "class"], ["literal", ["city", "town"]]],
        layout: {
          "text-field": name,
          "text-font": font,
          "text-size": ["interpolate", ["linear"], ["zoom"], 4, 10, 10, 14],
          "symbol-sort-key": ["get", "rank"],
        },
        paint: { "text-color": c.labelMinor, "text-halo-color": c.halo, "text-halo-width": 1.2 },
      },
      {
        id: "countries",
        type: "symbol",
        source: "osm",
        "source-layer": "place",
        filter: ["==", ["get", "class"], "country"],
        layout: {
          "text-field": name,
          "text-font": fontBold,
          "text-size": ["interpolate", ["linear"], ["zoom"], 2, 10, 6, 15],
          "text-transform": "uppercase",
          "text-letter-spacing": 0.12,
          "text-max-width": 8,
        },
        paint: { "text-color": c.label, "text-halo-color": c.halo, "text-halo-width": 1.5 },
      },
    ],
  };
}

// ---------- Tự focus vào vùng có quan sát ----------
// Bản đồ mở ở góc nhìn toàn cầu (để tải ô lục giác của cả thế giới), đọc các ô đó rồi bay tới
// vùng chứa phần lớn quan sát. Không dùng vùng bao của MỌI quan sát: vài bản ghi ngoại lai
// (vd. hổ trong vườn thú ở Mỹ, Úc) sẽ kéo vùng bao ra gần như cả thế giới.
const KEEP = 0.96; // giữ 96% số quan sát ở giữa, bỏ 2% mỗi đầu
const MIN_SPAN = 4; // độ: loài chỉ ở một hòn đảo thì vẫn thấy chút cảnh quan xung quanh

type Point = { lng: number; lat: number; w: number };

function weightedRange(points: Point[], key: "lng" | "lat"): [number, number] {
  const sorted = [...points].sort((a, b) => a[key] - b[key]);
  const total = sorted.reduce((sum, p) => sum + p.w, 0);
  const cut = (total * (1 - KEEP)) / 2;
  let acc = 0;
  let lo = sorted[0][key];
  let hi = sorted[sorted.length - 1][key];
  for (const p of sorted) {
    acc += p.w;
    if (acc >= cut) {
      lo = p[key];
      break;
    }
  }
  acc = 0;
  for (const p of [...sorted].reverse()) {
    acc += p.w;
    if (acc >= cut) {
      hi = p[key];
      break;
    }
  }
  return [lo, hi];
}

function widen([lo, hi]: [number, number], min: number): [number, number] {
  const pad = Math.max(0, (min - (hi - lo)) / 2);
  return [lo - pad, hi + pad];
}

export function observationBounds(points: Point[]): LngLatBoundsLike | null {
  if (points.length === 0) return null;
  let [west, east] = weightedRange(points, "lng");
  // Loài quanh Thái Bình Dương (vd. 170°E đến -170°W): đo kinh độ theo 0..360 cho vùng hẹp hơn
  const shifted = points.map((p) => ({ ...p, lng: p.lng < 0 ? p.lng + 360 : p.lng }));
  const [w2, e2] = weightedRange(shifted, "lng");
  if (e2 - w2 < east - west) [west, east] = [w2, e2];
  [west, east] = widen([west, east], MIN_SPAN);
  const [south, north] = widen(weightedRange(points, "lat"), MIN_SPAN);
  return [
    [west, Math.max(south, -80)],
    [east, Math.min(north, 84)],
  ];
}

function hexCenters(m: MapLibreMap): Point[] {
  const points: Point[] = [];
  for (const f of m.querySourceFeatures("occurrences", { sourceLayer: "occurrence" })) {
    if (f.geometry.type !== "Polygon") continue;
    const ring = f.geometry.coordinates[0];
    if (!ring?.length) continue;
    const lng = ring.reduce((sum, c) => sum + c[0], 0) / ring.length;
    const lat = ring.reduce((sum, c) => sum + c[1], 0) / ring.length;
    points.push({ lng, lat, w: Number(f.properties?.total) || 1 });
  }
  return points;
}

export default function SpeciesMap({ gbifTaxonKey, locale, labels, height = "520px", zoom = 3.6 }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<MapLibreMap | null>(null);
  const [theme, setTheme] = useState<Theme>("natural");
  // Style đang áp dụng (theo nền/ngôn ngữ/loài): chỉ nạp lại khi thật sự đổi
  const applied = useRef(`natural|${locale}|${gbifTaxonKey}`);
  // Loài đang chờ focus (khi dữ liệu ô lục giác tải xong), và đây là lượt thứ mấy:
  // lượt 1 tính ở góc nhìn toàn cầu (ô rất to, chỉ gần đúng), lượt 2 căn lại theo ô nhỏ hơn
  const focusFor = useRef<number | null>(null);
  const focusPass = useRef(1);

  // Tạo bản đồ một lần
  useEffect(() => {
    if (!container.current) return;
    const m = new MapLibreMap({
      container: container.current,
      style: buildStyle("natural", locale, gbifTaxonKey),
      center: [20, 20],
      zoom: 0,
      minZoom: 0,
      maxZoom: 10,
      attributionControl: { compact: true },
    });
    // Ô ghi nguồn mặc định mở sẵn khá to; thu gọn lại thành nút (i), bấm vào mới hiện
    m.once("load", () => {
      container.current?.querySelector(".maplibregl-ctrl-attrib")?.classList.remove("maplibregl-compact-show");
    });
    m.scrollZoom.disable(); // tránh cuộn trang mà bản đồ lại phóng to
    m.addControl(new NavigationControl({ showCompass: false }), "top-left");

    // Rê chuột lên ô lục giác -> hiện số quan sát
    const popup = new Popup({ closeButton: false, closeOnClick: false, offset: 8 });
    m.on("mousemove", "hex-fill", (e) => {
      const total = e.features?.[0]?.properties?.total;
      if (total == null) return;
      m.getCanvas().style.cursor = "pointer";
      popup
        .setLngLat(e.lngLat)
        .setHTML(`<strong>${new Intl.NumberFormat(locale).format(Number(total))}</strong> ${labels.observations}`)
        .addTo(m);
    });
    m.on("mouseleave", "hex-fill", () => {
      m.getCanvas().style.cursor = "";
      popup.remove();
    });

    // Mỗi khi dữ liệu tải xong: nếu đang chờ focus thì tính vùng có quan sát rồi bay tới đó
    m.on("idle", () => {
      const key = focusFor.current;
      if (key === null || !m.getSource("occurrences")) return;
      const bounds = observationBounds(hexCenters(m));
      if (!bounds) {
        focusFor.current = null;
        if (focusPass.current === 1) m.easeTo({ center: [106.5, 16], zoom }); // chưa có quan sát: về Đông Nam Á
        return;
      }
      const first = focusPass.current === 1;
      // Lượt 1 xong thì chờ lượt 2 (căn lại khi ô ở mức zoom mới tải xong); lượt 2 là hết
      focusPass.current = 2;
      if (!first) focusFor.current = null;
      m.fitBounds(bounds, { padding: 40, maxZoom: 6, duration: first ? 1400 : 600 });
    });
    focusFor.current = gbifTaxonKey;
    focusPass.current = 1;

    map.current = m;
    return () => {
      m.remove();
      map.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- chỉ tạo một lần; đổi loài/ngôn ngữ/nền xử lý bên dưới
  }, []);

  // Đổi loài, ngôn ngữ hoặc nền -> nạp lại style (MapLibre chỉ cập nhật phần khác biệt).
  // Bỏ qua lần chạy đầu: style ban đầu đã truyền lúc tạo bản đồ và có thể còn đang tải,
  // gọi setStyle lúc đó khiến MapLibre phải dựng lại toàn bộ style.
  useEffect(() => {
    const key = `${theme}|${locale}|${gbifTaxonKey}`;
    if (!map.current || applied.current === key) return;
    applied.current = key;
    map.current.setStyle(buildStyle(theme, locale, gbifTaxonKey));
  }, [theme, locale, gbifTaxonKey]);

  // Đổi loài: về góc nhìn toàn cầu để tải ô của cả thế giới, rồi focus lại (xem sự kiện "idle")
  const focusedKey = useRef(gbifTaxonKey);
  useEffect(() => {
    if (!map.current || focusedKey.current === gbifTaxonKey) return;
    focusedKey.current = gbifTaxonKey;
    focusFor.current = gbifTaxonKey;
    focusPass.current = 1;
    map.current.jumpTo({ center: [20, 20], zoom: 0 });
  }, [gbifTaxonKey]);

  return (
    <div className="relative overflow-hidden rounded-2xl ring-1 ring-forest-900/10" style={{ height }}>
      <div ref={container} className="h-full w-full" />
      {/* Nút chọn nền */}
      <div className="absolute right-3 top-3 flex rounded-full bg-forest-950/80 p-0.5 text-xs font-semibold backdrop-blur">
        {(["natural", "dark"] as const).map((th) => (
          <button
            key={th}
            type="button"
            onClick={() => setTheme(th)}
            aria-pressed={theme === th}
            className={`rounded-full px-3 py-1 transition ${
              theme === th ? "bg-ember-500 text-white" : "text-white/75 hover:text-white"
            }`}
          >
            {labels[th]}
          </button>
        ))}
      </div>
    </div>
  );
}
