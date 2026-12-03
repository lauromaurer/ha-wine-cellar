# Weinkeller / Wine Cellar for Home Assistant

A Home Assistant app (formerly "add-on") to manage a home wine cellar:
inventory, a 2D view of the real racks, and AI wine pairing from your own bottles.

> Status: **0.6.0 beta**. Cellar list, capture and quick capture with AI label reading and wine profiles, AI settings, cellar view with racks and boxes, open and drunk bottles, filters and statistics, AI wine pairing, ratings and cellar value, backup/restore and Excel export.

## Install

1. In Home Assistant go to **Settings → Apps → App store → ⋮ → Repositories**.
2. Add `https://github.com/lauromaurer/ha-wine-cellar`.
3. Install **Weinkeller / Wine Cellar**, start it, and open it from the sidebar.

## Development

| Part | Stack | Run locally |
| --- | --- | --- |
| Backend | Python 3.14, FastAPI | `cd wine_cellar/backend && uv run uvicorn app.server:app --port 8099` |
| Frontend | Svelte 5, Vite | `cd wine_cellar/frontend && npm install && npm run dev` |

Tests: `uv run pytest` and `uv run mypy` in `backend/`, `npm run check` in `frontend/`.
After changing backend dependencies, refresh the pinned list used by the image:
`uv export --no-dev --no-emit-project --format requirements-txt > requirements.txt`.

Images are built by GitHub Actions on every push to `main` and published to
`ghcr.io/lauromaurer/wine-cellar`. Bump `version` in `wine_cellar/config.yaml` to release.

## License

[MIT](LICENSE)
