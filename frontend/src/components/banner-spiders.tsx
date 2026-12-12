"use client";

import { useEffect, useRef } from "react";

// Dáng nhện thật nhìn từ trên xuống (đầu hướng lên trục -Y = 0deg):
// 2 chân trước vươn dài về phía trước, 2 chân sau vươn dài về phía sau, bụng thuôn nối sát đầu-ngực.
function SpiderSvg({ className = "h-6 w-6" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 48 48"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {/* Nhóm chân A (chân 1 trái, 2 phải, 3 trái, 4 phải) — bước so le tự nhiên */}
      <g className="spider-legs-a" strokeWidth="1.25">
        {/* Chân 1 trái (dài nhất, vươn về trước) */}
        <path d="M22.2 19.5 L15.5 11.5 L11.5 5.2" />
        {/* Chân 2 phải (vươn chéo trước) */}
        <path d="M26 20.8 L34.5 16.5 L40.5 12.2" />
        {/* Chân 3 trái (ngắn hơn, hơi hướng sau) */}
        <path d="M22 22.8 L14 25.5 L9.5 30.2" />
        {/* Chân 4 phải (dài, vươn hẳn ra sau) */}
        <path d="M25.6 24 L33.5 31.8 L36.8 41.5" />
      </g>

      {/* Nhóm chân B (chân 1 phải, 2 trái, 3 phải, 4 trái) */}
      <g className="spider-legs-b" strokeWidth="1.25">
        {/* Chân 1 phải */}
        <path d="M25.8 19.5 L32.5 11.5 L36.5 5.2" />
        {/* Chân 2 trái */}
        <path d="M22 20.8 L13.5 16.5 L7.5 12.2" />
        {/* Chân 3 phải */}
        <path d="M26 22.8 L34 25.5 L38.5 30.2" />
        {/* Chân 4 trái */}
        <path d="M22.4 24 L14.5 31.8 L11.2 41.5" />
      </g>

      {/* Cặp xúc tu nhỏ phía trước đầu */}
      <path d="M22.8 16.8 L21.5 13.8" strokeWidth="1.05" />
      <path d="M25.2 16.8 L26.5 13.8" strokeWidth="1.05" />

      {/* Đầu-ngực (cephalothorax) nhỏ phía trước */}
      <ellipse cx="24" cy="20.2" rx="2.6" ry="3.4" fill="currentColor" stroke="none" />
      {/* Bụng (abdomen) thuôn tròn phía sau nối liền eo */}
      <ellipse cx="24" cy="28.6" rx="4.1" ry="5.6" fill="currentColor" stroke="none" />
      {/* Chấm vân lưng nhẹ */}
      <ellipse cx="24" cy="27.8" rx="1.3" ry="2.2" fill="#071710" fillOpacity="0.35" stroke="none" />
    </svg>
  );
}

type RoamerConfig = {
  id: string;
  sizeClass: string;
  colorClass: string;
  // Vùng hoạt động theo tỉ lệ (0..1) của banner để nhện bò qua thanh tìm kiếm, các nút và mạng nhện
  zone: { minX: number; maxX: number; minY: number; maxY: number };
  speed: number; // px/s
  hideOnMobile?: boolean;
};

const ROAMERS: RoamerConfig[] = [
  {
    id: "search-walker",
    sizeClass: "h-6 w-6",
    colorClass: "text-leaf-200/75",
    zone: { minX: 0.04, maxX: 0.62, minY: 0.36, maxY: 0.68 },
    speed: 68,
  },
  {
    id: "chips-walker",
    sizeClass: "h-[22px] w-[22px]",
    colorClass: "text-forest-200/75",
    zone: { minX: 0.12, maxX: 0.82, minY: 0.62, maxY: 0.93 },
    speed: 58,
  },
  {
    id: "canopy-walker",
    sizeClass: "h-5 w-5",
    colorClass: "text-forest-300/70",
    zone: { minX: 0.03, maxX: 0.48, minY: 0.08, maxY: 0.42 },
    speed: 50,
    hideOnMobile: true,
  },
  {
    id: "corner-baby",
    sizeClass: "h-4 w-4",
    colorClass: "text-leaf-200/65",
    zone: { minX: 0.56, maxX: 0.94, minY: 0.22, maxY: 0.88 },
    speed: 78,
    hideOnMobile: true,
  },
];

