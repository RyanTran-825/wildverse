// Từ điển giao diện. Chỉ chạy trên server: dùng next/root-params để biết ngôn ngữ hiện tại
// (lấy từ đoạn /vi hoặc /en đầu URL), không cần truyền `lang` qua từng component.
import { notFound } from "next/navigation";
import { lang } from "next/root-params";

import { en } from "./en";
import { vi } from "./vi";

export const LOCALES = ["vi", "en"] as const;
export type Locale = (typeof LOCALES)[number];
export const DEFAULT_LOCALE: Locale = "vi";

export type Dictionary = typeof vi;

const dictionaries: Record<Locale, Dictionary> = { vi, en };

export function hasLocale(value: string): value is Locale {
  return (LOCALES as readonly string[]).includes(value);
}

export async function getLocale(): Promise<Locale> {
  const value = await lang();
  if (!hasLocale(value)) notFound();
  return value;
}

export async function getDictionary(): Promise<{ locale: Locale; t: Dictionary }> {
  const locale = await getLocale();
  return { locale, t: dictionaries[locale] };
}
