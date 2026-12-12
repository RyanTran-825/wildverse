import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { AnnotatedPlate, PlateCredit } from "@/components/annotated-plate";
import { ConservationBadge } from "@/components/conservation-badge";
import { EnrichmentWatcher } from "@/components/enrichment-watcher";
import { PhotoGallery } from "@/components/photo-gallery";
import { RemoteImage } from "@/components/remote-image";
import { articleLength, WikiArticle } from "@/components/wiki-article";
import { SpeciesMapLoader } from "@/components/species-map-loader";
import { PLATES } from "@/data/plates";
import { type Dictionary, getDictionary } from "@/i18n/dictionaries";
import { getSpecies, type SpeciesDetail, type SpeciesImage } from "@/lib/api";
import { getOccurrenceCounts } from "@/lib/gbif";
import { LICENSES, displayName, isIllustration } from "@/lib/labels";

type Params = PageProps<"/[lang]/species/[slug]">["params"];
type Locale = "vi" | "en";

export async function generateMetadata({ params }: PageProps<"/[lang]/species/[slug]">): Promise<Metadata> {
  const [{ locale, t }, { slug }] = await Promise.all([getDictionary(), params]);
  const result = await getSpecies(slug, locale);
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
  const result = await getSpecies(slug, locale);
  if (!result.ok) {
    if (result.status === 404) notFound();
    return <p className="mx-auto mt-32 max-w-5xl px-6 text-ember-600">{result.error}</p>;
  }
  const s = result.data;
  const name = displayName(s, locale);
  const plate = PLATES[s.slug];
  // Hình bóng minh họa không làm ảnh bìa lớn: chỉ nằm cuối bộ sưu tập, ghi rõ là hình minh họa
  const photos = s.images.filter((img) => !isIllustration(img));
  const [hero, ...rest] = photos;
  const gallery = [...(plate ? photos : rest), ...s.images.filter(isIllustration)];
  const otherNames = s.names.filter((n) => !n.is_preferred && n.language === locale);

  // Chỉ một ngôn ngữ: bài của ngôn ngữ đang chọn, thiếu thì dùng bản còn lại + ghi chú.
  // Ưu tiên toàn văn bài Wikipedia (nhiều mục); chưa có thì dùng đoạn tóm tắt.
  const otherLang: Locale = locale === "vi" ? "en" : "vi";
  const ownArticle = s[`article_${locale}`];
  const otherArticle = s[`article_${otherLang}`];
  const own = ownArticle ?? s[`description_${locale}`];
  const other = otherArticle ?? s[`description_${otherLang}`];
  const descLang: Locale = own ? locale : otherLang;
  const article = descLang === locale ? ownArticle : otherArticle;
  const description = s[`description_${descLang}`];
  const wikiUrl = s[`wikipedia_url_${descLang}`];
  // Bài tiếng Việt chỉ vài dòng mà bản tiếng Anh dài hơn nhiều: cho đọc thêm (tự mở)
  const extra =
    own && otherArticle && articleLength(otherArticle) > 3 * Math.max(articleLength(ownArticle), (description ?? "").length, 1)
      ? otherArticle
      : null;
  // Trang tiếng Việt thiếu bài (hoặc bài quá ngắn) mà đã có bản dịch AI: hiện bản dịch, ghi rõ nguồn
  const aiArticle = locale === "vi" ? s.article_vi_ai : null;
  const aiDescription = locale === "vi" ? s.description_vi_ai : null;
  const useAi = Boolean(aiArticle || aiDescription) && (!own || Boolean(extra));

  return (
    <article>
      {/* ---------- Đầu trang: ảnh lớn (hoặc bản vẽ chú thích) + tên ---------- */}
      <header className="relative bg-forest-950 text-white">
        {/* Không có ảnh (loài mới có tên): đầu trang thấp lại, không để khoảng tối trống */}
        <div className={`relative overflow-hidden ${plate || hero ? "h-[72svh] min-h-[460px]" : "h-[44svh] min-h-[340px]"}`}>
          {plate ? (
            <AnnotatedPlate plate={plate} locale={locale} alt={name} priority showLegendOnMobile={false} className="absolute inset-0" />
          ) : hero ? (
            <RemoteImage src={hero.large_url ?? hero.image_url} alt={name} fill priority sizes="100vw" className="object-cover" />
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
        {s.article_pending ? (
          <EnrichmentWatcher
            key="content"
            message={s.status === "stub" ? t.species.enriching : t.species.articleLoading}
            stalledMessage={t.species.stalled}
            retryLabel={t.species.retry}
          />
        ) : (
          s.translation_pending &&
          locale === "vi" && (
            <EnrichmentWatcher
              key="translation"
              message={s.article_vi_ai || s.description_vi_ai ? t.species.translatingRest : t.species.translating}
              stalledMessage={t.species.stalled}
              retryLabel={t.species.retry}
            />
          )
        )}
        {plate && <p className="hidden text-sm text-forest-600 md:block">{t.species.plateHint}</p>}

        {/* ---------- Mô tả + phân loại ---------- */}
        <section className="grid gap-10 md:grid-cols-3">
          <div className="md:col-span-2">
            <h2 className="mb-3 font-display text-3xl font-semibold text-forest-900">{t.species.overview}</h2>
            {useAi ? (
              <>
                <p className="mb-4 rounded-lg bg-leaf-100 px-3 py-2 text-sm text-forest-800">
                  {t.species.aiTranslated(s.translation_model ?? "AI")}
                  {s.wikipedia_url_en && (
                    <>
                      {" "}
                      <a href={s.wikipedia_url_en} target="_blank" rel="noreferrer" className="font-medium text-ember-600 hover:underline">
                        {t.species.aiOriginal} ↗
                      </a>
                    </>
                  )}
                </p>
                {aiArticle ? (
                  <WikiArticle sections={aiArticle} lang="vi" contentsLabel={t.species.contents} />
                ) : (
                  <p lang="vi" className="whitespace-pre-line text-lg leading-relaxed text-forest-800">
                    {aiDescription}
                  </p>
                )}
              </>
            ) : (
              <>
                {!own && other && <p className="mb-3 rounded-lg bg-ember-300/20 px-3 py-2 text-sm text-forest-800">{t.species.onlyOtherLanguage}</p>}
                {article ? (
                  <WikiArticle sections={article} lang={descLang} contentsLabel={t.species.contents} />
                ) : description ? (
                  <p lang={descLang} className="whitespace-pre-line text-lg leading-relaxed text-forest-800">
                    {description}
                  </p>
                ) : (
                  <p className="text-forest-600">
                    {s.status === "enriched" ? t.species.enrichedEmpty : t.species.noDescription}
                  </p>
                )}
                {wikiUrl && (
                  <a href={wikiUrl} target="_blank" rel="noreferrer" className="mt-4 inline-block text-sm font-medium text-ember-600 hover:underline">
                    {t.species.readMore} ↗
                  </a>
                )}
                {extra && (
                  <details className="mt-8 rounded-xl border border-forest-900/10 bg-white/60 p-5">
                    <summary className="cursor-pointer font-medium text-forest-800">{t.species.moreInOther}</summary>
                    <div className="mt-4">
                      <WikiArticle sections={extra} lang={otherLang} contentsLabel={t.species.contents} />
                    </div>
                    {s[`wikipedia_url_${otherLang}`] && (
                      <a
                        href={s[`wikipedia_url_${otherLang}`] ?? undefined}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-4 inline-block text-sm font-medium text-ember-600 hover:underline"
                      >
                        {t.species.readMore} ↗
                      </a>
                    )}
                  </details>
                )}
              </>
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
            <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
              <h2 className="font-display text-3xl font-semibold text-forest-900">
                {t.species.gallery} <span className="text-lg font-normal text-forest-500">· {gallery.length}</span>
              </h2>
              {s.inat_taxon_id && (
                <a
                  href={`https://www.inaturalist.org/taxa/${s.inat_taxon_id}/browse_photos`}
                  target="_blank"
                  rel="noreferrer"
                  className="text-sm font-medium text-ember-600 hover:underline"
                >
                  {t.species.morePhotos} ↗
                </a>
              )}
            </div>
            <PhotoGallery
              images={gallery}
              alt={name}
              labels={{
                close: t.species.photoClose,
                prev: t.species.photoPrev,
                next: t.species.photoNext,
                counter: t.species.photoCounter,
                illustration: t.explore.illustration,
              }}
            />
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
      © {image.photographer ?? image.source} · {LICENSES[image.license] ?? image.license} · {image.source}
    </a>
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
    [
      t.species.environment,
      s.environment?.length
        ? s.environment.map((e) => t.explore.environments[e as keyof typeof t.explore.environments] ?? e).join(", ")
        : null,
      false,
    ],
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
