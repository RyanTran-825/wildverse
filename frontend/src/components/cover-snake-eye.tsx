"use client";

import { useEffect, useRef } from "react";

// Hệ toạ độ ảnh bìa rắn sữa chuẩn 1200 x 857 (Pexels 27815322):
// - Mắt rắn: (559.5, 450.0), đầu nghiêng xuống-trái ~ -52deg so với phương ngang
// - Mép miệng / đầu mõm: (533, 509), lưỡi thè xuống-trái ~ 122deg
const IMG_W = 1200;
const IMG_H = 857;

export function CoverSnakeEye() {
  const hostRef = useRef<HTMLDivElement>(null);
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    const host = hostRef.current;
    const svg = svgRef.current;
    if (!host || !svg) return;

    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      svg.style.opacity = "0";
      return;
    }

    // Khớp chính xác kích thước & vị trí hiển thị của <Image className="object-cover object-[40%_center] lg:object-center" />
    const syncRect = () => {
      const rect = host.getBoundingClientRect();
      const w = rect.width;
      const h = rect.height;
      if (!w || !h) return;

      const scale = Math.max(w / IMG_W, h / IMG_H);
      const renderedW = IMG_W * scale;
      const renderedH = IMG_H * scale;
      const objPosX = window.innerWidth >= 1024 ? 0.5 : 0.4;
      const offsetX = (w - renderedW) * objPosX;
      const offsetY = (h - renderedH) * 0.5;

      svg.style.width = `${renderedW.toFixed(2)}px`;
      svg.style.height = `${renderedH.toFixed(2)}px`;
      svg.style.transform = `translate3d(${offsetX.toFixed(2)}px, ${offsetY.toFixed(2)}px, 0)`;
      svg.style.opacity = "1";
    };

    syncRect();
    window.addEventListener("resize", syncRect, { passive: true });
    return () => window.removeEventListener("resize", syncRect);
  }, []);

  return (
    <div ref={hostRef} aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
      <svg
        ref={svgRef}
        viewBox={`0 0 ${IMG_W} ${IMG_H}`}
        className="absolute left-0 top-0 opacity-0 will-change-transform"
      >
        <defs>
          {/* Khung mắt cắt gọn theo đúng hốc mắt */}
          <clipPath id="cover-snake-eye-clip">
            <circle cx="0" cy="0" r="14.5" />
          </clipPath>
          {/* Vùng trước miệng để lưỡi chỉ hiện khi thè khỏi mõm */}
          <clipPath id="cover-snake-mouth-clip">
            <rect x="0" y="-28" width="84" height="56" />
          </clipPath>
          {/* Làm mềm mép mí mắt nhẹ để ăn vào vảy thật */}
          <filter id="snake-soft-lid" x="-15%" y="-15%" width="130%" height="130%">
            <feGaussianBlur stdDeviation="0.55" />
          </filter>
          {/* Đổ bóng thật cho chiếc lưỡi khi thè ra trước nền tối */}
          <filter id="snake-tongue-shadow" x="-20%" y="-40%" width="150%" height="180%">
            <feDropShadow dx="0.8" dy="1.8" stdDeviation="1.4" floodColor="#000000" floodOpacity="0.65" />
          </filter>
          {/* Sắc độ mí trên trùng tông vảy vàng-ô-liu-đen ngay trên chân mày rắn */}
          <linearGradient id="snake-lid-upper-grad" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#9d8d63" />
            <stop offset="35%" stopColor="#5e553b" />
            <stop offset="80%" stopColor="#262319" />
            <stop offset="100%" stopColor="#0f0e0a" />
          </linearGradient>
          <linearGradient id="snake-lid-lower-grad" x1="0%" y1="100%" x2="0%" y2="0%">
            <stop offset="0%" stopColor="#4f4833" />
            <stop offset="70%" stopColor="#232017" />
            <stop offset="100%" stopColor="#0f0e0a" />
          </linearGradient>
          {/* Lưỡi rắn thuôn nhọn dần: gốc thịt đỏ thẫm -> thân đỏ ruby -> 2 đầu chẻ mảnh sẫm màu */}
          <linearGradient id="snake-tongue-fill" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#4a0910" />
            <stop offset="30%" stopColor="#a81d28" />
            <stop offset="72%" stopColor="#86141e" />
            <stop offset="100%" stopColor="#2b060a" />
          </linearGradient>
        </defs>

        {/* 1. CHỚP MẮT: xoay đúng -52deg song song với sống mày nghiêng của đầu rắn; mí trên khép sâu, mí dưới nhích nhẹ */}
        <g transform="translate(559.5 450) rotate(-52)">
          <g clipPath="url(#cover-snake-eye-clip)" filter="url(#snake-soft-lid)">
            <g className="snake-lid-upper">
              <path
                d="M-18 -18 H18 V4.5 Q0 7.5 -18 4.5 Z"
                fill="url(#snake-lid-upper-grad)"
                stroke="#0c0b08"
                strokeWidth="0.9"
              />
            </g>
            <g className="snake-lid-lower">
              <path
                d="M-18 18 H18 V3.8 Q0 6.8 -18 3.8 Z"
                fill="url(#snake-lid-lower-grad)"
                stroke="#0c0b08"
                strokeWidth="0.75"
              />
            </g>
          </g>
        </g>

        {/* 2. LÈ LƯỠI: hình lưỡi thuôn nhọn thực tế (gốc dày -> thân mảnh -> 2 nhánh chẻ cong vuốt nhọn) */}
        <g transform="translate(533 509) rotate(122)">
          <g clipPath="url(#cover-snake-mouth-clip)">
            <g className="snake-tongue-flick">
              <g className="snake-tongue-slide" filter="url(#snake-tongue-shadow)">
                {/* Hình khối lưỡi thuôn nhọn dần thay vì nét đều */}
                <path
                  d="M-4 -1.9 C8 -1.8 19 -0.6 31 -0.8 C36 -0.9 41 -3.8 46.5 -7.2 C43.5 -3.6 39 -1.1 35 0 C39 1.1 43.5 3.8 46.8 7.0 C41 3.9 36 0.9 31 0.8 C19 0.6 8 1.8 -4 1.9 Z"
                  fill="url(#snake-tongue-fill)"
                />
                {/* Vệt phản chiếu ướt cực mảnh chạy dọc sống lưỡi */}
                <path
                  d="M2 -0.5 C12 -0.7 21 -0.1 30 -0.2"
                  fill="none"
                  stroke="#f5a5aa"
                  strokeOpacity="0.4"
                  strokeWidth="0.55"
                  strokeLinecap="round"
                />
              </g>
            </g>
          </g>
        </g>
      </svg>
    </div>
  );
}
