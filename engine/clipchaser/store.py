"""SQLite storage: streams, clips and tasks as JSON documents."""

import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path

TABLES = ("streams", "clips", "tasks")


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA secure_delete=ON")  # what is deleted is overwritten too
        with self.lock, self.db:
            for t in TABLES:
                self.db.execute(f"CREATE TABLE IF NOT EXISTS {t} "
                                "(id TEXT PRIMARY KEY, stream_id TEXT, created REAL NOT NULL, data TEXT NOT NULL)")
                self.db.execute(f"CREATE INDEX IF NOT EXISTS {t}_stream ON {t} (stream_id, created)")

    @staticmethod
    def _table(name: str) -> str:
        if name not in TABLES:
            raise KeyError(name)
        return name

    def add(self, table: str, doc: dict) -> dict:
        doc = {"id": uuid.uuid4().hex[:12], "created": time.time(), **doc}
        with self.lock, self.db:
            self.db.execute(f"INSERT INTO {self._table(table)} VALUES (?, ?, ?, ?)",
                            (doc["id"], doc.get("stream_id"), doc["created"], json.dumps(doc, ensure_ascii=False)))
        return doc

    def get(self, table: str, id: str) -> dict | None:
        with self.lock:
            row = self.db.execute(f"SELECT data FROM {self._table(table)} WHERE id = ?", (id,)).fetchone()
        return json.loads(row[0]) if row else None

    def update(self, table: str, id: str, **fields) -> dict | None:
        """Merge fields into a document. None when it was deleted in the meantime."""
        with self.lock, self.db:
            doc = self.get(table, id)
            if doc is None:
                return None
            doc.update(fields)
            self.db.execute(f"UPDATE {table} SET data = ? WHERE id = ?", (json.dumps(doc, ensure_ascii=False), id))
        return doc

    def list(self, table: str, stream_id: str | None = None) -> list[dict]:
        query, args = f"SELECT data FROM {self._table(table)}", ()
        if stream_id is not None:
            query, args = query + " WHERE stream_id = ?", (stream_id,)
        with self.lock:
            return [json.loads(r[0]) for r in self.db.execute(query + " ORDER BY created", args)]

    def remove_stream(self, id: str) -> None:
        with self.lock, self.db:
            self.db.execute("DELETE FROM streams WHERE id = ?", (id,))
            self.db.execute("DELETE FROM clips WHERE stream_id = ?", (id,))
            self.db.execute("DELETE FROM tasks WHERE stream_id = ?", (id,))

    def close(self) -> None:
        with self.lock:
            self.db.close()
