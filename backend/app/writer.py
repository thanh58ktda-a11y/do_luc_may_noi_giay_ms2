"""Luồng ghi DB duy nhất cho 5 máy (FEAT-002).

Các luồng đọc PLC chỉ `put()` vào hàng đợi có giới hạn rồi đi tiếp — KHÔNG BAO GIỜ chờ DB.
Luồng ghi gom lô mỗi giây, INSERT IGNORE (trùng khoá do đồng hồ lùi chỉ bỏ đúng dòng trùng),
lỗi DB thì đổ sang bộ đệm JSONL, có DB lại thì đẩy bộ đệm lên.
"""

from __future__ import annotations

import logging
import queue
import threading
import time

from sqlalchemy import and_, insert, select

from . import db
from .buffer import SpoolBuffer
from .models import Event, samples2, splice_samples, to_db_row

log = logging.getLogger(__name__)

QUEUE_MAX = 20_000  # khoảng 8 phút dữ liệu của 5 máy lúc ghi dày; đầy thì đổ thẳng ra bộ đệm
FLUSH_S = 1.0
CHUNK = 1000  # max_allowed_packet 1 MB: 1 000 dòng × khoảng 300 B SQL là đủ an toàn
RETRY_S = 10.0
REPLAY_EVERY_S = 5.0


class DbWriter:
    def __init__(self, engine, buffer: SpoolBuffer, db_ok: bool):
        self.engine = engine
        self.buffer = buffer
        self.db_ok = db_ok
        self.q: queue.Queue = queue.Queue(maxsize=QUEUE_MAX)
        self.stats = {"written": 0, "buffered": 0, "replayed": 0, "queue_full": 0}
        self.last_error = ""
        self._retry_after = 0.0
        self._last_replay = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------ producers
    def put(self, kind: str, machine: str, row: dict) -> None:
        """kind: s1 (mẫu thường) · s2 (mẫu nối) · ev (sự kiện). Không chặn."""
        try:
            self.q.put_nowait((kind, machine, row))
        except queue.Full:
            self.stats["queue_full"] += 1
            self.buffer.add([(kind, machine, row)])

    # ------------------------------------------------------------ life
    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="db-writer", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=10)
        self._flush(self._drain())  # lô cuối

    @property
    def queue_size(self) -> int:
        return self.q.qsize()

    # ------------------------------------------------------------ loop
    def _drain(self) -> list:
        items = []
        while True:
            try:
                items.append(self.q.get_nowait())
            except queue.Empty:
                return items

    def _run(self) -> None:
        while not self._stop.wait(FLUSH_S):
            try:
                self._flush(self._drain())
                if self.db_ok and self.buffer.pending and time.monotonic() - self._last_replay >= REPLAY_EVERY_S:
                    self._replay()
            except Exception:
                log.exception("Lỗi luồng ghi DB")

    def _usable(self) -> bool:
        if self.db_ok:
            return True
        now = time.monotonic()
        if now < self._retry_after:
            return False
        self.db_ok = db.init_db()
        # Chưa chạy migration thì 60 s mới thử lại (đỡ log lặp), mất kết nối thì 10 s.
        self._retry_after = now + (60.0 if db.schema_error and "migration" in db.schema_error else RETRY_S)
        if self.db_ok:
            log.info("MySQL sẵn sàng – ghi database")
        return self.db_ok

    def _flush(self, items: list) -> None:
        if not items:
            return
        if self._usable():
            try:
                self.write(items)
                self.stats["written"] += len(items)
                self.last_error = ""
                return
            except Exception as exc:
                self.db_ok = False
                self._retry_after = time.monotonic() + RETRY_S
                self.last_error = f"{type(exc).__name__}: {exc}"[:300]
                log.warning("Ghi MySQL lỗi, chuyển %d dòng sang bộ đệm: %s", len(items), self.last_error)
        self.buffer.add(items)
        self.stats["buffered"] += len(items)

    def write(self, items: list, dedupe_events: bool = False) -> None:
        """Ghi một lô trong MỘT giao dịch. Lỗi thì ném ra (người gọi đổ sang bộ đệm).

        dedupe_events: khi đẩy lại bộ đệm, bỏ sự kiện đã có (cùng máy, thời điểm, loại) —
        lần đẩy trước có thể đã ghi được một phần rồi mới lỗi.
        """
        s1 = [to_db_row(m, r) for k, m, r in items if k == "s1"]
        s2 = [to_db_row(m, r) for k, m, r in items if k == "s2"]
        evs = [{"machine": m, "ts": r["ts"], "kind": r["kind"], "note": r.get("note") or ""}
               for k, m, r in items if k == "ev"]
        with self.engine.begin() as conn:
            for table, rows in ((samples2, s1), (splice_samples, s2)):
                for i in range(0, len(rows), CHUNK):
                    conn.execute(insert(table).prefix_with("IGNORE"), rows[i:i + CHUNK])
            if dedupe_events:
                seen, kept = set(), []
                for e in evs:  # trùng trong cùng lô (bộ đệm có thể chứa 1 sự kiện 2 lần) hoặc đã có trong DB
                    key = (e["machine"], e["ts"], e["kind"])
                    if key in seen:
                        continue
                    seen.add(key)
                    if conn.execute(
                        select(Event.id).where(and_(Event.machine == e["machine"], Event.ts == e["ts"],
                                                    Event.kind == e["kind"])).limit(1)
                    ).first() is None:
                        kept.append(e)
                evs = kept
            if evs:
                conn.execute(insert(Event.__table__), evs)

    def _replay(self) -> None:
        self._last_replay = time.monotonic()
        path = self.buffer.take_for_replay()
        if path is None:
            return
        batch, n = [], 0
        try:
            for item in self.buffer.iter_file(path):
                batch.append(item)
                if len(batch) >= CHUNK:
                    self.write(batch, dedupe_events=True)
                    n += len(batch)
                    batch = []
            if batch:
                self.write(batch, dedupe_events=True)
                n += len(batch)
        except Exception as exc:
            # Giữ file replaying, lần sau đẩy lại từ đầu: mẫu INSERT IGNORE, sự kiện lọc trùng.
            self.db_ok = False
            self._retry_after = time.monotonic() + RETRY_S
            self.last_error = f"replay: {type(exc).__name__}: {exc}"[:300]
            log.warning("Đẩy bộ đệm lên DB lỗi sau %d dòng: %s", n, exc)
            return
        self.buffer.done_replay(path, n)
        self.stats["replayed"] += n
        log.info("Đã đẩy %d dòng từ bộ đệm lên DB", n)
