# Changelog

All notable changes to Locus Vision are documented here.

## 1.0.0 (not out yet)

This version is smaller, faster and more stable, above all on a Raspberry Pi. There is no upgrade from an older version: start with an empty data folder.

### New

- There is a ready-made Docker image, for a Raspberry Pi and other 64-bit computers. The first start downloads the detection model.
- One model in place of nine: YOLO26 Small INT8. It finds more than YOLO11 Nano did, and it is more than twice as fast. The old INT8 files found nothing. There is a file of its own for ARM processors, and the app downloads the right one.
- Cameras and videos have a setting for small or distant objects. It finds more of them, but uses more processing power.
- Cameras need much less of the processor. The app looks only at the parts of a picture where something changed, and less often when everything moves slowly. On a Raspberry Pi 5, a quiet camera needs a quarter of the work and a normal one half. A busy one gains the least. The System page shows how often it looks at each camera.
- Models exported with `dynamic=True` can look at parts of a picture. Models with one fixed size keep working, but save less.
- New cameras use up to 15 FPS, before 10.
- One server on port 3000 for the web app and the API. Before, there were two, and the Raspberry Pi also needed Node. Other devices in your network can use it without setup. Port 8000 is no longer open, so change the address if you use Prometheus.
- One SQLite database for everything. DuckDB and the Parquet archive are gone. Events and analytics are kept for 90 days.
- `python backend/main.py` runs the app without Docker. FFmpeg no longer has to be installed.
- The class list comes from the model, so your own models show the right names.
- Accounts with the role "viewer" can look at everything, but only admins can change cameras, models and videos.
- Sessions last 30 days. Before, a page that stayed open stopped working after 15 minutes.
- Live pictures are faster and more reliable. All cameras play at the same time, where a browser stopped after a few before. A slow network gets fewer pictures instead of late ones, and the page connects again by itself after a power cut.
- See how many objects are in each zone at the moment. It is the large number of a zone, with the total below.
- The app knows when a camera was not watching. The chart in Analytics shows this time with stripes, so that no visits always means that nobody came.
- Analytics compares today and yesterday with the same weekday in past weeks, and says when a day is unusual. It needs three such weeks. It leaves out days when the camera was off, and starts again when you change what it counts.
- With Docker, the hours in Analytics use the time zone of your computer. Before, they were UTC.
- A camera that is off says since when, and what to check. The page keeps its last picture, and a short interruption does not cover it.
- The System page shows the version and how long the app has been running.
- Zones can have a limit. When more objects are inside for 5 seconds, there is an alert in the events, and a message to a webhook if you set one. See `docs/WEBHOOK.md`.
- A new, calmer look. The pictures are as large as the window allows, the counts are next to them, your cameras are in the sidebar, and the settings open on top of the page.
- The browser draws the boxes and names on a live picture, so they are sharp on every screen.
- The app opens on your cameras, with the count of each one. The overview page only repeated other pages and is gone.
- Cameras run all the time. They start with the app and reconnect by themselves. Before, a camera only counted after someone had opened its page.

### Fixed

- Weak detections can keep an existing track. Tracking uses elapsed time and matches objects across gaps between pictures.
- Objects near a boundary trigger fewer repeat visits and crossings. Vehicle labels stay steadier when the model changes its guess.
- Still scenes are checked again so old boxes disappear and zone visits close.
- Zone events were repeated when nothing moved, objects that disappeared never left their zone, and live totals went down again.
- Lines often counted the wrong direction.
- Wrong-way crossings showed up twice in the event feed.
- The event feed of a camera with zones was full of objects outside of them.
- When two objects entered a zone in the same picture, the event feed and its download showed only one.
- A camera that stopped sending without closing the connection was noticed late.
- A camera without a signal still showed how many objects were there "now".
- Zones could be drawn on a video that the browser cannot show, so on nothing.
- Saving events could stop a camera for seconds.
- The log no longer grows with every request and every try to reach a camera, which spares the SD card.
- Large video uploads could fill the memory of a Raspberry Pi.
- Heatmaps were only right for 640×480 cameras.
- Model upload accepted files the app cannot read.
- Tracking failed on fresh installs, because a new `supervision` version removed the tracker. The app now has its own.

### Removed

- Hailo, CoreML (Mac), CUDA, FP16, TFLite and `.pt` support. Hailo never worked. Models now run with ONNX Runtime on the CPU.
- ONVIF discovery, which found cameras but gave no video. USB cameras are still found.
- The result video with boxes, and the heatmap on the live picture. A video shows its counts and one picture with your zones, and you can still download all boxes as JSON. Analytics keeps its heatmap.
- "Still in zone" events. The old zone capacity alerts are replaced by the new limits.
- Small things in the web app: the menu for camera columns, the pause button of the event feed, and the lists of processes and folder sizes on the System page.
- The settings `LOCUS_JWT_SECRET`, `LOCUS_CORS_*` and `ORIGIN`, which are no longer needed.
- The API has changed: sign-in uses a cookie only, live cameras use a WebSocket, videos moved to `/api/videos`, and zones and classes are normal JSON. See `/api/docs`.
- Some Prometheus metrics have new names, see `/api/metrics`.

## 0.1.0-beta.1 - 2026-09-04

First public beta. It is no longer available.

### Highlights

- Real-time camera monitoring with object detection, tracking, zones, lines, heatmaps, and event feeds.
- Batch video analytics with a persistent queue, progress reporting, result playback, and JSON export.
- Dashboard, system telemetry, historical analytics, model management, and first-run administration.
- Docker-based self-hosting for edge devices, including Raspberry Pi and Hailo-8L detection.

### Release hardening

- Require authentication for camera, video, analytics, system, livestream, and model APIs.
- Restore CSRF checks, restrict credentialed CORS, use protocol-aware secure cookies, and make refresh-token revocation effective.
- Generate and persist a unique JWT signing secret when an operator does not provide one.
- Replace the Python 3.12-incompatible TFLite dependency with Google LiteRT.
- Package COCO class labels in clean checkouts and pin the Docker pnpm toolchain.
- Add frontend/backend CI and authentication security regression tests.
