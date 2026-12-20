"""Small SQLite cache for SearXNG responses."""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any


class SearchCache:
    def __init__(self, database_path: str | Path, ttl_seconds: int = 300) -> None:
        self.database_path = str(database_path)
        self.ttl_seconds = max(0, int(ttl_seconds))
        Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS search_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    created_at REAL NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_search_cache_created ON search_cache(created_at)"
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get(self, key: str) -> dict[str, Any] | None:
        if self.ttl_seconds <= 0:
            return None
        with self._connection() as connection:
            row = connection.execute(
                "SELECT payload, created_at FROM search_cache WHERE cache_key = ?", (key,)
            ).fetchone()
            if row is None:
                return None
            if time.time() - float(row["created_at"]) > self.ttl_seconds:
                connection.execute("DELETE FROM search_cache WHERE cache_key = ?", (key,))
                return None
            try:
                value = json.loads(row["payload"])
                return value if isinstance(value, dict) else None
            except json.JSONDecodeError:
                return None

    def put(self, key: str, payload: dict[str, Any]) -> None:
        if self.ttl_seconds <= 0:
            return
        encoded = json.dumps(payload, ensure_ascii=False)
        with self._connection() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO search_cache(cache_key, payload, created_at) VALUES (?, ?, ?)",
                (key, encoded, time.time()),
            )
            connection.execute(
                "DELETE FROM search_cache WHERE created_at < ?", (time.time() - self.ttl_seconds * 4,)
            )
