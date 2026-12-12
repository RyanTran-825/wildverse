import Image from "next/image";
import Link from "next/link";
import { Suspense } from "react";

import { PlateCredit } from "@/components/annotated-plate";
import { ConservationBadge } from "@/components/conservation-badge";
import { CoverSnakeEye } from "@/components/cover-snake-eye";
import { FeaturedTreeShowcase } from "@/components/featured-tree-showcase";
import { SpeciesMapLoader } from "@/components/species-map-loader";
import { COVER_PLATE, PLATES } from "@/data/plates";
import { getDictionary } from "@/i18n/dictionaries";
import { getSpecies, getSpeciesStats, listSpecies } from "@/lib/api";
import { TREE_ORDER } from "@/lib/featured";
import { displayName } from "@/lib/labels";

// Bố cục kiểu tạp chí: trang bìa (chữ một bên, ảnh một bên) -> mục lục -> bài chân dung loài
// -> lưới loài nổi bật -> bản đồ.

const FEATURE_SLUG = "pygathrix-nemaeus";

export default async function Home() {
  const { locale, t } = await getDictionary();

  return (
    <main className="flex-1">
      {/* ================= TRANG BÌA =================
          Ảnh rắn phủ kín màn hình, chữ đè lên khoảng nền tối bên trái ảnh (như bìa tạp chí).
          Chú thích chi tiết chỉ có ở trang chi tiết loài, trang bìa để ảnh "sạch". */}
      <section className="relative h-[100svh] min-h-[560px] overflow-hidden bg-forest-950 text-white">
        <Image
          src={COVER_PLATE.image.src}
          alt={`${t.cover.title} (${t.cover.sci})`}
          fill
          priority
          sizes="100vw"
          // Màn hình dọc (điện thoại) bị cắt hai bên: chọn vị trí khung để đầu rắn vẫn nằm trong ảnh
          className="object-cover object-[40%_center] lg:object-center"
        />
        <CoverSnakeEye />
        {/* Lớp phủ: tối dần từ trái sang phải và ở mép dưới, để chữ trắng luôn đọc rõ */}
        <div className="pointer-events-none absolute inset-0 bg-black/35 lg:bg-transparent lg:bg-gradient-to-r lg:from-black/70 lg:via-black/25 lg:to-transparent" />
        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-1/3 bg-gradient-to-t from-black/60 to-transparent" />

        <div className="relative mx-auto flex h-full max-w-7xl flex-col px-6 pb-8 pt-20">
          <div className="flex items-center justify-between border-b border-white/20 pb-3 text-[11px] font-semibold uppercase tracking-[0.25em] text-leaf-200">
            <span>{t.cover.issue}</span>
            <span className="hidden sm:inline">{t.hero.eyebrow}</span>
          </div>

          <div className="flex max-w-xl flex-1 flex-col justify-center">
            <h1 className="font-display font-semibold leading-[0.82] tracking-tight drop-shadow-[0_4px_24px_rgba(0,0,0,0.5)]">
              <span className="block text-[clamp(3.5rem,min(10vw,14svh),8.5rem)]">WILD</span>
              <span className="block text-[clamp(3.5rem,min(10vw,14svh),8.5rem)] text-ember-400">VERSE</span>
            </h1>
            <p className="mt-5 max-w-md text-base text-white/85">{t.hero.subtitle}</p>

            {/* Dòng tít trên bìa: 3 con số xếp ngang để vừa một màn hình */}
            <ul className="mt-6 hidden max-w-lg grid-cols-3 gap-4 border-y border-white/15 py-3 sm:grid">
              <li>
                <Suspense fallback={<CoverNumber value="…" />}>
                  <SpeciesTotal />
                </Suspense>
                <p className="mt-1 text-xs leading-snug text-white/75">{t.cover.speciesLine}</p>
              </li>
              {t.cover.lines.map((l) => (
                <li key={l.text}>
                  <CoverNumber value={l.value} />
                  <p className="mt-1 text-xs leading-snug text-white/75">{l.text}</p>
                </li>
              ))}
            </ul>

            <div className="mt-6 flex flex-wrap gap-3">
              <Link
                href={`/${locale}/species`}
                className="rounded-full bg-ember-500 px-6 py-3 font-medium text-white shadow-lg shadow-ember-500/25 transition hover:bg-ember-600"
              >
                {t.hero.cta} →
              </Link>
              <Link
                href={`/${locale}/map`}
                className="rounded-full border border-white/40 px-6 py-3 font-medium text-white backdrop-blur-sm transition hover:bg-white/10"
              >
                {t.hero.ctaMap}
              </Link>
            </div>
          </div>

          {/* Chú thích ảnh bìa, góc dưới bên phải */}
          <div className="absolute bottom-6 right-6 text-right">
            <p className="text-[11px] font-semibold uppercase tracking-[0.3em] text-ember-400">{t.cover.kicker}</p>
            <p className="mt-1 font-display text-xl font-semibold">
              {t.cover.title} · <span className="italic text-leaf-200">{t.cover.sci}</span>
            </p>
            <PlateCredit plate={COVER_PLATE} className="text-white/60 hover:text-white" />
          </div>
        </div>
      </section>

      {/* ================= MỤC LỤC ================= */}
      <section className="bg-paper">
        <div className="mx-auto max-w-7xl px-6 py-16">
          <SectionHeading title={t.toc.title} aside={t.cover.issue} />
          <ol className="grid gap-px overflow-hidden rounded-sm bg-forest-900/10 sm:grid-cols-2 lg:grid-cols-4">
            {t.toc.items.map((item, i) => {
              const body = (
                <>
                  <span className="font-display text-6xl font-semibold text-ember-500">{String(i + 1).padStart(2, "0")}</span>
                  <h3 className="mt-4 font-display text-2xl font-semibold text-forest-900">{item.title}</h3>
                  <p className="mt-2 text-sm text-forest-700">{item.text}</p>
                  <span className="mt-4 inline-block text-xs font-semibold uppercase tracking-wider text-forest-500">
                    {item.href ? "→" : t.nav.soon}
                  </span>
                </>
              );
              return (
                <li key={item.title} className="bg-paper">
                  {item.href ? (
                    <Link href={`/${locale}${item.href}`} className="block h-full p-6 transition hover:bg-white">
                      {body}
                    </Link>
                  ) : (
                    <div className="h-full p-6 opacity-60">{body}</div>
                  )}
                </li>
              );
            })}
          </ol>
        </div>
      </section>

      {/* ================= BÀI CHÂN DUNG LOÀI ================= */}
      <section className="bg-forest-900 text-white">
        <Suspense fallback={<div className="h-[600px]" />}>
          <FeatureStory />
        </Suspense>
      </section>

      {/* ================= LOÀI NỔI BẬT ================= */}
      {/* Không có lề dưới: gò đất ở chân cây nối thẳng vào khu bản đồ (cùng màu paper-dark) */}
      <section className="overflow-hidden">
        <div className="mx-auto max-w-7xl px-6 pt-20">
          <SectionHeading
            title={t.home.featuredTitle}
            aside={
              <Link href={`/${locale}/species`} className="text-ember-600 hover:underline">
                {t.home.featuredLink} →
              </Link>
            }
          />
          <Suspense fallback={<div className="h-96 animate-pulse rounded-2xl bg-forest-100" />}>
            <Featured />
          </Suspense>
        </div>
      </section>

      {/* ================= BẢN ĐỒ ================= */}
      <section className="bg-paper-dark">
        <div className="mx-auto grid max-w-7xl items-center gap-10 px-6 py-16 lg:grid-cols-12">
          <div className="lg:col-span-4">
            <p className="text-[11px] font-semibold uppercase tracking-[0.3em] text-ember-600">02</p>
            <h2 className="mt-2 font-display text-4xl font-semibold text-forest-900">{t.home.mapTitle}</h2>
            <p className="mt-3 text-forest-700">{t.home.mapText}</p>
            <Link
              href={`/${locale}/map`}
              className="mt-6 inline-block rounded-full bg-forest-800 px-6 py-3 font-medium text-white hover:bg-forest-700"
            >
              {t.home.mapCta} →
            </Link>
          </div>
          <div className="lg:col-span-8">
            <Suspense fallback={<div className="h-[380px] rounded-2xl bg-forest-100" />}>
              <FeatureMap />
            </Suspense>
          </div>
        </div>
      </section>

    </main>
  );
}

