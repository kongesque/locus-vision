<p align="center">
  <picture>
    <source srcset="./assets/logo-dark.svg" media="(prefers-color-scheme: dark)">
    <img src="./assets/logo-light.svg" alt="Locus Vision">
  </picture>
</p>

Locus Vision turns your own cameras into sensors. It tells you how many people or vehicles come, how long they stay, and how many are there now. It runs on a Raspberry Pi 5, without the cloud and without an AI chip.

![A live road camera with tracked cars, counts and events](./assets/demo.jpg)

## Features

- **Count:** draw zones and lines on the camera view to count people, vehicles and other objects. An object counts when the center of its box enters the zone or crosses the line.
- **Know now:** see how many are in each zone at the moment.
- **Get told:** an alert when a zone has more objects than you allow, in the app and to a [webhook](docs/WEBHOOK.md).
- **Watch live:** RTSP and USB cameras, with detections, counts and an event feed.
- **Normal or not:** today compared with the same weekday in past weeks.
- **Look back:** peak hours, time spent in a zone, heatmaps and CSV or JSON export.
- **Process recordings:** upload videos and they run in a queue.
- **Monitor:** Prometheus metrics at `/api/metrics`.

## Why Locus Vision

- **A sensor, not a recorder.** It keeps numbers about a place. Live video is never recorded and never leaves your network, and it does not recognize faces.
- **Light by default.** One server, one port and one database file. On a Raspberry Pi 5 it uses about 125 MB of memory when idle and 200 MB with one camera.

If you need recordings, security alerts or Home Assistant, [Frigate](https://frigate.video) is the better choice.

## Quick start

With Docker:

```sh
git clone https://github.com/kongesque/locus-vision.git
cd locus-vision
docker compose up --build -d
```

1. Open <http://localhost:3000>, or port 3000 at the address of your Raspberry Pi, and create the admin account.
2. In **Settings > Models**, download **YOLO26 Small** (10 MB).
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
backend/.venv/bin/python backend/main.py
```

Open <http://localhost:3000>. To start it with the computer, save this as `/etc/systemd/system/locus-vision.service`, with your own user and folder, and run `sudo systemctl enable --now locus-vision`:

```ini
[Unit]
After=network-online.target
Wants=network-online.target

[Service]
User=pi
WorkingDirectory=/home/pi/locus-vision
Environment=MALLOC_ARENA_MAX=2
ExecStart=/home/pi/locus-vision/backend/.venv/bin/python backend/main.py
Restart=always

[Install]
WantedBy=multi-user.target
```

</details>

<details>
<summary>Work on the code</summary>

Install it as above, then run `backend/.venv/bin/pip install -r backend/requirements-dev.txt` for the tests.

```sh
pnpm dev:backend                           # server, reloads on changes
pnpm dev                                   # web app at http://localhost:5173, in a second terminal
pnpm lint && pnpm check && pnpm test       # web app
cd backend && .venv/bin/python -m pytest   # server, also: ruff check, ruff format
```

</details>

All settings are in [.env.example](.env.example). The API docs are at <http://localhost:3000/api/docs>.

## Speed on a Raspberry Pi 5

The app looks only at the parts of a picture where something changed, so a quiet camera needs little. With 1080p cameras and the default model:

| Scene                       | Cameras | Looks per second, each | Processor |
| --------------------------- | ------: | ---------------------: | --------: |
| Quiet, one person at a time |       1 |                      7 |        8% |
| Quiet                       |       4 |                      6 |       42% |
| Normal, a few people        |       1 |                     12 |       27% |
| Normal                      |       4 |                      6 |       85% |
| Busy, 20 to 40 people       |       1 |                     12 |       42% |
| Busy                        |       2 |                      9 |       77% |

All cameras and videos share the processor. For more speed, use the smaller second stream that most cameras have, and lower the FPS setting of a camera. More numbers: [docs/BENCHMARKS.md](docs/BENCHMARKS.md).

## Limits

- This is a beta. Back up `backend/data/` or the Docker volume before you upgrade.
- Models run on the CPU only.
- Only give accounts to people you trust.
- Use it in your own network. To reach it from the internet, use a VPN or an HTTPS proxy that passes on the `Host` header and WebSockets.
- Events and analytics are kept for 90 days.

## More

- [Models](docs/MODELS.md): accuracy, speed, and how to add your own
- [Changelog](CHANGELOG.md)
- [Issues](https://github.com/kongesque/locus-vision/issues): known problems, bug reports and ideas

Built with SvelteKit, FastAPI, ONNX Runtime, ByteTrack and SQLite.

## License

The code is [MIT](LICENSE). The YOLO model files come from Ultralytics and use [AGPL-3.0](https://www.ultralytics.com/license). Check that license before you use them in a product or service.
