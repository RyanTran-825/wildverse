import { getDictionary } from "@/i18n/dictionaries";
import { getDbHealth } from "@/lib/api";

// Server Component: chạy trên server Next.js, gọi FastAPI, gửi HTML kết quả xuống trình duyệt.
export async function BackendStatus() {
  const [{ t }, result] = await Promise.all([getDictionary(), getDbHealth()]);

  if (!result.ok) {
    return (
      <p className="inline-flex items-center gap-2 text-sm text-ember-600">
        <span className="h-2 w-2 rounded-full bg-ember-500" />
        {t.backend.down} · {result.error}
      </p>
    );
  }
  return (
    <p className="inline-flex flex-wrap items-center gap-2 text-sm text-forest-700">
      <span className="h-2 w-2 rounded-full bg-leaf-500" />
      {t.backend.ok}
      {Object.entries(result.data.extensions).map(([name, version]) => (
        <span key={name} className="rounded bg-forest-100 px-1.5 font-mono text-xs">
          {name} {version}
        </span>
      ))}
    </p>
  );
}
