# Locus Vision

A sensor for places: it turns your own cameras into data about how a place is used. How many come, how long they stay, how many are there now.

- If it is not a reading about a place, do not build it. No live recording, no faces or identity, no cloud, no accelerators.
- Light by default. Everything has to run well on a Raspberry Pi 5 with several cameras. Prefer less: fewer features, fewer dependencies, less code.
- Exact comes before new. A wrong number is worse than no number.
- Now, on a Pi 5: 125 MB of memory when idle, 200 MB with one camera, 240 KB of JavaScript. Do not go up without a good reason.

## Map

- `src/`: SvelteKit web app, built to static files in `build/`.
- `src/lib/live.svelte.ts`: the browser side of a live camera. The browser draws the boxes.
- `backend/main.py`: one FastAPI server for the API and the web app.
- `backend/services/livestream_manager.py`: one thread per camera: read, detect, count. A second one sends the pictures while somebody watches.
- `backend/services/viewer.py`: the WebSocket to an open page.
- `backend/services/analytics_engine.py`: tracking, zones and lines, for cameras and videos.
- `backend/services/changes.py`: which parts of a picture have to be looked at again.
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

- Work in the camera thread costs FPS on every picture. The model costs the most, so do not run it on parts where nothing changed. Measure on a Pi before and after.
- An SD card wears out: do not write or log for every frame or request.
- Nobody depends on an older version yet: no migrations, no code for old data.
- After a change of `backend/requirements.in`, update the lock file with the command at its top.
- Keep texts in the app and the docs short and plain. Fix the docs in the same change.