// ---------- Các mảnh nhỏ ----------

function CoverNumber({ value }: { value: string }) {
  return <span className="block font-display text-4xl font-semibold leading-none text-ember-400">{value}</span>;
}

async function SpeciesTotal() {
  const [{ locale }, result] = await Promise.all([getDictionary(), getSpeciesStats()]);
  // Số lớn viết gọn cho vừa ô: 2.327.572 -> "2,3 Tr" (vi) / "2.3M" (en)
  const compact = new Intl.NumberFormat(locale === "vi" ? "vi-VN" : "en-US", {
    notation: "compact",
    maximumFractionDigits: 1,
  });
  return <CoverNumber value={result.ok ? compact.format(result.data.total) : "—"} />;
}

function SectionHeading({ title, aside }: { title: string; aside?: React.ReactNode }) {
  return (
    <div className="mb-8 flex items-end justify-between gap-4 border-b-2 border-forest-900 pb-3">
      <h2 className="font-display text-3xl font-semibold text-forest-900 sm:text-4xl">{title}</h2>
      {aside && <div className="shrink-0 text-sm font-medium text-forest-600">{aside}</div>}
    </div>
  );
}

// Bài "chân dung loài": ảnh chú thích + đoạn trích mô tả có chữ cái đầu lớn (drop cap)
async function FeatureStory() {
  const [{ locale, t }, result] = await Promise.all([getDictionary(), getSpecies(FEATURE_SLUG)]);
  const plate = PLATES[FEATURE_SLUG];
  if (!result.ok || !plate) return null;
  const s = result.data;
  const text = (locale === "vi" ? s.description_vi : s.description_en) ?? s.description_vi ?? s.description_en ?? "";
  const excerpt = text.length > 520 ? `${text.slice(0, text.lastIndexOf(" ", 520))}…` : text;

  return (
    <div className="mx-auto grid max-w-7xl gap-10 px-6 py-20 lg:grid-cols-12">
      <div className="lg:col-span-7">
        {/* Ảnh không chú thích: chú thích chi tiết nằm ở trang chi tiết loài */}
        <div className="relative overflow-hidden rounded-sm" style={{ aspectRatio: `${plate.image.width} / ${plate.image.height}` }}>
          <Image src={plate.image.src} alt={displayName(s, locale)} fill sizes="(min-width: 1024px) 58vw, 100vw" className="object-cover" />
        </div>
        <div className="mt-2">
          <PlateCredit plate={plate} />
        </div>
      </div>
      <article className="lg:col-span-5">
        <p className="text-[11px] font-semibold uppercase tracking-[0.3em] text-ember-400">{t.feature.kicker}</p>
        <h2 className="mt-3 font-display text-5xl font-semibold leading-tight">{displayName(s, locale)}</h2>
        <p className="mt-1 text-lg italic text-leaf-200">{s.scientific_name}</p>
        <div className="mt-4">
          <ConservationBadge
            code={s.conservation_status}
            label={s.conservation_status ? t.iucn[s.conservation_status] : undefined}
          />
        </div>
        <p className="mt-6 text-forest-100 first-letter:float-left first-letter:mr-2 first-letter:font-display first-letter:text-6xl first-letter:font-semibold first-letter:leading-[0.8] first-letter:text-ember-400">
          {excerpt}
        </p>
        <p className="mt-3 text-xs text-forest-300">{t.feature.source}</p>
        <Link
          href={`/${locale}/species/${s.slug}`}
          className="mt-6 inline-block border-b border-ember-400 pb-0.5 font-medium text-ember-400 hover:text-ember-300"
        >
          {t.feature.readMore} →
        </Link>
      </article>
    </div>
  );
}

