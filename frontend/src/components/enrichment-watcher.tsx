"use client";

// Backend đang làm việc chạy nền cho trang này (lấy nội dung lần đầu, hoặc dịch sang tiếng Việt).
// Component tải lại dữ liệu của trang định kỳ cho tới khi xong: lúc đầu dày (2,5 giây), sau
// thưa dần (5 giây). Quá thời gian chờ thì thôi quay và cho người xem tự tải lại, thay vì
// để vòng quay chạy mãi trong khi trang không còn cập nhật.
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

const FAST_MS = 2500;
const SLOW_MS = 5000;
const FAST_FOR_MS = 30_000;
const DEFAULT_WAIT_MS = 150_000; // 2,5 phút: đủ cho lấy nội dung + dịch bài dài (Gemini miễn phí có lúc phải chờ)

type Props = {
  message?: string; // không truyền: chỉ tự làm mới, không hiện gì (dùng ở trang danh sách)
  stalledMessage?: string;
  retryLabel?: string;
  maxWaitMs?: number;
};

export function EnrichmentWatcher({ message, stalledMessage, retryLabel, maxWaitMs = DEFAULT_WAIT_MS }: Props) {
  const router = useRouter();
  const [round, setRound] = useState(0); // tăng khi người xem bấm "Tải lại": chờ thêm một lượt
  const [stalled, setStalled] = useState(false);

  useEffect(() => {
    const started = Date.now();
    let timer: ReturnType<typeof setTimeout>;
    const tick = () => {
      const elapsed = Date.now() - started;
      if (elapsed >= maxWaitMs) {
        setStalled(true);
        return;
      }
      router.refresh(); // lấy lại Server Component, không tải lại cả trang
      timer = setTimeout(tick, elapsed < FAST_FOR_MS ? FAST_MS : SLOW_MS);
    };
    timer = setTimeout(tick, FAST_MS);
    return () => clearTimeout(timer);
  }, [router, maxWaitMs, round]);

  if (!message) return null;
  if (stalled) {
    return (
      <p role="status" className="flex flex-wrap items-center gap-3 rounded-xl bg-ember-300/20 px-4 py-3 text-sm text-forest-800">
        {stalledMessage ?? message}
        <button
          type="button"
          onClick={() => {
            setStalled(false);
            setRound((r) => r + 1);
            router.refresh();
          }}
          className="rounded-full bg-forest-800 px-3 py-1 text-xs font-semibold text-white hover:bg-forest-700"
        >
          {retryLabel ?? "↻"}
        </button>
      </p>
    );
  }
  return (
    <p role="status" className="flex items-start gap-3 rounded-xl bg-leaf-100 px-4 py-3 text-sm text-forest-800">
      <span className="mt-1 h-3 w-3 shrink-0 animate-spin rounded-full border-2 border-forest-600 border-t-transparent" />
      {message}
    </p>
  );
}
