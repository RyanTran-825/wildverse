"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { ConservationBadge } from "@/components/conservation-badge";
import type { SpeciesSummary } from "@/lib/api";
import { displayName } from "@/lib/labels";

// Chọn 6 loài tiêu biểu đại diện các tầng rừng (3 trái - 3 phải) để khớp trọn chiều dài tự nhiên của cây
const TREE_ORDER = [
  "pycnonotus-jocosus", // 0 - Trái (tán cao · Chim)
  "papilio-memnon", // 1 - Phải (cành trên · Côn trùng)
  "gekko-gecko", // 2 - Trái (thân giữa · Bò sát)
  "elephas-maximus", // 3 - Phải (tầng dưới · Thú)
  "panthera-tigris", // 4 - Trái (gốc rừng · Thú)
  "kaloula-pulchra", // 5 - Phải (sát rễ · Lưỡng cư)
];
const MAX_TREE_ITEMS = 6;

type Props = {
  items: SpeciesSummary[];
  locale: "vi" | "en";
  groups: Record<string, string>;
  iucn: Record<string, string>;
  noImageLabel: string;
};

export function FeaturedTreeShowcase({ items, locale, groups, iucn, noImageLabel }: Props) {
  const [revealed, setRevealed] = useState<Record<string, boolean>>({});
  const rowRefs = useRef<Record<string, HTMLDivElement | null>>({});

  // Chọn tối đa 6 loài theo thứ tự tầng cây để vừa khít chiều dài tự nhiên của cây
  const itemBySlug = new Map(items.map((item) => [item.slug, item]));
  const ordered: SpeciesSummary[] = [];
  const used = new Set<string>();

  for (const slug of TREE_ORDER) {
    const found = itemBySlug.get(slug);
    if (found) {
      ordered.push(found);
      used.add(slug);
    }
  }
  for (const item of items) {
    if (ordered.length >= MAX_TREE_ITEMS) break;
    if (!used.has(item.slug)) ordered.push(item);
  }

  // Hiệu ứng xuất hiện mượt khi cuộn tới từng loài (trái trượt từ trái, phải trượt từ phải)
  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            const slug = (entry.target as HTMLElement).dataset.slug;
            if (slug) {
              setRevealed((prev) => (prev[slug] ? prev : { ...prev, [slug]: true }));
              observer.unobserve(entry.target);
            }
          }
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.15 },
    );

    Object.values(rowRefs.current).forEach((node) => {
      if (node) observer.observe(node);
    });

    return () => observer.disconnect();
  }, [items]);

  return (
    <div className="relative mx-auto max-w-6xl pt-4">
      {/* Ảnh cây tách nền đứng dọc tự nhiên ở giữa — sắc nét hoàn toàn, không blur, không co giãn */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 bottom-0 top-0 flex items-end justify-center overflow-hidden lg:overflow-visible"
      >
        <Image
          src="/images/featured-tree.webp"
          alt=""
          width={1013}
          height={1800}
          sizes="(min-width: 1280px) 560px, (min-width: 1024px) 500px, 380px"
          className="h-auto w-[340px] max-w-none select-none opacity-20 drop-shadow-[0_18px_24px_rgba(7,23,16,0.12)] sm:w-[420px] lg:w-[500px] lg:opacity-100 xl:w-[560px]"
        />
      </div>

      {/* Danh sách 6 thẻ hình tròn + chữ kế bên, trải đều từ ngọn xuống gốc vừa khít chiều dài cây */}
      <div className="relative z-20 flex flex-col gap-7 pb-14 lg:min-h-[900px] lg:justify-between lg:gap-0 lg:pb-12 lg:pt-8 xl:min-h-[1000px]">
        {ordered.map((species, index) => {
          const isLeft = index % 2 === 0;
          const isVisible = !!revealed[species.slug];
          const image = species.primary_image;
          const name = displayName(species, locale);
          const groupLabel = groups[species.animal_group] ?? species.animal_group;
          const iucnLabel = species.conservation_status ? iucn[species.conservation_status] : undefined;

          return (
            <div
              key={species.slug}
              ref={(el) => {
                rowRefs.current[species.slug] = el;
              }}
              data-slug={species.slug}
              className={`flex w-full ${isLeft ? "lg:justify-start" : "lg:justify-end"}`}
            >
              <div
                className={`w-full transition-all duration-700 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:translate-x-0 motion-reduce:opacity-100 lg:w-[39%] xl:w-[38%] ${
                  isVisible
                    ? "translate-x-0 opacity-100"
                    : isLeft
                      ? "-translate-x-8 opacity-0"
                      : "translate-x-8 opacity-0"
                }`}
              >
                <Link
                  href={`/${locale}/species/${species.slug}`}
                  className={`group flex items-center gap-4 sm:gap-5 ${
                    isLeft ? "flex-row lg:flex-row-reverse" : "flex-row"
                  }`}
                >
                  {/* Đường nét nối mảnh + chấm cam hướng về thân cây (chỉ hiện trên desktop) */}
                  <div
                    aria-hidden="true"
                    className={`hidden shrink-0 items-center lg:flex ${isLeft ? "flex-row-reverse" : "flex-row"}`}
                  >
                    <span className="h-2.5 w-2.5 rounded-full border-2 border-paper bg-forest-900/60 transition duration-300 group-hover:scale-125 group-hover:bg-ember-500" />
                    <span className="h-px w-8 border-t border-dashed border-forest-900/30 transition-colors duration-300 group-hover:border-ember-500 xl:w-12" />
                  </div>

                  {/* Khung tròn chứa ảnh loài */}
                  <div className="relative h-24 w-24 shrink-0 overflow-hidden rounded-full bg-forest-100 shadow-lg shadow-forest-950/15 ring-4 ring-paper transition duration-300 group-hover:-translate-y-1 group-hover:shadow-xl group-hover:ring-ember-400 sm:h-28 sm:w-28 lg:h-32 lg:w-32 xl:h-36 xl:w-36">
                    {image ? (
                      <Image
                        src={image.image_url}
                        alt={name}
                        fill
                        sizes="(max-width: 640px) 96px, (max-width: 1024px) 112px, 144px"
                        className="object-cover transition duration-500 group-hover:scale-110"
                      />
                    ) : (
                      <div className="flex h-full items-center justify-center px-2 text-center text-xs text-forest-400">
                        {noImageLabel}
                      </div>
                    )}
                  </div>

                  {/* Thông tin loài đặt ngay kế bên vòng tròn ảnh (không nền hộp khi hover) */}
                  <div
                    className={`min-w-0 flex-1 py-1 ${
                      isLeft ? "text-left lg:text-right" : "text-left"
                    }`}
                  >
                    <span className="inline-block text-[11px] font-semibold uppercase tracking-[0.2em] text-forest-500">
                      {groupLabel}
                    </span>
                    <h3 className="mt-0.5 font-display text-xl font-semibold leading-snug text-forest-900 transition-colors group-hover:text-ember-600 sm:text-2xl">
                      {name}
                    </h3>
                    <p className="truncate text-sm italic text-forest-600/80">{species.scientific_name}</p>
                    {species.conservation_status && (
                      <div className={`mt-2 flex ${isLeft ? "justify-start lg:justify-end" : "justify-start"}`}>
                        <ConservationBadge code={species.conservation_status} label={iucnLabel} />
                      </div>
                    )}
                  </div>
                </Link>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
