import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { PageBand } from "@/components/page-band";
import { SpeciesMapLoader } from "@/components/species-map-loader";
import { getDictionary } from "@/i18n/dictionaries";
import { listSpecies } from "@/lib/api";
import { getOccurrenceCounts } from "@/lib/gbif";
import { displayName } from "@/lib/labels";

const DEFAULT_SLUG = "pygathrix-nemaeus";

export async function generateMetadata(): Promise<Metadata> {
  const { t } = await getDictionary();
  return { title: `${t.map.title} · WILDVERSE` };
}

export default async function MapPage(props: PageProps<"/[lang]/map">) {
  const { t } = await getDictionary();
  return (
    <main className="flex-1">
      <PageBand title={t.map.title} intro={t.map.intro} />
      <div className="mx-auto max-w-6xl px-6 py-10">
        <Suspense fallback={<div className="h-[600px] animate-pulse rounded-2xl bg-forest-100" />}>
          <MapContent searchParams={props.searchParams} />
        </Suspense>
      </div>
    </main>
  );
}

async function MapContent({ searchParams }: { searchParams: PageProps<"/[lang]/map">["searchParams"] }) {
  const [{ locale, t }, params, result] = await Promise.all([
    getDictionary(),
    searchParams,
    listSpecies({ limit: 100 }),
  ]);
  if (!result.ok) return <p className="text-ember-600">{result.error}</p>;

  // Chỉ các loài đã có nội dung (bảng có hàng triệu loài mới có tên, không liệt kê hết được)
  const species = result.data.items.filter((s) => s.status === "published").sort((a, b) =>
    displayName(a, locale).localeCompare(displayName(b, locale), locale),
  );
  if (species.length === 0) return <p className="text-forest-700">{t.explore.empty}</p>;
  const wanted = typeof params.species === "string" ? params.species : DEFAULT_SLUG;
  const selected = species.find((s) => s.slug === wanted) ?? species[0];

  return (
    <div className="grid gap-6 lg:grid-cols-[280px_1fr]">
      <aside>
        <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-forest-500">{t.map.choose}</p>
        <ul className="max-h-[620px] space-y-0.5 overflow-y-auto rounded-2xl bg-white p-2 shadow-sm ring-1 ring-forest-900/5">
          {species.map((s) => (
            <li key={s.slug}>
              <Link
                href={`/${locale}/map?species=${s.slug}`}
                scroll={false}
                className={`block rounded-lg px-3 py-1.5 text-sm ${
                  s.slug === selected.slug ? "bg-forest-800 text-white" : "text-forest-800 hover:bg-forest-50"
                }`}
              >
                {displayName(s, locale)}
              </Link>
            </li>
          ))}
        </ul>
      </aside>

      <section>
        <div className="mb-4 flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="font-display text-2xl font-semibold text-forest-900">{displayName(selected, locale)}</h2>
            <p className="text-sm italic text-forest-600">{selected.scientific_name}</p>
          </div>
          <Link href={`/${locale}/species/${selected.slug}`} className="text-sm font-medium text-ember-600 hover:underline">
            {t.map.openSpecies} →
          </Link>
        </div>
        <Suspense fallback={<div className="mb-4 h-16" />}>
          <Counts taxonKey={selected.gbif_taxon_key} />
        </Suspense>
        <MapForSpecies taxonKey={selected.gbif_taxon_key} />
        <p className="mt-3 text-xs text-forest-600">{t.map.privacy}</p>
        <p className="text-xs text-forest-500">{t.map.source}</p>
      </section>
    </div>
  );
}

async function MapForSpecies({ taxonKey }: { taxonKey: number | null }) {
  if (!taxonKey) return null;
  const { locale, t } = await getDictionary();
  return <SpeciesMapLoader gbifTaxonKey={taxonKey} height="560px" locale={locale} labels={{ natural: t.map.baseNatural, dark: t.map.baseDark, observations: t.map.hexObservations }} />;
}

async function Counts({ taxonKey }: { taxonKey: number | null }) {
  const { locale, t } = await getDictionary();
  const counts = taxonKey ? await getOccurrenceCounts(taxonKey) : null;
  if (!counts) return null;
  const fmt = new Intl.NumberFormat(locale);
  return (
    <div className="mb-4 grid grid-cols-2 gap-4">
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
