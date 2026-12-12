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

export default function SpeciesMap({ gbifTaxonKey, locale, labels, height = "520px", zoom = 3.6 }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<MapLibreMap | null>(null);
  const [theme, setTheme] = useState<Theme>("natural");
  // Style đang áp dụng (theo nền/ngôn ngữ/loài): chỉ nạp lại khi thật sự đổi
  const applied = useRef(`natural|${locale}|${gbifTaxonKey}`);

  // Tạo bản đồ một lần
  useEffect(() => {
    if (!container.current) return;
    const m = new MapLibreMap({
      container: container.current,
      style: buildStyle("natural", locale, gbifTaxonKey),
      center: [106.5, 16],
      zoom,
      minZoom: 1.5,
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
