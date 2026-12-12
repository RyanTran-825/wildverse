import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { AnnotatedPlate, PlateCredit } from "@/components/annotated-plate";
import { ConservationBadge } from "@/components/conservation-badge";
import { EnrichmentWatcher } from "@/components/enrichment-watcher";
import { SpeciesMapLoader } from "@/components/species-map-loader";
import { PLATES } from "@/data/plates";
import { type Dictionary, getDictionary } from "@/i18n/dictionaries";
import { getSpecies, type SpeciesDetail, type SpeciesImage } from "@/lib/api";
import { getOccurrenceCounts } from "@/lib/gbif";
import { LICENSES, displayName } from "@/lib/labels";

type Params = PageProps<"/[lang]/species/[slug]">["params"];
type Locale = "vi" | "en";

export async function generateMetadata({ params }: PageProps<"/[lang]/species/[slug]">): Promise<Metadata> {
  const [{ locale, t }, { slug }] = await Promise.all([getDictionary(), params]);
  const result = await getSpecies(slug);
  if (!result.ok) return { title: `${t.species.notFoundTitle} · WILDVERSE` };
  const s = result.data;
  const description = locale === "vi" ? (s.description_vi ?? s.description_en) : (s.description_en ?? s.description_vi);
  return {
    title: `${displayName(s, locale)} (${s.scientific_name}) · WILDVERSE`,
    description: (description ?? "").slice(0, 160),
  };
}

export default function SpeciesPage(props: PageProps<"/[lang]/species/[slug]">) {
  return (
    <main className="flex-1">
      <Suspense fallback={<DetailSkeleton />}>
        <SpeciesContent params={props.params} />
      </Suspense>
    </main>
  );
}

