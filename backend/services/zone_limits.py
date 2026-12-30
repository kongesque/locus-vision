"""Notices when a zone has too many objects, and tells other programs with a webhook."""

import http.client
import json
import logging
import threading
import time
import urllib.request

from database import get_app_setting

logger = logging.getLogger(__name__)

HOLD_SECONDS = 5  # so that a short mistake of the detector does not send anything
RETRY_SECONDS = (0, 5, 30)
TIMEOUT_SECONDS = 10


class ZoneLimits:
    """Follows the zones of one camera that have `max_objects`."""

    def __init__(self, zones: list[dict]):
        self._zones = [
            z for z in zones if z.get("max_objects") is not None and z.get("type") != "line"
        ]
        self._over: set[str] = set()
        self._changing: dict[str, float] = {}  # zone -> since when

    def check(self, zone_now: dict[str, int], clock: float) -> list[dict]:
        """Returns the zones that went over their limit, or came back, for long enough."""
        changes = []
        for zone in self._zones:
            zone_id, limit = zone["id"], zone["max_objects"]
            count = zone_now.get(zone_id, 0)
            over = count > limit
            if over == (zone_id in self._over):
                self._changing.pop(zone_id, None)
            elif clock - self._changing.setdefault(zone_id, clock) >= HOLD_SECONDS:
                del self._changing[zone_id]
                self._over ^= {zone_id}
                name = zone.get("name") or zone_id
                text = f"{name} has {count}, more than {limit}" if over else f"{name} is at {count}"
                changes.append(
                    {
                        "zone_id": zone_id,
                        "zone": name,
                        "count": count,
                        "limit": limit,
                        "over": over,
                        "text": text,
                    }
                )
        return changes


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would lose the message, and still look like a success."""

    def redirect_request(self, *args):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def post(url: str, message: dict) -> None:
    """Raises OSError if the address does not take the message."""
    request = urllib.request.Request(
        url,
        json.dumps(message).encode(),
        {"Content-Type": "application/json", "User-Agent": "Locus Vision"},
    )
    try:
        _opener.open(request, timeout=TIMEOUT_SECONDS).close()
    except (http.client.HTTPException, ValueError) as e:
        raise OSError(f"Unusable address or answer: {e!r}") from e


def send(message: dict) -> None:
    """Send to the address in the settings, if there is one. Does not wait for it."""
    threading.Thread(target=_deliver, args=(message,), name="webhook", daemon=True).start()


def _deliver(message: dict) -> None:
    error: Exception | None = None
    for wait in RETRY_SECONDS:
        time.sleep(wait)
        url = get_app_setting("webhook_url")
        if not url:
            return
        try:
            post(url, message)
            return
        except OSError as e:
            error = e
    logger.warning("The webhook did not take a message: %s", error)
