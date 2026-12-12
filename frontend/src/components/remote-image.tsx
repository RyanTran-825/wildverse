"use client";

// Ảnh loài từ iNaturalist và Wikimedia Commons đã có sẵn nhiều cỡ.
// Thay vì để server Next tải ảnh gốc về rồi tự thu nhỏ (chậm 1,5–3,5 giây cho mỗi ảnh lần đầu),
// trình duyệt lấy thẳng cỡ vừa đủ từ nguồn. Ảnh từ nơi khác vẫn đi qua bộ tối ưu của Next.
import Image, { type ImageLoaderProps, type ImageProps } from "next/image";

const INAT_PHOTO = /^(https:\/\/[^/]*(?:inaturalist|static\.inaturalist)[^/]*\/photos\/\d+\/)(?:square|thumb|small|medium|large|original)(\.[a-z]+)(\?.*)?$/i;

const INAT_SIZES: [number, string][] = [
  [240, "small"],
  [500, "medium"],
  [1024, "large"],
];

// Commons: .../thumb/a/ab/Ten.jpg/500px-Ten.jpg (máy chủ upload. hoặc thumb.wikimedia.org,
// có thể kèm ?utm_...), chỉ tạo sẵn ở các cỡ chuẩn
const COMMONS_THUMB = /^(https:\/\/(?:upload|thumb)\.wikimedia\.org\/.+\/thumb\/.+\/)\d+px-([^/?]+)(?:\?.*)?$/;
const COMMONS_ORIGINAL = /^https:\/\/(?:upload|thumb)\.wikimedia\.org\//;
const COMMONS_SIZES = [250, 330, 500, 960, 1280, 1920];
// Hình bóng PhyloPic: file PNG nhỏ, dùng nguyên
const PHYLOPIC = /^https:\/\/images\.phylopic\.org\//;

function sourceLoader({ src, width }: ImageLoaderProps) {
  const inat = src.match(INAT_PHOTO);
  if (inat) {
    const size = INAT_SIZES.find(([max]) => width <= max)?.[1] ?? "original";
    return `${inat[1]}${size}${inat[2]}${inat[3] ?? ""}`;
  }
  const thumb = src.match(COMMONS_THUMB);
  if (thumb) {
    const px = COMMONS_SIZES.find((s) => width <= s) ?? COMMONS_SIZES[COMMONS_SIZES.length - 1];
    return `${thumb[1]}${px}px-${thumb[2]}`;
  }
  return src.split("?")[0]; // ảnh gốc Commons nhỏ (không có bản thu nhỏ): dùng nguyên
}

export function RemoteImage({ alt, ...props }: ImageProps) {
  const src = typeof props.src === "string" ? props.src : "";
  const direct = INAT_PHOTO.test(src) || COMMONS_ORIGINAL.test(src) || PHYLOPIC.test(src);
  return direct ? <Image alt={alt} loader={sourceLoader} {...props} /> : <Image alt={alt} {...props} />;
}