async function SpeciesContent({ params }: { params: Params }) {
  const [{ locale, t }, { slug }] = await Promise.all([getDictionary(), params]);
  const result = await getSpecies(slug);
  if (!result.ok) {
    if (result.status === 404) notFound();
    return <p className="mx-auto mt-32 max-w-5xl px-6 text-ember-600">{result.error}</p>;
  }
  const s = result.data;
  const name = displayName(s, locale);
  const plate = PLATES[s.slug];
  const [hero, ...rest] = s.images;
  const gallery = plate ? s.images : rest;
  const otherNames = s.names.filter((n) => !n.is_preferred && n.language === locale);

  // Chỉ một ngôn ngữ: lấy mô tả của ngôn ngữ đang chọn, thiếu thì dùng bản còn lại + ghi chú
  const own = locale === "vi" ? s.description_vi : s.description_en;
  const other = locale === "vi" ? s.description_en : s.description_vi;
  const description = own ?? other;
  const descLang: Locale = own ? locale : locale === "vi" ? "en" : "vi";
  const wikiUrl = descLang === "vi" ? s.wikipedia_url_vi : s.wikipedia_url_en;

  return (
    <article>
      {/* ---------- Đầu trang: ảnh lớn (hoặc bản vẽ chú thích) + tên ---------- */}
      <header className="relative bg-forest-950 text-white">
        {/* Không có ảnh (loài mới có tên): đầu trang thấp lại, không để khoảng tối trống */}
        <div className={`relative overflow-hidden ${plate || hero ? "h-[72svh] min-h-[460px]" : "h-[44svh] min-h-[340px]"}`}>
          {plate ? (
            <AnnotatedPlate plate={plate} locale={locale} alt={name} priority showLegendOnMobile={false} className="absolute inset-0" />
          ) : hero ? (
            <Image src={hero.large_url ?? hero.image_url} alt={name} fill priority sizes="100vw" className="object-cover" />
          ) : null}
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-forest-950 via-forest-950/20 to-forest-950/60" />
          <div className="absolute inset-x-0 bottom-0 mx-auto max-w-6xl px-6 pb-8">
            <Link href={`/${locale}/species`} className="text-sm text-leaf-200 hover:text-white">
              {t.species.back}
            </Link>
            <p className="mt-4 text-xs font-semibold uppercase tracking-[0.3em] text-leaf-300">
              {t.groups[s.animal_group ?? "Other"] ?? s.animal_group}
            </p>
            <h1 className="mt-2 font-display text-5xl font-semibold leading-tight sm:text-6xl">{name}</h1>
            <p className="mt-1 text-xl italic text-forest-200">{s.scientific_name}</p>
            <div className="mt-4 flex flex-wrap items-center gap-4">
              <ConservationBadge
                code={s.conservation_status}
                label={s.conservation_status ? t.iucn[s.conservation_status] : undefined}
              />
              {plate ? <PlateCredit plate={plate} /> : hero ? <Credit image={hero} dark /> : null}
            </div>
          </div>
        </div>
        {plate && <MobileLegend plate={plate} locale={locale} />}
      </header>

      <div className="mx-auto max-w-6xl space-y-14 px-6 py-12">
        {s.status === "stub" && <EnrichmentWatcher message={t.species.enriching} />}
        {plate && <p className="hidden text-sm text-forest-600 md:block">{t.species.plateHint}</p>}

        {/* ---------- Mô tả + phân loại ---------- */}
        <section className="grid gap-10 md:grid-cols-3">
          <div className="md:col-span-2">
            <h2 className="mb-3 font-display text-3xl font-semibold text-forest-900">{t.species.overview}</h2>
            {!own && other && <p className="mb-3 rounded-lg bg-ember-300/20 px-3 py-2 text-sm text-forest-800">{t.species.onlyOtherLanguage}</p>}
            {description ? (
              <p lang={descLang} className="whitespace-pre-line text-lg leading-relaxed text-forest-800">
                {description}
              </p>
            ) : (
              <p className="text-forest-600">
                {s.status === "enriched" ? t.species.enrichedEmpty : t.species.noDescription}
              </p>
            )}
            {wikiUrl && (
              <a href={wikiUrl} target="_blank" rel="noreferrer" className="mt-3 inline-block text-sm font-medium text-ember-600 hover:underline">
                {t.species.readMore} ↗
              </a>
            )}
            {otherNames.length > 0 && (
              <p className="mt-6 text-sm text-forest-600">
                <span className="font-medium text-forest-800">{t.species.otherNames}:</span>{" "}
                {otherNames.map((n) => n.name).slice(0, 6).join(", ")}
              </p>
            )}
          </div>
          <Taxonomy s={s} t={t} />
        </section>

        {/* ---------- Phân bố ---------- */}
        {s.gbif_taxon_key && (
          <section>
            <h2 className="mb-4 font-display text-3xl font-semibold text-forest-900">{t.species.distribution}</h2>
            <Suspense fallback={<div className="mb-4 h-20" />}>
              <Counts taxonKey={s.gbif_taxon_key} locale={locale} t={t} />
            </Suspense>
            <SpeciesMapLoader gbifTaxonKey={s.gbif_taxon_key} height="420px" zoom={3} locale={locale} labels={{ natural: t.map.baseNatural, dark: t.map.baseDark, observations: t.map.hexObservations }} />
            <p className="mt-2 text-xs text-forest-600">{t.map.privacy}</p>
          </section>
        )}

        {/* ---------- Ảnh ---------- */}
        {gallery.length > 0 && (
          <section>
            <h2 className="mb-4 font-display text-3xl font-semibold text-forest-900">{t.species.gallery}</h2>
            <div className="grid grid-cols-2 gap-4 md:grid-cols-3">
              {gallery.map((img) => (
                <Photo key={img.source_url} image={img} alt={name} />
              ))}
            </div>
          </section>
        )}

        <Sources s={s} t={t} />
      </div>
    </article>
  );
}

function MobileLegend({ plate, locale }: { plate: NonNullable<(typeof PLATES)[string]>; locale: Locale }) {
  return (
    <ol className="mx-auto grid max-w-6xl gap-2 px-6 pb-8 text-sm text-forest-100 md:hidden">
      {plate.points.map((p, i) => (
        <li key={i}>
          <span className="mr-2 font-semibold text-ember-400">{String(i + 1).padStart(2, "0")}</span>
          <span className="font-medium text-white">{p.title[locale]}</span> · {p.text[locale]}
        </li>
      ))}
    </ol>
  );
}

