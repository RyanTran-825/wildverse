// Hàm gọi backend FastAPI. Chỉ dùng trong Server Component (đọc API_URL từ server).

const API_URL = process.env.API_URL ?? "http://localhost:8000";

export type DbHealth = {
  status: "ok";
  extensions: Record<string, string>;
};

export type HealthResult =
  | { ok: true; data: DbHealth }
  | { ok: false; error: string };

export async function getDbHealth(): Promise<HealthResult> {
  try {
    // Next.js 16 + Cache Components: fetch KHÔNG được cache mặc định,
    // nên mỗi request đều hỏi backend trạng thái mới nhất.
    const res = await fetch(`${API_URL}/health/db`, {
      signal: AbortSignal.timeout(3000), // đừng treo trang nếu backend im lặng
    });
    if (!res.ok) {
      return { ok: false, error: `Backend trả về mã ${res.status}` };
    }
    return { ok: true, data: (await res.json()) as DbHealth };
  } catch {
    return { ok: false, error: `Không kết nối được tới ${API_URL}` };
  }
}
