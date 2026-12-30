FROM node:22-slim AS web
WORKDIR /app
RUN corepack enable
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY svelte.config.js vite.config.ts tsconfig.json ./
COPY src/ src/
COPY static/ static/
RUN pnpm build

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY --from=web /usr/local/bin/node /usr/local/bin/
COPY --from=web /app/build/ build/
COPY package.json server.js start.sh ./
COPY backend/ backend/

EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD ["python", "-c", "import urllib.request as r; r.urlopen('http://127.0.0.1:3000/api/health')"]
CMD ["./start.sh"]
