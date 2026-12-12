"use client";

// Bộ sưu tập ảnh của một loài: lưới kiểu "masonry" giữ đúng tỉ lệ từng ảnh, bấm vào để xem
// ảnh lớn (phím ← → để chuyển, Esc để đóng). Mỗi ảnh luôn ghi tác giả + giấy phép.
import { useCallback, useEffect, useState } from "react";

import type { SpeciesImage } from "@/lib/api";
import { RemoteImage } from "@/components/remote-image";
import { LICENSES, isIllustration } from "@/lib/labels";

type Labels = { close: string; prev: string; next: string; counter: string; illustration: string };

export function PhotoGallery({ images, alt, labels }: { images: SpeciesImage[]; alt: string; labels: Labels }) {
  const [open, setOpen] = useState<number | null>(null);
  const n = images.length;
  const go = useCallback((step: number) => setOpen((i) => (i === null ? i : (i + step + n) % n)), [n]);

  useEffect(() => {
    if (open === null) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(null);
      if (e.key === "ArrowRight") go(1);
      if (e.key === "ArrowLeft") go(-1);
    };
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden"; // không cuộn trang phía sau khi đang xem ảnh lớn
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [open, go]);

  const current = open === null ? null : images[open];

  return (
    <>
      <div className="columns-2 gap-3 md:columns-3 lg:columns-4">
        {images.map((img, i) => (
          <button
            key={img.source_url}
            type="button"
            onClick={() => setOpen(i)}
            className="group mb-3 block w-full break-inside-avoid overflow-hidden rounded-xl bg-forest-100 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-ember-500"
          >
            {isIllustration(img) ? (
              // Hình bóng minh họa: vẽ sáng trên nền xanh, ghi rõ không phải ảnh chụp loài này
              <span className="relative block aspect-square bg-gradient-to-br from-forest-800 to-forest-950">
                <RemoteImage
                  src={img.image_url}
                  alt={alt}
                  fill
                  sizes="(max-width: 768px) 50vw, 25vw"
                  className="object-contain p-8 opacity-80 invert transition duration-500 group-hover:scale-[1.03]"
                />
                <span className="absolute bottom-2 left-3 text-[11px] uppercase tracking-wider text-forest-300">
                  {labels.illustration}
                </span>
              </span>
            ) : (
              <RemoteImage
                src={img.image_url}
                alt={alt}
                width={img.width ?? 800}
                height={img.height ?? 600}
                sizes="(max-width: 768px) 50vw, (max-width: 1024px) 33vw, 25vw"
                className="h-auto w-full transition duration-500 group-hover:scale-[1.03]"
              />
            )}
          </button>
        ))}
      </div>

      {current && open !== null && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={alt}
          className="fixed inset-0 z-[2000] flex flex-col bg-forest-950/95 backdrop-blur-sm"
          onClick={() => setOpen(null)}
        >
          <div className="flex items-center justify-between px-5 py-3 text-sm text-forest-200">
            <span>{labels.counter.replace("{i}", String(open + 1)).replace("{n}", String(n))}</span>
            <button type="button" onClick={() => setOpen(null)} className="rounded-full px-3 py-1 hover:bg-white/10">
              {labels.close} ✕
            </button>
          </div>
          <div className="relative flex-1" onClick={(e) => e.stopPropagation()}>
            <RemoteImage
              key={current.source_url}
              src={current.large_url ?? current.image_url}
              alt={alt}
              fill
              sizes="100vw"
              className={isIllustration(current) ? "object-contain p-[10%] opacity-85 invert" : "object-contain"}
            />
            {n > 1 && (
              <>
                <button
                  type="button"
                  aria-label={labels.prev}
                  onClick={() => go(-1)}
                  className="absolute left-3 top-1/2 -translate-y-1/2 rounded-full bg-black/40 px-4 py-3 text-2xl text-white hover:bg-black/60"
                >
                  ‹
                </button>
                <button
                  type="button"
                  aria-label={labels.next}
                  onClick={() => go(1)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 rounded-full bg-black/40 px-4 py-3 text-2xl text-white hover:bg-black/60"
                >
                  ›
                </button>
              </>
            )}
          </div>
          <div className="px-5 py-3 text-center text-xs text-forest-300" onClick={(e) => e.stopPropagation()}>
            <a href={current.source_url} target="_blank" rel="noreferrer" className="hover:text-white">
              © {current.photographer ?? current.source} · {LICENSES[current.license] ?? current.license} · {current.source} ↗
            </a>
          </div>
        </div>
      )}
    </>
  );
}