async function Counts({ taxonKey, locale, t }: { taxonKey: number; locale: Locale; t: Dictionary }) {
  const counts = await getOccurrenceCounts(taxonKey);
  if (!counts) return null;
  const fmt = new Intl.NumberFormat(locale);
  return (
    <div className="mb-4 grid grid-cols-2 gap-4 sm:max-w-md">
      <div className="rounded-2xl bg-forest-900 p-4 text-white">
        <p className="font-display text-3xl text-ember-400">{fmt.format(counts.global)}</p>
        <p className="text-sm text-forest-200">{t.map.observations}</p>
      </div>
      <div className="rounded-2xl bg-forest-900 p-4 text-white">
        <p className="font-display text-3xl text-ember-400">{fmt.format(counts.vietnam)}</p>
        <p className="text-sm text-forest-200">{t.map.inVietnam}</p>
      </div>
    </div>
  );
}

function Credit({ image, dark = false }: { image: SpeciesImage; dark?: boolean }) {
  // Ghi công bắt buộc theo giấy phép Creative Commons
  return (
    <a
      href={image.source_url}
      target="_blank"
      rel="noreferrer"
      className={`text-xs hover:underline ${dark ? "text-white/60 hover:text-white" : "text-forest-600"}`}
    >
      © {image.photographer ?? "iNaturalist"} · {LICENSES[image.license] ?? image.license} · iNaturalist
    </a>
  );
}

function Photo({ image, alt }: { image: SpeciesImage; alt: string }) {
  return (
    <figure>
      <div className="relative aspect-[4/3] overflow-hidden rounded-2xl bg-forest-100">
        <Image src={image.large_url ?? image.image_url} alt={alt} fill sizes="(max-width: 768px) 50vw, 33vw" className="object-cover transition duration-500 hover:scale-105" />
      </div>
      <figcaption className="mt-1">
        <Credit image={image} />
      </figcaption>
    </figure>
  );
}

function Taxonomy({ s, t }: { s: SpeciesDetail; t: Dictionary }) {
  const r = t.species.ranks;
  const rows: [string, string | null, boolean][] = [
    [r.kingdom, s.taxonomy.kingdom, false],
    [r.phylum, s.taxonomy.phylum, false],
    [r.class, s.taxonomy.class_name, false],
    [r.order, s.taxonomy.order_name, false],
    [r.family, s.taxonomy.family, false],
    [r.genus, s.taxonomy.genus, true],
    [r.species, s.scientific_name, true],
    [t.species.authorship, s.authorship, false],
  ];
  return (
    <aside className="h-fit rounded-2xl bg-paper-dark p-6">
      <h2 className="mb-4 font-display text-xl font-semibold text-forest-900">{t.species.taxonomy}</h2>
      <dl className="space-y-2 text-sm">
        {rows.map(([label, value, italic]) => (
          <div key={label} className="flex justify-between gap-4 border-b border-forest-900/10 pb-1.5 last:border-0">
            <dt className="text-forest-600">{label}</dt>
            <dd className={`text-right text-forest-900 ${italic ? "italic" : ""}`}>{value ?? "—"}</dd>
          </div>
        ))}
      </dl>
      {s.is_cv_supported && <p className="mt-4 rounded-lg bg-leaf-200 p-2.5 text-xs text-forest-900">{t.species.cvSupported}</p>}
    </aside>
  );
}

function Sources({ s, t }: { s: SpeciesDetail; t: Dictionary }) {
  return (
    <section className="border-t border-forest-900/10 pt-6">
      <h2 className="mb-3 font-display text-xl font-semibold text-forest-900">{t.species.sources}</h2>
      <ul className="space-y-1 text-sm text-forest-700">
        {s.sources.map((src) => (
          <li key={`${src.field}-${src.url}`}>
            <span className="font-medium text-forest-900">{t.species.fields[src.field] ?? src.field}:</span>{" "}
            <a href={src.url} target="_blank" rel="noreferrer" className="text-ember-600 hover:underline">
              {src.provider}
            </a>{" "}
            · {src.license} · {src.attribution}
          </li>
        ))}
      </ul>
    </section>
  );
}

function DetailSkeleton() {
  return <div className="h-[72svh] min-h-[460px] animate-pulse bg-forest-900" />;
}
