import { cache } from "react";

// Hàm gọi backend FastAPI. Chỉ dùng trong Server Component (đọc API_URL từ server).

const API_URL = process.env.API_URL ?? "http://localhost:8000";

// ---------- Kiểu dữ liệu: khớp với app/schemas/species.py bên backend ----------

export type SpeciesImage = {
  thumbnail_url: string;
  image_url: string;
  large_url: string | null;
  width: number | null;
  height: number | null;
  attribution: string;
  photographer: string | null;
  license: string;
  source: string; // iNaturalist | Wikimedia Commons
  source_url: string;
};

export type SpeciesSummary = {
  slug: string;
  scientific_name: string;
  common_name_vi: string | null;
  common_name_en: string | null;
  animal_group: string | null;
  kingdom: string | null;
  // stub: mới có tên (Catalogue of Life) | enriched: đã tìm, chưa có mô tả | published
  status: "stub" | "enriched" | "published";
  family: string | null;
  conservation_status: string | null;
  is_cv_supported: boolean;
  gbif_taxon_key: number | null;
  primary_image: SpeciesImage | null;
  environment?: string[] | null; // marine | brackish | freshwater | terrestrial
};

export type SpeciesList = {
  items: SpeciesSummary[];
  total: number;
  total_capped: boolean; // true: có nhiều hơn `total` kết quả (backend chỉ đếm tới một ngưỡng)
  limit: number;
  offset: number;
};

export type SpeciesStats = { total: number; by_group: Record<string, number> };

export type SpeciesDetail = SpeciesSummary & {
  authorship: string | null;
  col_id: string | null;
  taxonomy: {
    kingdom: string | null;
    phylum: string | null;
    class_name: string | null;
    order_name: string | null;
    family: string | null;
    genus: string | null;
  };
  description_vi: string | null;
  description_en: string | null;
  wikipedia_url_vi: string | null;
  wikipedia_url_en: string | null;
  article_vi: { title: string; level: number; text: string }[] | null;
  article_en: { title: string; level: number; text: string }[] | null;
  article_pending: boolean; // backend đang lấy thêm nội dung, trang nên tự làm mới
  // Bản dịch máy sang tiếng Việt (Claude) khi thiếu bài tiếng Việt
  article_vi_ai: { title: string; level: number; text: string }[] | null;
  description_vi_ai: string | null;
  translation_model: string | null;
  translation_pending: boolean;
  inat_taxon_id: number | null;
  wikidata_id: string | null;
  names: { name: string; language: string; is_preferred: boolean; is_synonym: boolean; source: string }[];
  images: SpeciesImage[];
  sources: { field: string; provider: string; url: string; license: string; attribution: string }[];
};

export type DbHealth = {
  status: "ok";
  extensions: Record<string, string>;
};

export type Result<T> = { ok: true; data: T } | { ok: false; error: string; status?: number };

// ---------- Hàm gọi API ----------

async function getJson<T>(path: string): Promise<Result<T>> {
  try {
    // Next.js 16 + Cache Components: fetch KHÔNG được cache mặc định,
    // nên mỗi request đều lấy dữ liệu mới nhất từ backend.
    const res = await fetch(`${API_URL}${path}`, { signal: AbortSignal.timeout(5000) });
    if (!res.ok) {
      return { ok: false, error: `Backend trả về mã ${res.status}`, status: res.status };
    }
    return { ok: true, data: (await res.json()) as T };
  } catch {
    return { ok: false, error: `Không kết nối được tới ${API_URL}` };
  }
}

export function getDbHealth() {
  return getJson<DbHealth>("/health/db");
}

export function listSpecies(params: {
  q?: string;
  group?: string;
  kingdom?: string;
  env?: string;
  sort?: string;
  slugs?: string[];
  limit?: number;
  offset?: number;
}) {
  const query = new URLSearchParams();
  if (params.q) query.set("q", params.q);
  if (params.group) query.set("group", params.group);
  if (params.kingdom) query.set("kingdom", params.kingdom);
  if (params.env) query.set("env", params.env);
  if (params.sort && params.sort !== "default") query.set("sort", params.sort);
  if (params.slugs?.length) query.set("slugs", params.slugs.join(","));
  query.set("limit", String(params.limit ?? 24));
  query.set("offset", String(params.offset ?? 0));
  return getJson<SpeciesList>(`/api/v1/species?${query}`);
}

// lang: ngôn ngữ trang đang xem. Trang tiếng Việt của loài thiếu bài tiếng Việt thì backend dịch.
// cache(): trong cùng một lần dựng trang, tiêu đề trang (generateMetadata) và nội dung gọi
// cùng tham số thì chỉ gọi backend một lần.
export const getSpecies = cache((slug: string, lang?: "vi" | "en") => {
  const query = lang ? `?lang=${lang}` : "";
  return getJson<SpeciesDetail>(`/api/v1/species/${encodeURIComponent(slug)}${query}`);
});

export function getSpeciesStats() {
  return getJson<SpeciesStats>("/api/v1/species/stats");
}
