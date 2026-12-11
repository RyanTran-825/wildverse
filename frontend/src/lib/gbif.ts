// Số quan sát (occurrence) của một loài trên GBIF: toàn cầu và tại Việt Nam.
// Gọi thẳng API công khai của GBIF từ server Next.js.

export type OccurrenceCounts = { global: number; vietnam: number };

async function count(params: Record<string, string>): Promise<number | null> {
  try {
    const query = new URLSearchParams({ ...params, limit: "0" });
    const res = await fetch(`https://api.gbif.org/v1/occurrence/search?${query}`, {
      signal: AbortSignal.timeout(6000),
    });
    if (!res.ok) return null;
    return ((await res.json()) as { count: number }).count;
  } catch {
    return null;
  }
}

export async function getOccurrenceCounts(taxonKey: number): Promise<OccurrenceCounts | null> {
  const [global, vietnam] = await Promise.all([
    count({ taxonKey: String(taxonKey) }),
    count({ taxonKey: String(taxonKey), country: "VN" }),
  ]);
  if (global === null || vietnam === null) return null;
  return { global, vietnam };
}
