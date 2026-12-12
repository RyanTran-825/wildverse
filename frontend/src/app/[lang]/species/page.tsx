import type { Metadata } from "next";
import Form from "next/form";
import Image from "next/image";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";

import { BannerSpiders } from "@/components/banner-spiders";
import { PageBand } from "@/components/page-band";
import { EnrichmentWatcher } from "@/components/enrichment-watcher";
import { Pagination } from "@/components/pagination";
import { SpeciesCard } from "@/components/species-card";
import { getDictionary } from "@/i18n/dictionaries";
import { listSpecies } from "@/lib/api";
import { ENVIRONMENT_KEYS, GROUP_KEYS, SORT_KEYS } from "@/lib/labels";

export async function generateMetadata(): Promise<Metadata> {
  const { t } = await getDictionary();
  return { title: `${t.explore.title} · WILDVERSE` };
}

type SearchParams = PageProps<"/[lang]/species">["searchParams"];

function first(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

// Các bộ lọc đọc từ URL (?q=&group=&env=&sort=), bỏ giá trị lạ
type Query = { q?: string; group?: string; env?: string; sort?: string };

async function readQuery(searchParams: SearchParams): Promise<Query> {
  const params = await searchParams;
  const env = first(params.env);
  const sort = first(params.sort);
  return {
    q: first(params.q) || undefined,
    group: first(params.group) || undefined,
    env: ENVIRONMENT_KEYS.includes(env as never) ? env : undefined,
    sort: SORT_KEYS.includes(sort as never) && sort !== "default" ? sort : undefined,
  };
}

// Đường dẫn giữ các bộ lọc hiện tại, đổi những gì truyền vào (undefined = bỏ bộ lọc đó)
function buildHref(base: string, current: Query, change: Partial<Query> & { page?: number } = {}) {
  const merged: Record<string, string | undefined> = { ...current, ...change, page: undefined };
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(merged)) if (value) query.set(key, value);
  if (change.page && change.page > 1) query.set("page", String(change.page));
  const s = query.toString();
  return s ? `${base}?${s}` : base;
}

