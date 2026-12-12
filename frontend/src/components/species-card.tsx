import Link from "next/link";

import { ConservationBadge } from "@/components/conservation-badge";
import { RemoteImage } from "@/components/remote-image";
import type { Dictionary } from "@/i18n/dictionaries";
import type { SpeciesSummary } from "@/lib/api";
import { displayName, isIllustration } from "@/lib/labels";

type Props = { species: SpeciesSummary; locale: "vi" | "en"; t: Dictionary; featured?: boolean; className?: string; eager?: boolean };

// Biểu tượng nét mảnh theo từng nhóm sinh vật (đồng bộ 13px, đơn giản, toát chủ đề đa dạng sinh học)
function GroupIcon({ group }: { group: string | null }) {
  const common = {
    viewBox: "0 0 16 16",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: "1.4",
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    className: "h-3.5 w-3.5 shrink-0 text-ember-300",
    "aria-hidden": true as const,
  };

  switch (group) {
    case "Mammals": // Dấu chân thú
      return (
        <svg {...common}>
          <path d="M5.2 11.5c0-1.6 1.2-2.7 2.8-2.7s2.8 1.1 2.8 2.7c0 1-1.1 1.6-2.8 1.6s-2.8-.6-2.8-1.6Z" />
          <circle cx="4.3" cy="6.6" r="1" fill="currentColor" stroke="none" />
          <circle cx="6.8" cy="4.8" r="1" fill="currentColor" stroke="none" />
          <circle cx="9.4" cy="4.8" r="1" fill="currentColor" stroke="none" />
          <circle cx="11.8" cy="6.6" r="1" fill="currentColor" stroke="none" />
        </svg>
      );
    case "Birds": // Lông vũ
      return (
        <svg {...common}>
          <path d="M13 3C9.2 3.2 6.2 5.6 4.6 9.6L3 13" />
          <path d="M13 3c-.2 3.8-2.6 6.8-6.6 8.4l-1.8-1.8" />
          <path d="M9.5 6.5 6.8 9.2" />
        </svg>
      );
    case "Fish": // Cá
      return (
        <svg {...common}>
          <path d="M13.5 8c-2.2-2.6-5.2-3.2-8-1.2L3 5v6l2.5-1.8c2.8 2 5.8 1.4 8-1.2Z" />
          <circle cx="10.4" cy="7.5" r="0.65" fill="currentColor" stroke="none" />
        </svg>
      );
    case "Insects": // Cánh bướm
      return (
        <svg {...common}>
          <path d="M8 4.5v7.5" />
          <path d="M8 7.5C6.2 4.5 2.8 4.5 3 7.5c.2 2.2 2.6 2.8 5 1.5" />
          <path d="M8 7.5C9.8 4.5 13.2 4.5 13 7.5c-.2 2.2-2.6 2.8-5 1.5" />
        </svg>
      );
    case "Reptiles": // Đường uốn bò sát
      return (
        <svg {...common}>
          <path d="M3 11.5c1.5-2.5 3.5-2.5 5 0s3.5 2.5 5 0" />
          <path d="M4.5 6.5c1.5-2 3.5-2 5 0s2.5 1.8 3.5.5" />
        </svg>
      );
    case "Amphibians": // Giọt nước & lá sen
      return (
        <svg {...common}>
          <path d="M8 2.8C6 5.6 4.5 7.6 4.5 9.6a3.5 3.5 0 0 0 7 0C11.5 7.6 10 5.6 8 2.8Z" />
        </svg>
      );
    case "Fungi": // Nấm rừng
      return (
        <svg {...common}>
          <path d="M3 8.5a5 5 0 0 1 10 0H3Z" />
          <path d="M6.8 8.5V13h2.4V8.5" />
        </svg>
      );
    default: // Chiếc lá (Plants / Other)
      return (
        <svg {...common}>
          <path d="M12.5 3.5C7 3.8 3.8 7 3.5 12.5c5.5-.3 8.7-3.5 9-9Z" />
          <path d="M3.5 12.5 9 7" />
        </svg>
      );
  }
}