type SpiderState = {
  x: number;
  y: number;
  angle: number; // radians, 0 = pointing right; SVG points up (-PI/2) so render angle = angle + PI/2
  targetX: number;
  targetY: number;
  mode: "walk" | "pause";
  timer: number;
  turnTarget: number;
  walkingClass: boolean;
};

function shortestAngleDiff(from: number, to: number) {
  let diff = ((to - from + Math.PI) % (Math.PI * 2)) - Math.PI;
  if (diff < -Math.PI) diff += Math.PI * 2;
  return diff;
}

function randBetween(min: number, max: number) {
  return min + Math.random() * (max - min);
}

export function BannerSpiders() {
  const containerRef = useRef<HTMLDivElement>(null);
  const spiderEls = useRef<(HTMLDivElement | null)[]>([]);
  const hangerThreadRef = useRef<HTMLDivElement>(null);
  const hangerSpiderRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    const rect = container.getBoundingClientRect();
    let width = rect.width || 1200;
    let height = rect.height || 340;

    // Khởi tạo trạng thái tự nhiên cho từng chú nhện bò
    const states: SpiderState[] = ROAMERS.map((cfg) => {
      const startX = randBetween(cfg.zone.minX, cfg.zone.maxX) * width;
      const startY = randBetween(cfg.zone.minY, cfg.zone.maxY) * height;
      const tx = randBetween(cfg.zone.minX, cfg.zone.maxX) * width;
      const ty = randBetween(cfg.zone.minY, cfg.zone.maxY) * height;
      const initialAngle = Math.atan2(ty - startY, tx - startX);
      return {
        x: startX,
        y: startY,
        angle: initialAngle,
        targetX: tx,
        targetY: ty,
        mode: Math.random() < 0.5 ? "walk" : "pause",
        timer: randBetween(0.4, 1.8),
        turnTarget: initialAngle,
        walkingClass: false,
      };
    });

    // Trạng thái cho chú nhện thả tơ bên phải
    const hanger = {
      len: 42,
      targetLen: 145,
      mode: "move" as "move" | "pause",
      timer: 1.2,
      swayPhase: 0,
      walkingClass: false,
    };

    const onResize = () => {
      const r = container.getBoundingClientRect();
      width = r.width || width;
      height = r.height || height;
    };
    window.addEventListener("resize", onResize, { passive: true });

    let rafId = 0;
    let lastTime = performance.now();

    const tick = (now: number) => {
      const dt = Math.min(0.05, (now - lastTime) / 1000);
      lastTime = now;

      // 1. Cập nhật đàn nhện bò tự nhiên (bò nhanh thành từng đợt -> khựng lại nghe ngóng -> quay đầu -> bò tiếp)
      ROAMERS.forEach((cfg, i) => {
        const el = spiderEls.current[i];
        if (!el) return;
        const s = states[i];

        if (s.mode === "pause") {
          s.timer -= dt;
          // Xoay nhẹ đầu khi đang dừng quan sát
          const diff = shortestAngleDiff(s.angle, s.turnTarget);
          s.angle += diff * Math.min(1, dt * 6);

          if (s.walkingClass) {
            el.classList.remove("spider-walking");
            s.walkingClass = false;
          }

          if (s.timer <= 0) {
            // Chọn điểm đích mới trong vùng hoạt động, tránh chọn quá gần
            let nx = randBetween(cfg.zone.minX, cfg.zone.maxX) * width;
            let ny = randBetween(cfg.zone.minY, cfg.zone.maxY) * height;
            if (Math.hypot(nx - s.x, ny - s.y) < 55) {
              nx = randBetween(cfg.zone.minX, cfg.zone.maxX) * width;
              ny = randBetween(cfg.zone.minY, cfg.zone.maxY) * height;
            }
            s.targetX = nx;
            s.targetY = ny;
            s.mode = "walk";
          }
        } else {
          const dx = s.targetX - s.x;
          const dy = s.targetY - s.y;
          const dist = Math.hypot(dx, dy);

          if (dist < 8) {
            s.mode = "pause";
            s.timer = randBetween(0.7, 2.4);
            // Đôi khi khựng lại và quay đầu nhìn sang hướng khác
            s.turnTarget = s.angle + randBetween(-0.7, 0.7);
          } else {
            const desiredAngle = Math.atan2(dy, dx);
            const angleDiff = shortestAngleDiff(s.angle, desiredAngle);
            // Xoay thân trước khi lao tới — nhện không bao giờ trượt ngang như cua
            s.angle += angleDiff * Math.min(1, dt * 10);

            const alignFactor = Math.max(0.18, Math.cos(Math.min(Math.PI / 2, Math.abs(angleDiff))));
            const decel = Math.min(1, dist / 36);
            const step = cfg.speed * alignFactor * (0.35 + 0.65 * decel) * dt;
            s.x += Math.cos(s.angle) * step;
            s.y += Math.sin(s.angle) * step;

            if (!s.walkingClass) {
              el.classList.add("spider-walking");
              s.walkingClass = true;
            }
          }
        }

        const deg = (s.angle * 180) / Math.PI + 90;
        el.style.transform = `translate3d(${s.x.toFixed(1)}px, ${s.y.toFixed(1)}px, 0) translate(-50%, -50%) rotate(${deg.toFixed(1)}deg)`;
      });

      // 2. Cập nhật chú nhện thả tơ lên xuống bên phải
      const threadEl = hangerThreadRef.current;
      const hangerEl = hangerSpiderRef.current;
      if (threadEl && hangerEl) {
        hanger.swayPhase += dt * 1.15;
        const swayDeg = Math.sin(hanger.swayPhase) * 2.2;

        if (hanger.mode === "pause") {
          hanger.timer -= dt;
          if (hanger.walkingClass) {
            hangerEl.classList.remove("spider-walking");
            hanger.walkingClass = false;
          }
          if (hanger.timer <= 0) {
            hanger.targetLen = hanger.len > 100 ? randBetween(28, 62) : randBetween(115, 170);
            hanger.mode = "move";
          }
        } else {
          const diff = hanger.targetLen - hanger.len;
          if (Math.abs(diff) < 1.5) {
            hanger.mode = "pause";
            hanger.timer = randBetween(1.4, 3.2);
          } else {
            const speed = diff > 0 ? 34 : 26;
            hanger.len += Math.sign(diff) * Math.min(Math.abs(diff), speed * dt);
            if (!hanger.walkingClass) {
              hangerEl.classList.add("spider-walking");
              hanger.walkingClass = true;
            }
          }
        }

        threadEl.style.height = `${hanger.len.toFixed(1)}px`;
        hangerEl.style.transform = `rotate(${(180 + swayDeg).toFixed(1)}deg)`;
      }

      rafId = window.requestAnimationFrame(tick);
    };

    rafId = window.requestAnimationFrame(tick);
    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener("resize", onResize);
    };
  }, []);

  return (
    <div ref={containerRef} aria-hidden="true" className="pointer-events-none absolute inset-0 z-20 overflow-hidden">
      {/* 1. Nhện thả tơ lên xuống phía mạng nhện bên phải */}
      <div className="absolute right-[9%] top-0 hidden flex-col items-center sm:flex md:right-[12%]">
        <div
          ref={hangerThreadRef}
          className="h-[72px] w-px bg-gradient-to-b from-forest-300/15 via-forest-200/45 to-forest-200/65"
        />
        <div ref={hangerSpiderRef} className="-mt-1.5 will-change-transform" style={{ transform: "rotate(180deg)" }}>
          <SpiderSvg className="h-7 w-7 text-forest-200/75 drop-shadow-[0_2px_4px_rgba(0,0,0,0.75)]" />
        </div>
      </div>

      {/* 2–5. Đàn nhện bò tự nhiên qua thanh tìm kiếm, các nút lọc và mạng nhện */}
      {ROAMERS.map((cfg, i) => (
        <div
          key={cfg.id}
          ref={(el) => {
            spiderEls.current[i] = el;
          }}
          className={`absolute left-0 top-0 will-change-transform ${cfg.hideOnMobile ? "hidden sm:block" : ""}`}
          style={{ transform: "translate3d(-40px, -40px, 0)" }}
        >
          <SpiderSvg className={`${cfg.sizeClass} ${cfg.colorClass} drop-shadow-[0_2px_4px_rgba(0,0,0,0.85)]`} />
        </div>
      ))}
    </div>
  );
}
