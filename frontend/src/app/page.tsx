import { Suspense } from "react";

import { BackendStatus, BackendStatusSkeleton } from "@/components/backend-status";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center gap-8 px-6 py-16">
      {/* Phần tĩnh: được prerender sẵn, hiện ngay lập tức */}
      <header>
        <p className="text-sm font-semibold uppercase tracking-widest text-emerald-700">
          Bách khoa đa dạng sinh học
        </p>
        <h1 className="mt-2 text-5xl font-bold tracking-tight text-emerald-950">WILDVERSE</h1>
        <p className="mt-4 text-lg text-stone-600">
          Tra cứu loài, nhận diện động vật qua ảnh và hỏi đáp về thế giới tự nhiên.
        </p>
      </header>

      {/* Phần động: hỏi backend lúc có request. Suspense hiện "khung chờ"
          trong lúc đợi, rồi stream kết quả xuống khi backend trả lời. */}
      <section>
        <h2 className="mb-3 text-sm font-semibold text-stone-700">Trạng thái hệ thống</h2>
        <Suspense fallback={<BackendStatusSkeleton />}>
          <BackendStatus />
        </Suspense>
      </section>
    </main>
  );
}
