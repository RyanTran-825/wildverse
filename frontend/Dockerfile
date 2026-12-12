# Frontend Next.js cho môi trường production (chạy được trên cả x86 và ARM).

# ---- Bước 1: cài thư viện và build ----
FROM node:22-bookworm-slim AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1

COPY package.json package-lock.json ./
# postinstall chép worker của MapLibre vào public/
COPY scripts ./scripts
RUN npm ci

COPY . .
RUN npm run build

# ---- Bước 2: chỉ giữ những gì cần để chạy ----
# (giữ nguyên node_modules: next start cần đọc next.config.ts)
FROM node:22-bookworm-slim
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000

COPY --from=build /app/package.json ./
COPY --from=build /app/next.config.ts ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/public ./public
COPY --from=build /app/.next ./.next

USER node
EXPOSE 3000
# API_URL (địa chỉ backend, vd. http://backend:8000) đọc lúc chạy, không cần lúc build
CMD ["node_modules/.bin/next", "start", "-H", "0.0.0.0", "-p", "3000"]
