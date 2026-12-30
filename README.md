![Locus Vision](./banner.png)

# Locus Vision

Count people and track objects from your own cameras with YOLO models. It runs on your own hardware, down to a Raspberry Pi 5, and video never leaves your network.

![A live street camera with tracked cars, zone counts and an activity feed](./assets/demo-2.jpg)

## Features

- **Count:** draw zones and lines on the camera view to count people, vehicles and other objects.
- **Watch live:** RTSP and USB cameras, with detections, heatmaps and an event feed.
- **Look back:** peak hours, time spent in a zone, heatmaps and CSV or JSON export.
- **Process recordings:** upload a video and it runs in a queue.
- **Monitor:** Prometheus metrics at `http://localhost:8000/api/metrics`.

![Drawing zones and crossing lines on a camera view](./assets/demo-1.jpg)

## Quick start

With Docker:

```sh
git clone https://github.com/kongesque/locus-vision.git
cd locus-vision
docker compose up --build -d
```

Tracking needs an older version of one package for now:

```sh
docker compose exec locusvision pip install "supervision<0.31"
docker compose restart
```

1. Open <http://localhost:3000> and create the admin account.
2. Download [yolo11n.onnx](https://github.com/kongesque/locus-vision/releases/download/models-v1/yolo11n.onnx) (10 MB) and drop it into **Upload Model** in **Settings > Models**. Don't use the Download button yet: it gets a smaller INT8 version that finds nothing.
3. Add a camera or upload a video.

<details>
<summary>Run without Docker</summary>

You need Python 3.11 or 3.12, Node 22 or newer, pnpm and FFmpeg.

```sh
git clone https://github.com/kongesque/locus-vision.git
cd locus-vision
pnpm install

cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt "supervision<0.31"
uvicorn main:app
```

In a second terminal, from the project folder:

```sh
pnpm dev:frontend
```

Open <http://localhost:5173>.

</details>

<details>
<summary>Use it from another computer</summary>

If it runs on a Raspberry Pi or a server, open an SSH tunnel and use <http://localhost:3000> as above:

```sh
ssh -L 3000:localhost:3000 -L 8000:localhost:8000 pi@192.168.1.50
```

To watch from other devices without a tunnel, start it with the computer's address and open that address everywhere. Ports 3000 and 8000 must be reachable. Adding cameras and uploading videos only works on `localhost` for now. This makes a new container, so run the `supervision` step again.

```sh
ORIGIN=http://192.168.1.50:3000 docker compose up -d
```

</details>

The API docs are at <http://localhost:8000/api/docs>.

## Speed

YOLO11n at 640×640, model only. Live video is slower, because decoding and tracking also take time.

| Device              | FPS |
| ------------------- | --: |
| Raspberry Pi 5, CPU |   5 |
| Apple M5, CoreML    | 200 |

More models and how to measure: [docs/BENCHMARKS.md](docs/BENCHMARKS.md).

## Limits

- This is a beta. Back up `backend/data/` or the Docker volume before you upgrade.
- Models run on the CPU, or on CoreML on a Mac without Docker. NVIDIA GPUs and the Hailo-8L are not supported yet.
- Only give accounts to people you trust.
- Analytics go back 30 days.

## More

- [Models](docs/MODELS.md): the full list, and how to add your own
- [Changelog](CHANGELOG.md)
- [Issues](https://github.com/kongesque/locus-vision/issues): known problems, bug reports and ideas

Built with SvelteKit, FastAPI, ONNX Runtime, ByteTrack, SQLite and DuckDB.

## License

The code is [MIT](LICENSE). The YOLO11 and YOLOv8 model files come from Ultralytics and use [AGPL-3.0](https://www.ultralytics.com/license). Check that license before you use them in a product or service.
