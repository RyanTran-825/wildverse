import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

// Inter có bộ ký tự "vietnamese" => dấu tiếng Việt hiển thị đúng font.
const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin", "vietnamese"],
});

export const metadata: Metadata = {
  title: "WILDVERSE",
  description: "Bách khoa đa dạng sinh học có AI: tra cứu, nhận diện và hỏi đáp về các loài.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="vi" className={`${inter.variable} h-full antialiased`}>
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
