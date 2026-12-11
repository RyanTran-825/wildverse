import type { Metadata } from "next";
import Form from "next/form";
import Link from "next/link";
import { Suspense } from "react";

import { PageBand } from "@/components/page-band";
import { SpeciesCard } from "@/components/species-card";
import { getDictionary } from "@/i18n/dictionaries";
import { listSpecies } from "@/lib/api";
import { GROUP_KEYS } from "@/lib/labels";

export async function generateMetadata(): Promise<Metadata> {
  const { t } = await getDictionary();
  return { title: `${t.explore.title} · WILDVERSE` };
}

type SearchParams = PageProps<"/[lang]/species">["searchParams"];

function first(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

export default async function ExplorePage(props: PageProps<"/[lang]/species">) {
  const { t } = await getDictionary();
  return (
    <main className="flex-1">
      <PageBand title={t.explore.title}>
        {/* Phần phụ thuộc URL (?q=&group=): đọc searchParams bên trong Suspense */}
        <Suspense fallback={<div className="mt-6 h-24" />}>
          <Filters searchParams={props.searchParams} />
        </Suspense>
      </PageBand>
      <div className="mx-auto max-w-6xl px-6 py-10">
        <Suspense fallback={<GridSkeleton />}>
          <Results searchParams={props.searchParams} />
        </Suspense>
      </div>
    </main>
  );
}

async function Filters({ searchParams }: { searchParams: SearchParams }) {
  const [{ locale, t }, params] = await Promise.all([getDictionary(), searchParams]);
  const q = first(params.q) ?? "";
  const group = first(params.group);
  const base = `/${locale}/species`;

  // Giữ tham số còn lại khi đổi một bộ lọc
  const href = (next: { group?: string }) => {
    const query = new URLSearchParams();
    if (q) query.set("q", q);
    if (next.group) query.set("group", next.group);
    const s = query.toString();
    return s ? `${base}?${s}` : base;
  };

  return (
    <div className="mt-6 space-y-4">
      {/* next/form: gửi form = điều hướng tới ?q=... (không tải lại trang) */}
      <Form action={base} className="flex max-w-2xl gap-2">
        <input
          name="q"
          defaultValue={q}
          placeholder={t.explore.searchPlaceholder}
          className="w-full rounded-full border border-white/20 bg-white/10 px-5 py-2.5 text-white placeholder:text-forest-300 outline-none backdrop-blur focus:border-leaf-300 focus:bg-white/15"
        />
        {group && <input type="hidden" name="group" value={group} />}
        <button className="rounded-full bg-ember-500 px-6 py-2.5 font-medium text-white hover:bg-ember-600">
          {t.explore.search}
        </button>
      </Form>

      <nav className="flex flex-wrap gap-2" aria-label={t.explore.title}>
        <FilterChip href={href({})} active={!group}>
          {t.explore.all}
        </FilterChip>
        {GROUP_KEYS.map((g) => (
          <FilterChip key={g} href={href({ group: g })} active={group === g}>
            {t.groups[g]}
          </FilterChip>
        ))}
      </nav>
    </div>
  );
}

function FilterChip({ href, active, children }: { href: string; active: boolean; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={`rounded-full border px-3.5 py-1 text-sm transition ${
        active
          ? "border-leaf-300 bg-leaf-300 text-forest-950"
          : "border-white/25 text-forest-100 hover:border-leaf-300 hover:text-white"
      }`}
    >
      {children}
    </Link>
  );
}

async function Results({ searchParams }: { searchParams: SearchParams }) {
  const [{ locale, t }, params] = await Promise.all([getDictionary(), searchParams]);
  const result = await listSpecies({ q: first(params.q), group: first(params.group) });

  if (!result.ok) {
    return (
      <p className="rounded-xl border border-ember-300 bg-ember-300/10 p-4 text-ember-600">
        {t.explore.loadError}: {result.error}
      </p>
    );
  }
  const { items, total } = result.data;
  if (items.length === 0) return <p className="text-forest-700">{t.explore.empty}</p>;
  return (
    <>
      <p className="mb-4 text-sm text-forest-600">{t.explore.count(total)}</p>
      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
        {items.map((s) => (
          <SpeciesCard key={s.slug} species={s} locale={locale} t={t} />
        ))}
      </div>
    </>
  );
}

function GridSkeleton() {
  return (
    <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
      {Array.from({ length: 8 }, (_, i) => (
        <div key={i} className="aspect-[3/4] animate-pulse rounded-2xl bg-forest-100" />
      ))}
    </div>
  );
}
