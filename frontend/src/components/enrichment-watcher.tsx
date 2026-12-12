"use client";

// Trang của loài "stub" (mới có tên): backend đang lấy mô tả và ảnh chạy nền.
// Component này tải lại dữ liệu của trang vài giây một lần cho tới khi có nội dung.
import { useRouter } from "next/navigation";
import { useEffect } from "react";

const INTERVAL_MS = 2500;
const MAX_TRIES = 16; // ~40 giây; nguồn chậm hơn thì người xem tự tải lại trang

// Không truyền message thì chỉ tự làm mới, không hiện gì (dùng ở trang danh sách).
export function EnrichmentWatcher({ message, maxTries = MAX_TRIES }: { message?: string; maxTries?: number }) {
  const router = useRouter();

  useEffect(() => {
    let tries = 0;
    const timer = setInterval(() => {
      tries += 1;
      router.refresh(); // lấy lại Server Component, không tải lại cả trang
      if (tries >= maxTries) clearInterval(timer);
    }, INTERVAL_MS);
    return () => clearInterval(timer);
  }, [router, maxTries]);

  if (!message) return null;
  return (
    <p role="status" className="flex items-start gap-3 rounded-xl bg-leaf-100 px-4 py-3 text-sm text-forest-800">
      <span className="mt-1 h-3 w-3 shrink-0 animate-spin rounded-full border-2 border-forest-600 border-t-transparent" />
      {message}
    </p>
  );
}