// Thẻ loài dáng chiếc lá – trang tiêu bản thiên nhiên thống nhất, đơn giản nhưng đậm chất rừng WILDVERSE.
export function SpeciesCard({ species, locale, t, featured = false, className = "", eager = false }: Props) {
  const image = species.primary_image;
  const name = displayName(species, locale);
  const groupKey = species.animal_group ?? "Other";

  return (
    <Link
      href={`/${locale}/species/${species.slug}`}
      className={`group relative flex flex-col overflow-hidden rounded-tl-[2.5rem] rounded-tr-md rounded-br-[2.5rem] rounded-bl-md border border-forest-900/12 bg-[#fcfaf4] p-2.5 shadow-sm ring-1 ring-inset ring-forest-900/[0.04] transition duration-300 hover:-translate-y-1.5 hover:border-forest-600/45 hover:bg-white hover:shadow-xl hover:shadow-forest-950/12 ${className}`}
    >
      {/* Chồi lá nhỏ điểm xuyết ở góc nhọn trên-phải của thẻ tiêu bản */}
      <svg
        aria-hidden="true"
        viewBox="0 0 20 20"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.4"
        strokeLinecap="round"
        className="pointer-events-none absolute right-2 top-2 z-10 h-4 w-4 text-forest-700/35 transition duration-300 group-hover:rotate-12 group-hover:text-leaf-500"
      >
        <path d="M16 4C10.5 4.5 6.5 8 5 14c5.5-1 9.5-4.5 11-10Z" fill="currentColor" fillOpacity="0.16" />
        <path d="M4 16 11 9" />
      </svg>

      {/* Khung ảnh bo cùng dáng lá, lùi nhẹ vào trong như khung tranh sách thiên nhiên */}
      <div
        className={`relative overflow-hidden rounded-tl-[1.95rem] rounded-tr-sm rounded-br-[1.95rem] rounded-bl-sm bg-forest-100 ring-1 ring-forest-900/8 ${
          featured ? "aspect-[4/3] lg:aspect-auto lg:min-h-[320px] lg:flex-1" : "aspect-[4/3]"
        }`}
      >
        {image && isIllustration(image) ? (
          // Hình bóng minh họa: vẽ sáng màu trên nền xanh như bìa sách, không cắt xén
          <div className="relative flex h-full flex-col bg-gradient-to-br from-forest-800 to-forest-950">
            <div className="relative flex-1">
              <RemoteImage
                src={image.image_url}
                alt={name}
                fill
                loading={eager ? "eager" : "lazy"}
                sizes="(max-width: 640px) 60vw, 20vw"
                className="object-contain p-6 pb-2 opacity-80 invert transition duration-500 group-hover:scale-105"
              />
            </div>
            <p className="px-4 pb-3 text-[11px] uppercase tracking-wider text-forest-300">{t.explore.illustration}</p>
          </div>
        ) : image ? (
          <RemoteImage
            src={image.image_url}
            alt={name}
            fill
            loading={eager ? "eager" : "lazy"}
            sizes={featured ? "(max-width: 1024px) 100vw, 50vw" : "(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 25vw"}
            className="object-cover transition duration-500 group-hover:scale-105"
          />
        ) : (
          // Loài chưa có ảnh (phần lớn trong 2,3 triệu loài): ô màu kiểu bìa sách, ghi tên khoa học
          <div className="flex h-full flex-col justify-end bg-gradient-to-br from-forest-800 to-forest-950 p-4">
            <p className="font-display text-lg italic leading-tight text-leaf-200/90">{species.scientific_name}</p>
            <p className="mt-1 text-[11px] uppercase tracking-wider text-forest-300">{t.explore.noImage}</p>
          </div>
        )}

        {/* Phủ tối cực nhẹ chân ảnh để nhãn & mũi tên nổi bật */}
        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-12 bg-gradient-to-t from-forest-950/35 to-transparent" />

        {/* Nhãn nhóm loài kèm biểu tượng sinh vật nét mảnh */}
        <span className="absolute left-2.5 top-2.5 inline-flex items-center gap-1.5 rounded-tl-xl rounded-tr-sm rounded-br-xl rounded-bl-sm bg-forest-950/80 px-2.5 py-1 text-[10px] font-medium uppercase tracking-wider text-leaf-100 backdrop-blur-sm">
          <GroupIcon group={species.animal_group} />
          {t.groups[groupKey] ?? species.animal_group}
        </span>

        {/* Mũi tên nhỏ trượt hiện khi hover */}
        <span
          aria-hidden="true"
          className="absolute bottom-2.5 right-3 translate-x-1 text-xs font-semibold text-white/90 opacity-0 transition duration-300 group-hover:translate-x-0 group-hover:opacity-100"
        >
          →
        </span>
      </div>

      {/* Phần chữ tiêu bản: thoáng, rõ phân cấp, kèm hình gân lá chìm ở góc dưới phải */}
      <div className="relative flex flex-1 flex-col justify-between px-2 pb-2.5 pt-3.5">
        <div>
          <h3
            className={`font-display font-semibold leading-snug text-forest-900 transition-colors group-hover:text-ember-600 ${
              featured ? "text-3xl" : "text-lg"
            }`}
          >
            {name}
          </h3>
          <p className="mt-0.5 truncate text-sm italic text-forest-600/80">{species.scientific_name}</p>
        </div>

        {(species.status === "stub" || species.conservation_status) && (
          <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-forest-900/10 pt-2.5">
            {species.status === "stub" && (
              <span className="rounded-full bg-forest-100 px-2.5 py-0.5 text-xs text-forest-600">{t.explore.stub}</span>
            )}
            <ConservationBadge
              code={species.conservation_status}
              label={species.conservation_status ? t.iucn[species.conservation_status] : undefined}
            />
          </div>
        )}

        {/* Hình chiếc lá & gân lá mảnh chìm nhẹ ở góc bo lá phía dưới phải */}
        <svg
          aria-hidden="true"
          viewBox="0 0 48 48"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.2"
          strokeLinecap="round"
          className="pointer-events-none absolute -bottom-1 -right-1 h-12 w-12 text-forest-900/[0.08] transition-colors duration-300 group-hover:text-forest-500/25"
        >
          <path d="M42 42 C24 41 12 29 10 10 C29 12 41 24 42 42 Z" fill="currentColor" fillOpacity="0.35" stroke="none" />
          <path d="M42 42 C29 34 20 24 12 12" />
          <path d="M31 33 C33 27 35 23 38 20" />
          <path d="M23 25 C17 26 13 28 10 31" />
        </svg>
      </div>

      {/* Dải màu rừng → lá → cam quét nhẹ dọc cạnh đáy khi hover */}
      <span
        aria-hidden="true"
        className="pointer-events-none absolute bottom-0 left-0 h-[3px] w-0 bg-gradient-to-r from-forest-700 via-leaf-500 to-ember-500 transition-all duration-500 group-hover:w-full"
      />
    </Link>
  );
}
