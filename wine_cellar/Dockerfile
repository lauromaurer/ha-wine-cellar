# https://contributors.home-assistant.io/apps/guides/dockerfile/
ARG BUILD_FROM=ghcr.io/home-assistant/base-python:3.14-alpine3.24

# --- Stage 1: build the Svelte frontend to static files -----------------------
# Runs on the build machine's own architecture: the output is plain HTML/JS/CSS.
FROM --platform=$BUILDPLATFORM node:24-alpine AS frontend
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# --- Stage 2: the app image Home Assistant runs --------------------------------
FROM ${BUILD_FROM}
ARG BUILD_VERSION=dev

WORKDIR /opt/wine_cellar/backend
# Exact, hash-checked dependency versions exported from uv.lock.
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir --require-hashes -r requirements.txt
COPY backend/app ./app
COPY --from=frontend /src/dist /opt/wine_cellar/static
COPY CHANGELOG.md /opt/wine_cellar/CHANGELOG.md
COPY rootfs /

ENV APP_VERSION=${BUILD_VERSION} \
    STATIC_DIR=/opt/wine_cellar/static \
    CHANGELOG_FILE=/opt/wine_cellar/CHANGELOG.md \
    PYTHONUNBUFFERED=1

LABEL \
    org.opencontainers.image.title="Home Assistant App: Weinkeller / Wine Cellar" \
    org.opencontainers.image.description="Wine cellar inventory with rack view and AI wine pairing" \
    org.opencontainers.image.source="https://github.com/lauromaurer/ha-wine-cellar" \
    org.opencontainers.image.licenses="MIT"
