# The web app is the same for all processors.
FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /app
RUN corepack enable
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY vite.config.ts tsconfig.json ./
COPY src/ src/
COPY static/ static/
RUN pnpm build

FROM python:3.13-slim
LABEL org.opencontainers.image.source=https://github.com/kongesque/locus-vision
WORKDIR /app
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY --from=web /app/build/ build/
COPY backend/ backend/

# Uses about 10% less memory on a Raspberry Pi
ENV MALLOC_ARENA_MAX=2
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD ["python", "-c", "import urllib.request as r; r.urlopen('http://127.0.0.1:3000/api/health')"]
CMD ["python", "backend/main.py"]
