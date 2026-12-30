![Locus Vision](./banner.png)

# Locus Vision

Count people and track objects from your own cameras with YOLO models. It runs on your own hardware, down to a Raspberry Pi 5, and video never leaves your network.

![A live street camera with tracked cars, zone counts and an activity feed](./assets/demo-2.jpg)

## Features

- **Count:** draw zones and lines on the camera view to count people, vehicles and other objects.
- **Watch live:** RTSP and USB cameras, with detections, heatmaps and an event feed.
- **Look back:** peak hours, time spent in a zone, heatmaps and CSV or JSON export.
- **Process recordings:** upload videos and they run in a queue.
- **Monitor:** Prometheus metrics at `/api/metrics`.

![Drawing zones and crossing lines on a camera view](./assets/demo-1.jpg)

## Quick start

With Docker:

```sh
git clone https://github.com/kongesque/locus-vision.git
cd locus-vision
docker compose up --build -d
```

1. Open <http://localhost:3000>, or port 3000 at the address of your Raspberry Pi, and create the admin account.
2. In **Settings > Models**, download **YOLO11 Nano INT8** (3 MB).
3. Add a camera or upload a video.

<details>
<summary>Run without Docker</summary>

You need Linux with Python 3.11, 3.12 or 3.13, and Node 22 or newer with pnpm.

```sh
git clone https://github.com/kongesque/locus-vision.git
cd locus-vision
pnpm install
pnpm build
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
./start.sh
```

Open <http://localhost:3000>. To start it with the computer, save this as `/etc/systemd/system/locus-vision.service`, with your own user and folder, and run `sudo systemctl enable --now locus-vision`:

```ini
[Unit]
After=network-online.target
Wants=network-online.target

[Service]
User=pi
WorkingDirectory=/home/pi/locus-vision
ExecStart=/home/pi/locus-vision/start.sh
Restart=always

[Install]
WantedBy=multi-user.target
```

</details>

<details>
<summary>Work on the code</summary>

Install it as above, then run `pip install -r requirements-dev.txt` for the tests.

```sh
pnpm dev                                   # http://localhost:5173, reloads on changes
pnpm lint && pnpm check && pnpm test       # web app
cd backend && .venv/bin/python -m pytest   # API server, also: ruff check, ruff format
```

</details>

All settings are in [.env.example](.env.example). The API docs are at <http://localhost:3000/api/docs>.

## Speed on a Raspberry Pi 5

One 1080p camera, with detection, tracking and counting:

| Model            | FPS |
| ---------------- | --: |
| YOLO11 Nano INT8 |  10 |
| YOLO11 Nano      |   6 |

It uses about 350 MB of memory. All cameras and videos share the processor. For more speed, use the smaller second stream that most cameras have, and lower the FPS setting of a camera. More numbers: [docs/BENCHMARKS.md](docs/BENCHMARKS.md).

## Limits

- This is a beta. Back up `backend/data/` or the Docker volume before you upgrade.
- Models run on the CPU only.
- Only give accounts to people you trust.
- Use it in your own network. To reach it from the internet, put it behind a VPN or an HTTPS proxy.
- Analytics go back 30 days. Older events are moved to Parquet files in `archives`.

## More

- [Models](docs/MODELS.md): the full list, and how to add your own
- [Changelog](CHANGELOG.md)
- [Issues](https://github.com/kongesque/locus-vision/issues): known problems, bug reports and ideas

Built with SvelteKit, FastAPI, ONNX Runtime, ByteTrack, SQLite and DuckDB.

## License

The code is [MIT](LICENSE). The YOLO11 and YOLOv8 model files come from Ultralytics and use [AGPL-3.0](https://www.ultralytics.com/license). Check that license before you use them in a product or service.
