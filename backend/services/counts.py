"""What is counted: each visit of an area, and each crossing of a line, in and out apart."""

from collections.abc import Iterator

from services.analytics_engine import WHOLE_PICTURE, FrameResult


def count_name(zone_id: str, direction: str | None) -> str:
    return f"{zone_id}:{direction}" if direction else zone_id


def counted(zones: list[dict]) -> Iterator[tuple[dict, str | None]]:
    """Each area, and each line two times: "in" and "out"."""
    for zone in zones or [WHOLE_PICTURE]:
        for direction in ("in", "out") if zone.get("type") == "line" else (None,):
            yield zone, direction


def no_counts(zones: list[dict]) -> dict[str, int]:
    """A zero for each count: "ID" for areas, "ID:in" and "ID:out" for lines."""
    return {count_name(zone["id"], direction): 0 for zone, direction in counted(zones)}


def add_counts(counts: dict[str, int], result: FrameResult) -> None:
    for e in result.zone_events:
        if e["event_type"] == "enter":
            counts[e["zone_id"]] += 1
    for e in result.line_events:
        counts[count_name(e["line_id"], e["direction"])] += 1
