// Tiện ích hiển thị dữ liệu loài theo ngôn ngữ đang chọn.
import type { SpeciesSummary } from "@/lib/api";

export const ENVIRONMENT_KEYS = ["terrestrial", "freshwater", "brackish", "marine"] as const;
export type EnvironmentKey = (typeof ENVIRONMENT_KEYS)[number];
export const SORT_KEYS = ["default", "name", "name_desc", "threat"] as const;
export type SortKey = (typeof SORT_KEYS)[number];

export const GROUP_KEYS = [
  "Mammals",
  "Birds",
  "Reptiles",
  "Amphibians",
  "Fish",
  "Insects",
  "OtherAnimals",
  "Plants",
  "Fungi",
  "Other",
] as const;

export const IUCN_STYLES: Record<string, string> = {
  LC: "bg-leaf-200 text-forest-900",
  NT: "bg-leaf-300 text-forest-950",
  VU: "bg-ember-300 text-forest-950",
  EN: "bg-ember-500 text-white",
  CR: "bg-red-700 text-white",
  EW: "bg-stone-500 text-white",
  EX: "bg-stone-900 text-white",
  DD: "bg-stone-200 text-stone-800",
  NE: "bg-stone-200 text-stone-800",
};

export const LICENSES: Record<string, string> = {
  cc0: "CC0",
  pd: "Public domain",
  "cc-by": "CC BY",
  "cc-by-sa": "CC BY-SA",
  "cc-by-nc": "CC BY-NC",
  "cc-by-nc-sa": "CC BY-NC-SA",
};

// Tên hiển thị: đúng ngôn ngữ đang chọn, thiếu thì lùi về tên khoa học (không trộn hai ngôn ngữ)
export function displayName(
  s: Pick<SpeciesSummary, "common_name_vi" | "common_name_en" | "scientific_name">,
  locale: "vi" | "en",
) {
  const name = locale === "vi" ? s.common_name_vi : s.common_name_en;
  return name ?? s.scientific_name;
}

// Hình bóng minh họa (PhyloPic): hình vẽ của loài hoặc chi/họ gần nhất, không phải ảnh chụp loài.
// Hình màu đen trên nền trong suốt: giao diện vẽ sáng màu trên nền xanh và ghi rõ là hình minh họa.
export function isIllustration(image: { source?: string } | null | undefined) {
  return image?.source === "PhyloPic";
}