export default async function ExplorePage(props: PageProps<"/[lang]/species">) {
  const { t } = await getDictionary();
  return (
    <main className="flex-1">
      <PageBand
        title={t.explore.title}
        background={
          <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
            {/* Hai ảnh đặt sát nhau vừa khít trái – phải, không zoom to; ảnh phải lật ngang để nối cân đối ở giữa */}
            <div className="flex h-full w-full items-start opacity-20 brightness-75">
              <Image
                src="/images/explore-banner-web.webp"
                alt=""
                width={1024}
                height={589}
                priority
                sizes="50vw"
                className="h-auto w-1/2 shrink-0 select-none"
              />
              <Image
                src="/images/explore-banner-web.webp"
                alt=""
                width={1024}
                height={589}
                priority
                sizes="50vw"
                className="h-auto w-1/2 shrink-0 -scale-x-100 select-none"
              />
            </div>
            <div className="absolute inset-0 bg-gradient-to-b from-forest-950/35 via-transparent to-forest-950/80" />
          </div>
        }
        overlay={<BannerSpiders />}
      >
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
  const [{ locale, t }, current] = await Promise.all([getDictionary(), readQuery(searchParams)]);
  const base = `/${locale}/species`;
  const href = (change: Partial<Query>) => buildHref(base, current, change);

  return (
    <div className="mt-6 space-y-4">
      {/* next/form: gửi form = điều hướng tới ?q=... (không tải lại trang) */}
      <Form action={base} className="flex max-w-2xl gap-2">
        <input
          name="q"
          defaultValue={current.q ?? ""}
          placeholder={t.explore.searchPlaceholder}
          className="w-full rounded-full border border-white/20 bg-white/10 px-5 py-2.5 text-white placeholder:text-forest-300 outline-none backdrop-blur focus:border-leaf-300 focus:bg-white/15"
        />
        {current.group && <input type="hidden" name="group" value={current.group} />}
        {current.env && <input type="hidden" name="env" value={current.env} />}
        {current.sort && <input type="hidden" name="sort" value={current.sort} />}
        <button className="rounded-full bg-ember-500 px-6 py-2.5 font-medium text-white hover:bg-ember-600">
          {t.explore.search}
        </button>
      </Form>

      <nav className="flex flex-wrap gap-2" aria-label={t.explore.title}>
        <FilterChip href={href({ group: undefined })} active={!current.group}>
          {t.explore.all}
        </FilterChip>
        {GROUP_KEYS.map((g) => (
          <FilterChip key={g} href={href({ group: g })} active={current.group === g}>
            {t.groups[g]}
          </FilterChip>
        ))}
      </nav>

      <div className="flex flex-wrap items-center gap-x-8 gap-y-3">
        <nav className="flex flex-wrap items-center gap-2" aria-label={t.explore.environmentLabel}>
          <span className="mr-1 text-xs font-semibold uppercase tracking-wider text-forest-300">{t.explore.environmentLabel}</span>
          <FilterChip href={href({ env: undefined })} active={!current.env} small>
            {t.explore.all}
          </FilterChip>
          {ENVIRONMENT_KEYS.map((e) => (
            <FilterChip key={e} href={href({ env: e })} active={current.env === e} small>
              {t.explore.environments[e]}
            </FilterChip>
          ))}
        </nav>
        <nav className="flex flex-wrap items-center gap-2" aria-label={t.explore.sortLabel}>
          <span className="mr-1 text-xs font-semibold uppercase tracking-wider text-forest-300">{t.explore.sortLabel}</span>
          {SORT_KEYS.map((k) => (
            <FilterChip
              key={k}
              href={href({ sort: k === "default" ? undefined : k })}
              active={(current.sort ?? "default") === k}
              small
            >
              {t.explore.sorts[k]}
            </FilterChip>
          ))}
        </nav>
      </div>
    </div>
  );
}

function FilterChip({
  href,
  active,
  small = false,
  children,
}: {
  href: string;
  active: boolean;
  small?: boolean;
  children: React.ReactNode;
}) {
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={`rounded-full border transition ${small ? "px-3 py-0.5 text-xs" : "px-3.5 py-1 text-sm"} ${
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
  const [{ locale, t }, current, params] = await Promise.all([getDictionary(), readQuery(searchParams), searchParams]);
  const page = Math.min(Math.max(Math.floor(Number(first(params.page))) || 1, 1), MAX_PAGE);
  const result = await listSpecies({ ...current, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE });

  if (!result.ok) {
    return (
      <p className="rounded-xl border border-ember-300 bg-ember-300/10 p-4 text-ember-600">
        {t.explore.loadError}: {result.error}
      </p>
    );
  }
  const { items, total, total_capped } = result.data;
  const base = `/${locale}/species`;
  const lastPage = total_capped ? null : Math.max(1, Math.ceil(total / PAGE_SIZE));
  // Nhập số trang lớn hơn trang cuối: chuyển về trang cuối thay vì hiện trang rỗng
  if (lastPage !== null && page > lastPage) redirect(buildHref(base, current, { page: lastPage }));
  const hasNext = page < MAX_PAGE && (total_capped || page * PAGE_SIZE < total);
  const pagination = (
    <Pagination
      page={page}
      lastPage={lastPage}
      hasNext={hasNext}
      maxPage={MAX_PAGE}
      href={(p) => buildHref(base, current, { page: p })}
      action={base}
      keep={current}
      labels={{
        prev: t.explore.prev,
        next: t.explore.next,
        goToPage: t.explore.goToPage,
        go: t.explore.go,
        pagination: t.explore.pagination,
      }}
    />
  );
  if (items.length === 0) {
    return (
      <>
        <p className="text-forest-700">{t.explore.empty}</p>
        {page > 1 && pagination}
      </>
    );
  }

  // Backend đang lấy ảnh bìa cho các loài "chỉ có tên" chưa có ảnh trên trang này:
  // tự làm mới để ảnh hiện ra ngay khi có, người xem không phải tải lại.
  const prefetching = items.some((s) => s.status === "stub" && !s.primary_image);

  return (
    <>
      <p className="mb-4 text-sm text-forest-600">
        {t.explore.count(total, total_capped)}
        {page > 1 && <> · {t.explore.page(page)}</>}
        {current.sort === "threat" && <> · {t.explore.threatNote}</>}
      </p>
      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
        {items.map((s, i) => (
          <SpeciesCard key={s.slug} species={s} locale={locale} t={t} eager={i < 8} />
        ))}
      </div>
      {prefetching && <EnrichmentWatcher />}
      {pagination}
    </>
  );
}

function GridSkeleton() {
  return (
    <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
      {Array.from({ length: 8 }, (_, i) => (
        <div
          key={i}
          className="aspect-[3/4] animate-pulse rounded-tl-[2.25rem] rounded-tr-md rounded-br-[2.25rem] rounded-bl-md bg-forest-100/80"
        />
      ))}
    </div>
  );
}
