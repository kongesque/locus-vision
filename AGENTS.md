# Locus Vision

Counts people and objects on your own cameras, on a Raspberry Pi 5. It is not a video recorder: no recording, no cloud, no accelerators.

Prefer less: fewer features, fewer dependencies, less code. Everything has to run well on a Pi with several cameras.

## Map

- `src/`: SvelteKit web app, built to static files in `build/`.
- `src/lib/live.svelte.ts`: the browser side of a live camera. The browser draws the boxes.
- `backend/main.py`: one FastAPI server for the API and the web app.
- `backend/services/livestream_manager.py`: one thread per camera: read, detect, count.
- `backend/services/viewer.py`: the WebSocket to an open page.
- `backend/services/analytics_engine.py`: tracking, zones and lines, for cameras and videos.
- `backend/services/job_queue.py`: uploaded videos.
- `backend/database.py`: the SQLite tables.

## Commands

```sh
pnpm check && pnpm lint && pnpm test
pnpm exec prettier --write src
cd backend && .venv/bin/python -m pytest
cd backend && ruff check --fix . && ruff format .
```

Run the ones for the part you changed. CI runs all of them, on x64 and ARM.

## Good to know

- Work in the camera thread costs FPS on every picture. Measure on a Pi before and after.
- An SD card wears out: do not write or log for every frame or request.
- After a change of `backend/requirements.in`, update the lock file with the command at its top.
- Keep texts in the app and the docs short and plain. Fix the docs in the same change.
