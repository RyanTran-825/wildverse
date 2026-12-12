import Link from "next/link";

import { ConservationBadge } from "@/components/conservation-badge";
import { RemoteImage } from "@/components/remote-image";
import type { Dictionary } from "@/i18n/dictionaries";
import type { SpeciesSummary } from "@/lib/api";
import { displayName, isIllustration } from "@/lib/labels";

type Props = { species: SpeciesSummary; locale: "vi" | "en"; t: Dictionary; featured?: boolean; className?: string; eager?: boolean };

export function SpeciesCard({ species, locale, t, featured = false, className = "", eager = false }: Props) {
  const image = species.primary_image;
  const name = displayName(species, locale);
  return (
    <Link
      href={`/${locale}/species/${species.slug}`}
      className={`group flex flex-col overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-forest-900/5 transition duration-300 hover:-translate-y-1 hover:shadow-xl hover:shadow-forest-900/10 ${className}`}
    >
      <div className={`relative overflow-hidden bg-forest-100 ${featured ? "aspect-[4/3] lg:aspect-auto lg:min-h-[320px] lg:flex-1" : "aspect-[4/3]"}`}>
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
        <span className="absolute left-3 top-3 rounded-full bg-forest-950/70 px-2.5 py-0.5 text-[11px] font-medium uppercase tracking-wider text-leaf-200 backdrop-blur">
          {t.groups[species.animal_group ?? "Other"] ?? species.animal_group}
        </span>
      </div>
      <div className="space-y-1.5 p-4">
        <h3 className={`font-display font-semibold leading-snug text-forest-900 group-hover:text-forest-600 ${featured ? "text-3xl" : "text-lg"}`}>
          {name}
        </h3>
        <p className="text-sm italic text-forest-600/80">{species.scientific_name}</p>
        <div className="flex flex-wrap items-center gap-2 pt-1">
          {species.status === "stub" && (
            <span className="rounded-full bg-forest-100 px-2.5 py-0.5 text-xs text-forest-600">{t.explore.stub}</span>
          )}
          <ConservationBadge
            code={species.conservation_status}
            label={species.conservation_status ? t.iucn[species.conservation_status] : undefined}
          />
        </div>
      </div>
    </Link>
  );
}
