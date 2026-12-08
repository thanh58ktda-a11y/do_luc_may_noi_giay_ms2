"""Bộ đệm JSON dự phòng khi chưa có MySQL.

Ghi `data/buffer.json` (mẫu 1 Hz + burst, và sự kiện), giữ `BUFFER_HOURS` giờ
(mặc định 2 giờ) để kiểm tra dữ liệu trước khi cài database. Ghi đè an toàn
(ghi file tạm rồi đổi tên), nạp lại khi khởi động.
"""

from __future__ import annotations

import json
import logging
import threading
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path

log = logging.getLogger(__name__)


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="milliseconds")


class JsonBuffer:
    def __init__(self, path: Path, hours: float = 2.0, max_samples: int = 100_000):
        self.path = path
        self.hours = hours
        self.max_samples = max_samples
        self.samples: deque[dict] = deque()
        self.events: deque[dict] = deque()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._next_id = 0
        self._load()

    # ------------------------------------------------------------ load/save
    def _load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return
        except Exception as exc:
            log.warning("Không đọc được bộ đệm %s: %s", self.path, exc)
            return
        for row in data.get("samples", []):
            try:
                row["ts"] = datetime.fromisoformat(row["ts"])
            except Exception:
                continue
            self.samples.append(row)
        for ev in data.get("events", []):
            try:
                ev["ts"] = datetime.fromisoformat(ev["ts"])
            except Exception:
                continue
            self.events.append(ev)
            self._next_id = min(self._next_id, int(ev.get("id", 0)))
        with self._lock:
            self._prune_locked()
        log.info("Bộ đệm JSON: nạp %d mẫu, %d sự kiện từ %s", len(self.samples), len(self.events), self.path)

    def _dump_locked(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        payload = {
            "saved_at": _iso(datetime.now()),
            "samples": [{**r, "ts": _iso(r["ts"])} for r in self.samples],
            "events": [{**e, "ts": _iso(e["ts"])} for e in self.events],
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)
        except Exception as exc:
            log.warning("Ghi bộ đệm %s lỗi: %s", self.path, exc)

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="json-buffer", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
        with self._lock:
            self._dump_locked()

    def _run(self) -> None:
        while not self._stop.wait(5.0):
            with self._lock:
                self._dump_locked()

    def _prune_locked(self) -> None:
        cutoff = datetime.now() - timedelta(hours=self.hours)
        while self.samples and self.samples[0]["ts"] < cutoff:
            self.samples.popleft()
        while self.events and self.events[0]["ts"] < cutoff:
            self.events.popleft()
        while len(self.samples) > self.max_samples:
            self.samples.popleft()

    # --------------------------------------------------------------- writes
    def add_samples(self, rows: list[dict]) -> None:
        with self._lock:
            self.samples.extend(rows)
            self._prune_locked()

    def add_event(self, kind: str, ts: datetime, note: str = "") -> dict:
        with self._lock:
            self._next_id -= 1
            event = {"id": self._next_id, "ts": ts, "kind": kind, "note": note}
            self.events.append(event)
            self._prune_locked()
            return event

    # --------------------------------------------------------------- reads
    def samples_window(self, start: datetime, end: datetime) -> list[dict]:
        with self._lock:
            return [r for r in self.samples if start <= r["ts"] <= end]

    def list_events(self, limit: int) -> list[dict]:
        with self._lock:
            return list(self.events)[-limit:][::-1]

    def get_event(self, event_id: int) -> dict | None:
        with self._lock:
            for ev in self.events:
                if ev["id"] == event_id:
                    return ev
            return None

    def count(self) -> int:
        with self._lock:
            return len(self.samples)
