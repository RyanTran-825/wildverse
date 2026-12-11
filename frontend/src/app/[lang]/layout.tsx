import type { Metadata } from "next";
import { Fraunces, Inter } from "next/font/google";
import { lang } from "next/root-params";

import { Footer } from "@/components/footer";
import { Navbar } from "@/components/navbar";
import { getDictionary, LOCALES } from "@/i18n/dictionaries";

import "../globals.css";

// Cả hai font đều có bộ ký tự tiếng Việt
const inter = Inter({ variable: "--font-inter", subsets: ["latin", "vietnamese"] });
const fraunces = Fraunces({
  variable: "--font-fraunces",
  subsets: ["latin", "vietnamese"],
  axes: ["opsz", "SOFT"],
});

// Cache Components yêu cầu liệt kê sẵn giá trị của root param: /vi và /en
export async function generateStaticParams() {
  return LOCALES.map((l) => ({ lang: l }));
}

export async function generateMetadata(): Promise<Metadata> {
  const { t } = await getDictionary();
  return { title: t.meta.title, description: t.meta.description };
}

export default async function RootLayout({ children }: LayoutProps<"/[lang]">) {
  const { locale, t } = await getDictionary();
  return (
    <html lang={await lang()} className={`${inter.variable} ${fraunces.variable} h-full antialiased`}>
      <body id="top" className="flex min-h-full flex-col">
        <Navbar
          locale={locale}
          labels={{
            home: t.nav.home,
            explore: t.nav.explore,
            map: t.nav.map,
            identify: t.nav.identify,
            assistant: t.nav.assistant,
            soon: t.nav.soon,
            language: t.nav.language,
          }}
        />
        {children}
        <Footer />
      </body>
    </html>
  );
}
