"""System status for the web app, and the same numbers for Prometheus."""

from fastapi import APIRouter, Depends, Response

from routers.auth import get_current_user
from services.counts import count_name, counted
from services.livestream_manager import livestream_manager
from services.metrics_collector import metrics_collector

router = APIRouter(tags=["system"])


@router.get("/api/system/stats", dependencies=[Depends(get_current_user)])
def get_system_stats():
    return {
        "app": metrics_collector.app(),
        "system": metrics_collector.system(),
        "disk": metrics_collector.disk(),
        "detector": metrics_collector.detector(),
        "cameras": metrics_collector.cameras(),
    }


def _escape(label: str) -> str:
    return label.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


@router.get("/api/metrics")
def prometheus_metrics():
    """Metrics in the Prometheus text format."""
    system, detector = metrics_collector.system(), metrics_collector.detector()
    disk, cameras = metrics_collector.disk(), metrics_collector.cameras()
    lines: list[str] = []

    def add(name: str, kind: str, text: str, *samples: tuple[str, float]) -> None:
        lines.append(f"# HELP locusvision_{name} {text}")
        lines.append(f"# TYPE locusvision_{name} {kind}")
        lines.extend(f"locusvision_{name}{labels} {value}" for labels, value in samples)

    def per_camera(key: str) -> list[tuple[str, float]]:
        return [(f'{{camera="{_escape(c["id"])}"}}', c[key]) for c in cameras]

    inside, visits, crossings = [], [], []
    for stream in livestream_manager.all():
        now, today = stream.counts["now"], stream.counts["today"]
        for zone, direction in counted(stream.zones):
            labels = {"camera": stream.id, "zone": zone["id"], "name": zone["name"]}
            if direction:
                labels["direction"] = direction
            text = "{" + ",".join(f'{k}="{_escape(v)}"' for k, v in labels.items()) + "}"
            count = today[count_name(zone["id"], direction)]
            (crossings if direction else visits).append((text, count))
            if zone["id"] in now and not direction:
                inside.append((text, now[zone["id"]]))

    mb, gb = 1024**2, 1024**3
    add("cpu_usage_percent", "gauge", "CPU use", ("", system["cpu_percent"]))
    add("memory_usage_percent", "gauge", "Memory use", ("", system["memory_percent"]))
    add("memory_used_bytes", "gauge", "Used memory", ("", system["memory_used_mb"] * mb))
    add("memory_total_bytes", "gauge", "Total memory", ("", system["memory_total_mb"] * mb))
    add("disk_usage_percent", "gauge", "Disk use", ("", disk["percent"]))
    add("disk_used_bytes", "gauge", "Used disk space", ("", int(disk["used_gb"] * gb)))
    add("active_cameras", "gauge", "Cameras that are being analysed", ("", len(cameras)))
    add("camera_fps", "gauge", "Analysed frames per second", *per_camera("fps"))
    add("camera_frames_total", "counter", "Analysed frames", *per_camera("total_frames"))
    add("zone_objects", "gauge", "Objects in a zone now", *inside)
    add("zone_visits_total", "counter", "Visits of a zone since midnight", *visits)
    add("line_crossings_total", "counter", "Crossings of a line since midnight", *crossings)
    add(
        "detector_inference_ms",
        "gauge",
        "Detector time per frame in the last minute",
        *((f'{{quantile="0.{p[1:]}"}}', ms) for p, ms in detector["inference_ms"].items()),
    )
    return Response("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")
