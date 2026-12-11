// Proxy (Next.js 16, trước đây gọi là middleware): chạy trước mỗi request.
// Việc duy nhất: URL chưa có /vi hoặc /en ở đầu -> chuyển hướng sang ngôn ngữ phù hợp.
//   1. Cookie NEXT_LOCALE (người dùng đã bấm nút VI/EN trước đó)
//   2. Ngôn ngữ trình duyệt (header Accept-Language): bắt đầu bằng "vi" -> vi
//   3. Mặc định: vi
import { type NextRequest, NextResponse } from "next/server";

const LOCALES = ["vi", "en"];
const DEFAULT_LOCALE = "vi";

function pickLocale(request: NextRequest): string {
  const cookie = request.cookies.get("NEXT_LOCALE")?.value;
  if (cookie && LOCALES.includes(cookie)) return cookie;

  const accept = request.headers.get("accept-language") ?? "";
  // "en-US,en;q=0.9,vi;q=0.8" -> ["en", "en", "vi"], lấy ngôn ngữ hỗ trợ xuất hiện đầu tiên
  for (const part of accept.split(",")) {
    const code = part.split(";")[0].trim().slice(0, 2).toLowerCase();
    if (LOCALES.includes(code)) return code;
  }
  return DEFAULT_LOCALE;
}

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const hasLocale = LOCALES.some((l) => pathname === `/${l}` || pathname.startsWith(`/${l}/`));
  if (hasLocale) return;

  request.nextUrl.pathname = `/${pickLocale(request)}${pathname === "/" ? "" : pathname}`;
  return NextResponse.redirect(request.nextUrl);
}

export const config = {
  // Bỏ qua file nội bộ của Next, ảnh tối ưu, và mọi đường dẫn có đuôi file (favicon.ico, .png...)
  matcher: ["/((?!_next/|api/|.*\\..*).*)"],
};
