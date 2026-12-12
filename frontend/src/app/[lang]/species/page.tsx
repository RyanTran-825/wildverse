import type { Metadata } from "next";
import Form from "next/form";
import Link from "next/link";
import { Suspense } from "react";

import { PageBand } from "@/components/page-band";
import { EnrichmentWatcher } from "@/components/enrichment-watcher";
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

const PAGE_SIZE = 24;
const MAX_PAGE = 400; // backend nhận offset tối đa 100.000

async function Results({ searchParams }: { searchParams: SearchParams }) {
  const [{ locale, t }, params] = await Promise.all([getDictionary(), searchParams]);
  const q = first(params.q);
  const group = first(params.group);
  const page = Math.min(Math.max(Number(first(params.page)) || 1, 1), MAX_PAGE);
  const result = await listSpecies({ q, group, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE });

  if (!result.ok) {
    return (
      <p className="rounded-xl border border-ember-300 bg-ember-300/10 p-4 text-ember-600">
        {t.explore.loadError}: {result.error}
      </p>
    );
  }
  const { items, total, total_capped } = result.data;
  if (items.length === 0) return <p className="text-forest-700">{t.explore.empty}</p>;

  // Giữ từ khóa và nhóm đang lọc khi chuyển trang
  const pageHref = (p: number) => {
    const query = new URLSearchParams();
    if (q) query.set("q", q);
    if (group) query.set("group", group);
    if (p > 1) query.set("page", String(p));
    const s = query.toString();
    return `/${locale}/species${s ? `?${s}` : ""}`;
  };
  const hasNext = page < MAX_PAGE && (total_capped || page * PAGE_SIZE < total);
  // Backend đang lấy ảnh bìa cho các loài "chỉ có tên" chưa có ảnh trên trang này:
  // tự làm mới để ảnh hiện ra ngay khi có, người xem không phải tải lại.
  const prefetching = items.some((s) => s.status === "stub" && !s.primary_image);

  return (
    <>
      <p className="mb-4 text-sm text-forest-600">
        {t.explore.count(total, total_capped)}
        {page > 1 && <> · {t.explore.page(page)}</>}
      </p>
      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
        {items.map((s, i) => (
          <SpeciesCard key={s.slug} species={s} locale={locale} t={t} eager={i < 8} />
        ))}
      </div>
      {prefetching && <EnrichmentWatcher />}
      <nav className="mt-10 flex items-center justify-between border-t border-forest-900/10 pt-6 text-sm font-medium">
        {page > 1 ? (
          <Link href={pageHref(page - 1)} className="text-forest-700 hover:text-ember-600">
            {t.explore.prev}
          </Link>
        ) : (
          <span />
        )}
        <span className="text-forest-500">{t.explore.page(page)}</span>
        {hasNext ? (
          <Link href={pageHref(page + 1)} className="text-forest-700 hover:text-ember-600">
            {t.explore.next}
          </Link>
        ) : (
          <span />
        )}
      </nav>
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
