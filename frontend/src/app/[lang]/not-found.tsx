import Link from "next/link";

import { getDictionary } from "@/i18n/dictionaries";

export default async function NotFound() {
  const { locale, t } = await getDictionary();
  return (
    <main className="flex flex-1 flex-col items-center justify-center bg-forest-950 px-6 pb-20 pt-40 text-center text-white">
      <p className="font-display text-8xl font-semibold text-ember-400">404</p>
      <h1 className="mt-4 font-display text-3xl">{t.notFound.title}</h1>
      <Link href={`/${locale}`} className="mt-8 rounded-full bg-ember-500 px-6 py-3 font-medium hover:bg-ember-600">
        {t.notFound.back}
      </Link>
    </main>
  );
}
