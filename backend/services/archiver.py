"""Once a day, moves old camera events from DuckDB to Parquet files."""

import logging
import sqlite3
import threading
from datetime import datetime, timedelta

from config import settings
from services.telemetry import TABLES, telemetry

logger = logging.getLogger(__name__)

RETENTION_DAYS = 30
INTERVAL_SECONDS = 24 * 60 * 60


class Archiver:
    def __init__(self, retention_days: int = RETENTION_DAYS, store=telemetry):
        self.retention_days = retention_days
        self.store = store
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="archiver", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.run()
            self._stop.wait(INTERVAL_SECONDS)

    def run(self) -> None:
        now = datetime.now()
        cutoff = now - timedelta(days=self.retention_days)
        for table in TABLES:
            try:
                self._archive(table, cutoff, now)
            except Exception:
                logger.exception("Could not archive %s", table)
        try:
            with sqlite3.connect(settings.database_path) as conn:
                conn.execute(
                    "DELETE FROM livestream_events WHERE timestamp < ?", (cutoff.timestamp(),)
                )
            conn.close()
        except sqlite3.Error:
            logger.exception("Could not remove old activity feed events")

    def _archive(self, table: str, cutoff: datetime, now: datetime) -> None:
        """Write old rows to a new file. Delete them only after the file is checked."""
        old = f"FROM {table} WHERE timestamp < ?"
        count = self.store.query(f"SELECT count(*) {old}", [cutoff])[0][0]
        if not count:
            return

        path = settings.archives_dir / f"{table}_{now:%Y-%m-%d_%H%M%S_%f}.parquet"
        with self.store.cursor() as cursor:
            cursor.execute(f"COPY (SELECT * {old}) TO '{path}' (FORMAT PARQUET)", [cutoff])
            saved = cursor.execute("SELECT count(*) FROM read_parquet(?)", [str(path)]).fetchone()[
                0
            ]
            if saved != count:
                raise RuntimeError(
                    f"{path.name} has {saved} rows instead of {count}, nothing deleted"
                )
            cursor.execute(f"DELETE {old}", [cutoff])
        logger.info("Archived %d rows to %s", count, path.name)


archiver = Archiver()
