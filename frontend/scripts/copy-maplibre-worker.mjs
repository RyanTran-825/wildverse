// Chạy tự động sau `npm install` (script "postinstall").
// MapLibre vẽ bản đồ bằng một Web Worker nằm trong file riêng. Khi Next.js đóng gói code,
// đường dẫn tới file đó bị lạc, nên ta chép nó vào public/ (phục vụ tại /maplibre-gl-worker.mjs)
// rồi khai báo bằng setWorkerUrl() trong species-map.tsx.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

const src = path.join(__dirname, "..", "node_modules", "maplibre-gl", "dist", "maplibre-gl-worker.mjs");
const destDir = path.join(__dirname, "..", "public");
fs.mkdirSync(destDir, { recursive: true });
fs.copyFileSync(src, path.join(destDir, "maplibre-gl-worker.mjs"));
console.log("Copied maplibre-gl-worker.mjs -> public/");
