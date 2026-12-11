import Image from "next/image";

import type { Plate } from "@/data/plates";

// Ảnh có chấm chú thích nối với nhãn, kiểu tranh minh hoạ trong sách thiên nhiên.
//
// SVG phủ lên ảnh dùng viewBox = kích thước ảnh gốc, nên toạ độ chấm (pixel ảnh gốc) luôn
// trùng vị trí trên màn hình:
//   fit="natural": khung giữ đúng tỉ lệ ảnh, không cắt gì (ảnh rõ nét, đủ cả con vật).
//   fit="cover":   ảnh lấp đầy khung và bị cắt; SVG dùng "xMidYMid slice" để bị cắt y hệt.

type Props = {
  plate: Plate;
  locale: "vi" | "en";
  alt: string;
  fit?: "natural" | "cover";
  priority?: boolean;
  sizes?: string;
  className?: string;
  showLegendOnMobile?: boolean;
};

export function AnnotatedPlate({
  plate,
  locale,
  alt,
  fit = "cover",
  priority,
  sizes = "100vw",
  className = "",
  showLegendOnMobile = true,
}: Props) {
  const { image, points } = plate;
  const k = plate.labelScale ?? 1;
  const underline = 150 * k;

  return (
    <figure className={className}>
      <div
        className={fit === "natural" ? "relative w-full" : "relative h-full w-full"}
        style={fit === "natural" ? { aspectRatio: `${image.width} / ${image.height}` } : undefined}
      >
        <Image src={image.src} alt={alt} fill priority={priority} sizes={sizes} className="object-cover object-center" />
        <svg
          viewBox={`0 0 ${image.width} ${image.height}`}
          preserveAspectRatio="xMidYMid slice"
          className="absolute inset-0 h-full w-full"
          role="img"
          aria-label={alt}
        >
          <defs>
            <filter id="plate-shadow" x="-20%" y="-20%" width="140%" height="140%">
              <feDropShadow dx="0" dy="1" stdDeviation={1.5 * k} floodColor="#000" floodOpacity="0.75" />
            </filter>
          </defs>
          {points.map((p, i) => {
            const dir = p.anchor === "end" ? -1 : 1;
            const lineY = p.labelY + 8 * k;
            // Gạch chân chạy từ labelX theo hướng chữ. Đường kẻ đi từ chấm tới đầu gạch chân
            // GẦN chấm hơn, rồi chạy dọc gạch chân tới đầu kia.
            const ends = [p.labelX, p.labelX + dir * underline];
            const [near, far] = Math.abs(ends[0] - p.x) <= Math.abs(ends[1] - p.x) ? ends : [ends[1], ends[0]];
            const elbowX = near + Math.sign(p.x - near) * 14 * k;
            return (
              <g key={i} className="group" filter="url(#plate-shadow)">
                <title>{`${p.title[locale]}: ${p.text[locale]}`}</title>
                <polyline
                  points={`${p.x},${p.y} ${elbowX},${lineY} ${far},${lineY}`}
                  fill="none"
                  stroke="#f7f3e8"
                  strokeWidth={1.1 * k}
                  strokeOpacity={0.9}
                  className="transition-[stroke] duration-200 group-hover:stroke-[#f9a04a]"
                />
                <circle cx={p.x} cy={p.y} r={6 * k} className="plate-dot-ring" fill="#f0832a" />
                <circle cx={p.x} cy={p.y} r={5 * k} fill="#f0832a" stroke="#fff" strokeWidth={1.6 * k} />
                <circle cx={p.x} cy={p.y} r={1.6 * k} fill="#fff" />
                <g className="hidden md:inline">
                  <text
                    x={p.labelX}
                    y={p.labelY}
                    textAnchor={p.anchor}
                    fill="#fff"
                    fontSize={15 * k}
                    fontWeight={600}
                    style={{ fontFamily: "var(--font-display)" }}
                  >
                    <tspan fill="#f9a04a" fontFamily="var(--font-sans)" fontSize={11 * k} fontWeight={700}>
                      {String(i + 1).padStart(2, "0")}
                      {"  "}
                    </tspan>
                    {p.title[locale]}
                  </text>
                  <text x={p.labelX} y={p.labelY + 26 * k} textAnchor={p.anchor} fill="#e6f4d8" fontSize={10.5 * k}>
                    {p.text[locale]}
                  </text>
                </g>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Màn hình nhỏ: nhãn trong ảnh bị ẩn, thay bằng danh sách đánh số */}
      {showLegendOnMobile && <PlateLegend plate={plate} locale={locale} className="md:hidden" />}
    </figure>
  );
}

export function PlateLegend({ plate, locale, className = "" }: { plate: Plate; locale: "vi" | "en"; className?: string }) {
  return (
    <ol className={`grid gap-2 py-4 text-sm text-forest-100 ${className}`}>
      {plate.points.map((p, i) => (
        <li key={i}>
          <span className="mr-2 font-semibold text-ember-400">{String(i + 1).padStart(2, "0")}</span>
          <span className="font-medium text-white">{p.title[locale]}</span> · {p.text[locale]}
        </li>
      ))}
    </ol>
  );
}

export function PlateCredit({ plate, className = "text-white/60 hover:text-white" }: { plate: Plate; className?: string }) {
  return (
    <a href={plate.image.sourceUrl} target="_blank" rel="noreferrer" className={`text-[11px] ${className}`}>
      © {plate.image.photographer} · {plate.image.license}
      {plate.image.license.startsWith("CC") ? " · iNaturalist" : ""}
    </a>
  );
}
