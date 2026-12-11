import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  // Ảnh lấy trực tiếp từ iNaturalist / Pexels (có ghi công từng ảnh)
  images: {
    remotePatterns: [
      { protocol: "https", hostname: "inaturalist-open-data.s3.amazonaws.com", pathname: "/photos/**" },
      { protocol: "https", hostname: "static.inaturalist.org", pathname: "/photos/**" },
      // Ảnh bìa trang chủ (Pexels)
      { protocol: "https", hostname: "images.pexels.com", pathname: "/photos/**" },
    ],
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
