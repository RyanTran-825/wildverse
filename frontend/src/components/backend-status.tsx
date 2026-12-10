import { getDbHealth } from "@/lib/api";

// Server Component bất đồng bộ: chạy trên server Next.js, gọi FastAPI,
// rồi gửi HTML đã render xuống trình duyệt.
export async function BackendStatus() {
  const result = await getDbHealth();

  if (!result.ok) {
    return (
      <div className="rounded-lg border border-red-300 bg-red-50 p-4 text-sm text-red-900">
        <p className="font-semibold">Backend chưa sẵn sàng</p>
        <p className="mt-1">{result.error}</p>
        <p className="mt-2 text-red-700">
          Kiểm tra: <code>docker compose ps</code> và{" "}
          <code>uvicorn app.main:app --reload</code> trong thư mục backend.
        </p>
      </div>
    );
  }

  const extensions = Object.entries(result.data.extensions);

  return (
    <div className="rounded-lg border border-emerald-300 bg-emerald-50 p-4 text-sm text-emerald-950">
      <p className="font-semibold">Backend và database đã kết nối</p>
      <ul className="mt-2 space-y-1">
        {extensions.map(([name, version]) => (
          <li key={name} className="flex justify-between gap-6 font-mono">
            <span>{name}</span>
            <span>{version}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function BackendStatusSkeleton() {
  return (
    <div className="rounded-lg border border-stone-200 bg-stone-50 p-4 text-sm text-stone-500">
      Đang kiểm tra kết nối backend…
    </div>
  );
}
