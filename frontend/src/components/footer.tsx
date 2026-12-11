import Link from "next/link";

import { getDictionary } from "@/i18n/dictionaries";
import { GROUP_KEYS } from "@/lib/labels";

const GITHUB_URL = "https://github.com/RyanTran-825/wildverse";

const DATA_SOURCES = [
  { name: "GBIF", href: "https://www.gbif.org" },
  { name: "iNaturalist", href: "https://www.inaturalist.org" },
  { name: "Wikipedia", href: "https://www.wikipedia.org" },
  { name: "Wikidata", href: "https://www.wikidata.org" },
  { name: "OpenStreetMap", href: "https://www.openstreetmap.org" },
];

export async function Footer() {
  const { locale, t } = await getDictionary();
  const f = t.footer;
  const year = 2026;

  const exploreLinks = [
    { label: t.nav.home, href: `/${locale}` },
    { label: t.nav.explore, href: `/${locale}/species` },
    { label: t.nav.map, href: `/${locale}/map` },
  ];

  return (
    <footer className="mt-auto bg-forest-950 text-forest-200">
      {/* ----- Dải kêu gọi bảo vệ động vật hoang dã ----- */}
      <div className="border-b border-white/10">
        <div className="mx-auto flex max-w-7xl flex-col gap-5 px-6 py-10 md:flex-row md:items-center md:justify-between">
          <div className="max-w-2xl">
            <p className="font-display text-2xl font-semibold text-white">{f.hotlineTitle}</p>
            <p className="mt-1 text-sm text-forest-300">{f.hotlineText}</p>
          </div>
          <a
            href="tel:18001522"
            className="inline-flex shrink-0 items-center gap-2 self-start rounded-full bg-ember-500 px-6 py-3 font-semibold text-white shadow-lg shadow-ember-500/20 transition hover:bg-ember-600 md:self-auto"
          >
            <PhoneIcon />
            {f.hotlineCta}
          </a>
        </div>
      </div>

      {/* ----- Các cột liên kết ----- */}
      <div className="mx-auto grid max-w-7xl gap-10 px-6 py-14 sm:grid-cols-2 lg:grid-cols-12">
        <div className="lg:col-span-4">
          <Link href={`/${locale}`} className="font-display text-2xl font-semibold tracking-wide text-white">
            WILD<span className="text-ember-400">VERSE</span>
          </Link>
          <p className="mt-2 text-sm font-medium text-leaf-300">{f.tagline}</p>
          <p className="mt-4 max-w-sm text-sm leading-relaxed text-forest-300">{f.about}</p>
          <a
            href={GITHUB_URL}
            target="_blank"
            rel="noreferrer"
            aria-label="GitHub"
            className="mt-6 inline-flex h-10 w-10 items-center justify-center rounded-full border border-white/15 text-forest-200 transition hover:border-ember-400 hover:text-white"
          >
            <GitHubIcon />
          </a>
        </div>

        <FooterColumn title={f.explore} className="lg:col-span-2">
          {exploreLinks.map((l) => (
            <FooterLink key={l.href} href={l.href}>
              {l.label}
            </FooterLink>
          ))}
          {[t.nav.identify, t.nav.assistant].map((label) => (
            <li key={label} className="flex items-center gap-2 text-forest-400">
              {label}
              <span className="rounded-full bg-white/10 px-1.5 text-[10px] font-semibold uppercase">{t.nav.soon}</span>
            </li>
          ))}
        </FooterColumn>

        <FooterColumn title={f.groups} className="lg:col-span-2">
          {GROUP_KEYS.map((g) => (
            <FooterLink key={g} href={`/${locale}/species?group=${g}`}>
              {t.groups[g]}
            </FooterLink>
          ))}
        </FooterColumn>

        <FooterColumn title={f.data} className="lg:col-span-2">
          {DATA_SOURCES.map((d) => (
            <FooterLink key={d.name} href={d.href} external>
              {d.name}
            </FooterLink>
          ))}
        </FooterColumn>

        <FooterColumn title={f.project} className="lg:col-span-2">
          <FooterLink href={GITHUB_URL} external>
            {f.sourceCode}
          </FooterLink>
          <FooterLink href={`${GITHUB_URL}/issues`} external>
            {f.reportIssue}
          </FooterLink>
        </FooterColumn>
      </div>

      {/* ----- Chữ thương hiệu cỡ lớn, kiểu trang cuối tạp chí ----- */}
      <div className="pointer-events-none mx-auto max-w-7xl select-none overflow-hidden px-6" aria-hidden>
        <p className="font-display text-[clamp(4rem,17vw,15rem)] font-semibold leading-[0.8] tracking-tight text-transparent [-webkit-text-stroke:1px_rgba(240,131,42,0.35)]">
          WILDVERSE
        </p>
      </div>

      {/* ----- Dòng bản quyền ----- */}
      <div className="border-t border-white/10">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-6 py-6 text-xs text-forest-400 md:flex-row md:items-center md:justify-between">
          <p>
            © {year} WILDVERSE. {f.rights}
          </p>
          <p className="max-w-2xl md:text-center">{f.credits}</p>
          <a href="#top" className="shrink-0 font-medium text-forest-300 hover:text-white">
            {f.backToTop} ↑
          </a>
        </div>
      </div>
    </footer>
  );
}

function FooterColumn({ title, className = "", children }: { title: string; className?: string; children: React.ReactNode }) {
  return (
    <nav className={className} aria-label={title}>
      <p className="text-[11px] font-semibold uppercase tracking-[0.25em] text-ember-400">{title}</p>
      <ul className="mt-4 space-y-2.5 text-sm">{children}</ul>
    </nav>
  );
}

function FooterLink({ href, external = false, children }: { href: string; external?: boolean; children: React.ReactNode }) {
  const className = "transition hover:text-white";
  return (
    <li>
      {external ? (
        <a href={href} target="_blank" rel="noreferrer" className={className}>
          {children} <span className="text-forest-500">↗</span>
        </a>
      ) : (
        <Link href={href} className={className}>
          {children}
        </Link>
      )}
    </li>
  );
}

function PhoneIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden>
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M3 5.5A2.5 2.5 0 0 1 5.5 3h1.6a1 1 0 0 1 .97.76l.9 3.6a1 1 0 0 1-.5 1.12l-1.5.8a11 11 0 0 0 6.75 6.75l.8-1.5a1 1 0 0 1 1.12-.5l3.6.9a1 1 0 0 1 .76.97v1.6A2.5 2.5 0 0 1 18.5 21C10 21 3 14 3 5.5Z"
      />
    </svg>
  );
}

function GitHubIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-5 w-5" fill="currentColor" aria-hidden>
      <path d="M12 .5a11.5 11.5 0 0 0-3.64 22.41c.58.1.79-.25.79-.56v-2c-3.2.7-3.88-1.37-3.88-1.37-.53-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.68 0-1.26.45-2.28 1.19-3.08-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.8 1.19 1.82 1.19 3.08 0 4.41-2.69 5.38-5.25 5.67.41.36.78 1.06.78 2.14v3.17c0 .31.21.67.8.56A11.5 11.5 0 0 0 12 .5Z" />
    </svg>
  );
}
