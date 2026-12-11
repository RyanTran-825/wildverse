"use client";

// Client Component vì cần: theo dõi vị trí cuộn (scroll) và đường dẫn hiện tại.
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

type Labels = {
  home: string;
  explore: string;
  map: string;
  identify: string;
  assistant: string;
  soon: string;
  language: string;
};

type Props = { locale: "vi" | "en"; labels: Labels };

// usePathname() chỉ biết được khi có request thật, nên phần dùng nó phải nằm trong <Suspense>.
// Bản dự phòng (fallback) là cùng navbar nhưng chưa biết trang hiện tại -> chưa tô link nào.
// Nhờ vậy navbar vẫn có sẵn trong HTML tĩnh, không bị nháy.
export function Navbar(props: Props) {
  return (
    <Suspense fallback={<NavbarView {...props} pathname={`/${props.locale}/_`} />}>
      <NavbarWithPath {...props} />
    </Suspense>
  );
}

function NavbarWithPath(props: Props) {
  return <NavbarView {...props} pathname={usePathname()} />;
}

function NavbarView({ locale, labels, pathname }: Props & { pathname: string }) {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // Đổi ngôn ngữ = thay đoạn đầu URL: /vi/species/x -> /en/species/x
  const switchTo = (target: "vi" | "en") => {
    const rest = pathname.replace(/^\/(vi|en)(?=\/|$)/, "");
    return `/${target}${rest}`;
  };

  const links = [
    { href: `/${locale}`, label: labels.home, exact: true },
    { href: `/${locale}/species`, label: labels.explore },
    { href: `/${locale}/map`, label: labels.map },
  ];
  const isActive = (href: string, exact?: boolean) =>
    exact ? pathname === href : pathname === href || pathname.startsWith(`${href}/`);

  return (
    <header
      className={`fixed inset-x-0 top-0 z-[1000] transition-[background-color,backdrop-filter,box-shadow] duration-300 ${
        scrolled || open
          ? "bg-forest-950/70 shadow-lg shadow-black/10 backdrop-blur-md"
          : "bg-transparent"
      }`}
    >
      <nav className="mx-auto flex h-16 max-w-6xl items-center gap-6 px-6 text-white">
        <Link href={`/${locale}`} className="font-display text-xl font-semibold tracking-wide">
          WILD<span className="text-ember-400">VERSE</span>
        </Link>

        <ul className="hidden flex-1 items-center gap-1 md:flex">
          {links.map((l) => (
            <li key={l.href}>
              <Link
                href={l.href}
                className={`rounded-full px-3 py-1.5 text-sm transition ${
                  isActive(l.href, l.exact) ? "bg-white/15 font-medium" : "text-white/80 hover:bg-white/10 hover:text-white"
                }`}
              >
                {l.label}
              </Link>
            </li>
          ))}
          {[labels.identify, labels.assistant].map((label) => (
            <li key={label}>
              <span className="flex cursor-default items-center gap-1.5 rounded-full px-3 py-1.5 text-sm text-white/45">
                {label}
                <span className="rounded-full bg-ember-500/90 px-1.5 text-[10px] font-semibold uppercase text-white">
                  {labels.soon}
                </span>
              </span>
            </li>
          ))}
        </ul>

        {/* Chọn ngôn ngữ: chỉ hiện MỘT ngôn ngữ tại một thời điểm */}
        <div
          className="ml-auto flex items-center rounded-full border border-white/25 p-0.5 text-xs font-semibold"
          role="group"
          aria-label={labels.language}
        >
          {(["vi", "en"] as const).map((l) => (
            <Link
              key={l}
              href={switchTo(l)}
              hrefLang={l}
              // Ghi nhớ lựa chọn để lần sau vào "/" proxy chuyển thẳng tới ngôn ngữ này
              onClick={() => {
                document.cookie = `NEXT_LOCALE=${l}; path=/; max-age=31536000; samesite=lax`;
              }}
              aria-current={l === locale ? "true" : undefined}
              className={`rounded-full px-2.5 py-1 uppercase transition ${
                l === locale ? "bg-ember-500 text-white" : "text-white/75 hover:text-white"
              }`}
            >
              {l}
            </Link>
          ))}
        </div>

        <button
          type="button"
          className="rounded-md p-2 md:hidden"
          aria-label="Menu"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
        >
          <span className="block h-0.5 w-5 bg-white" />
          <span className="mt-1.5 block h-0.5 w-5 bg-white" />
          <span className="mt-1.5 block h-0.5 w-5 bg-white" />
        </button>
      </nav>

      {open && (
        <ul className="space-y-1 px-6 pb-4 text-white md:hidden">
          {links.map((l) => (
            <li key={l.href}>
              <Link href={l.href} onClick={() => setOpen(false)} className="block rounded-lg px-3 py-2 hover:bg-white/10">
                {l.label}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </header>
  );
}