async function Featured() {
  // Hỏi thẳng 6 loài của cây (danh sách mặc định xếp theo vần nên có thể không chứa chúng),
  // kèm một danh sách dự phòng để lấp chỗ nếu loài nào chưa có trong database
  const [{ locale, t }, result, spare] = await Promise.all([
    getDictionary(),
    listSpecies({ slugs: TREE_ORDER, limit: TREE_ORDER.length }),
    listSpecies({ limit: 48 }),
  ]);
  if (!result.ok) return <p className="text-ember-600">{result.error}</p>;
  // Cây ở giữa, 6 loài xếp xen kẽ trái - phải từ ngọn xuống gốc (xem featured-tree-showcase.tsx)
  return (
    <FeaturedTreeShowcase
      items={[...result.data.items, ...(spare.ok ? spare.data.items : [])]}
      locale={locale}
      groups={t.groups}
      iucn={t.iucn}
      noImageLabel={t.explore.noImage}
    />
  );
}

async function FeatureMap() {
  const [{ locale, t }, result] = await Promise.all([getDictionary(), getSpecies(FEATURE_SLUG)]);
  if (!result.ok || !result.data.gbif_taxon_key) return null;
  return <SpeciesMapLoader gbifTaxonKey={result.data.gbif_taxon_key} height="380px" locale={locale} labels={{ natural: t.map.baseNatural, dark: t.map.baseDark, observations: t.map.hexObservations }} />;
}
