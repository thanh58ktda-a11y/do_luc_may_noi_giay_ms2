"""Bộ đệm dự phòng khi MySQL lỗi / chưa sẵn sàng (FEAT-002).

- Ghi NỐI TIẾP `data/spool/spool.jsonl` (mỗi dòng một mẫu/sự kiện), không ghi đè cả file
  → không giữ GIL lâu, không làm giật các luồng đọc PLC.
- Có DB lại thì luồng ghi đẩy lên (`take_for_replay` → đọc → INSERT IGNORE → `done_replay`).
  File đang đẩy được đổi tên `spool.replaying.jsonl`, dữ liệu mới vẫn vào `spool.jsonl`.
- Giữ trong RAM các dòng `hours` giờ gần nhất để API vẫn xem được khi mất DB.
- Một lần duy nhất: chuyển `data/buffer.json` (định dạng cũ, 1 máy) sang spool với máy 'SC'.

Mỗi dòng: {"k": "s1"|"s2"|"ev", "m": "<mã máy>", "r": {...}}
  s1 = mẫu thường (samples2), s2 = mẫu dày quanh nối (splice_samples), ev = sự kiện.
"""

from __future__ import annotations

import json
import logging
import threading
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path

log = logging.getLogger(__name__)

LEGACY_MACHINE = "SC"


def _enc(row: dict) -> dict:
    return {k: (v.isoformat(timespec="milliseconds") if isinstance(v, datetime) else v) for k, v in row.items()}


def _dec(row: dict) -> dict:
    row = dict(row)
    row["ts"] = datetime.fromisoformat(row["ts"])
    return row


class SpoolBuffer:
    def __init__(self, directory: Path, hours: float = 2.0, legacy_json: Path | None = None):
        self.dir = directory
        self.path = directory / "spool.jsonl"
        self.replay_path = directory / "spool.replaying.jsonl"
        self.hours = hours
        self.recent: deque[tuple[str, str, dict]] = deque()
        self.pending = 0  # số dòng chưa đẩy lên DB (cả 2 file)
        self._next_id = 0  # id âm cho sự kiện nằm trong bộ đệm
        self._lock = threading.Lock()
        self.dir.mkdir(parents=True, exist_ok=True)
        if legacy_json is not None and legacy_json.exists():
            self._convert_legacy(legacy_json)
        cutoff = datetime.now() - timedelta(hours=self.hours)
        for p in (self.replay_path, self.path):
            for item in self._read(p):  # đọc từng dòng: DB mất lâu, file lớn cũng không nạp hết vào RAM
                self.pending += 1
                if item[0] == "ev":
                    self._next_id = min(self._next_id, int(item[2].get("id") or 0))
                if item[2]["ts"] >= cutoff:
                    self._remember(item)
        with self._lock:
            self._prune_locked()
        if self.pending:
            log.info("Bộ đệm: %d dòng chưa đẩy lên DB (%s)", self.pending, self.dir)

    # ------------------------------------------------------------ files
    @staticmethod
    def _read(path: Path):
        if not path.exists():
            return
        with path.open(encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                    yield d["k"], d["m"], _dec(d["r"])
                except Exception as exc:  # dòng ghi dở lúc mất điện: bỏ qua, ghi log
                    log.warning("Bỏ dòng hỏng %s:%d (%s)", path.name, n, exc)

    def _append_locked(self, items) -> None:
        with self.path.open("a", encoding="utf-8") as f:
            for k, m, r in items:
                f.write(json.dumps({"k": k, "m": m, "r": _enc(r)}, ensure_ascii=False) + "\n")

    def _convert_legacy(self, legacy: Path) -> None:
        """data/buffer.json (bản 1 máy) → spool, máy 'SC'. Chỉ đọc file cũ rồi đổi tên."""
        try:
            data = json.loads(legacy.read_text(encoding="utf-8"))
        except Exception as exc:
            log.warning("Không đọc được bộ đệm cũ %s: %s (giữ nguyên file)", legacy, exc)
            return
        items = []
        for r in data.get("samples", []):
            if not r.get("ok", True) or r.get("sim"):
                continue
            row = {k: v for k, v in r.items() if k not in ("ok", "sim", "is_burst")}
            items.append(("s1", LEGACY_MACHINE, row))
            if r.get("is_burst"):
                items.append(("s2", LEGACY_MACHINE, row))
        for e in data.get("events", []):
            items.append(("ev", LEGACY_MACHINE, {k: e.get(k) for k in ("id", "ts", "kind", "note")}))
        decoded = []
        for k, m, r in items:
            try:
                decoded.append((k, m, _dec(r)))
            except Exception:
                continue
        with self._lock:
            self._append_locked(decoded)
        target = legacy.with_name(legacy.name + ".migrated-feat002")
        if target.exists():  # đã chuyển 1 lần trước đó (backend cũ ghi lại file) → không đè, không lỗi
            target = legacy.with_name(f"{legacy.name}.migrated-feat002-{datetime.now():%Y%m%d-%H%M%S}")
        legacy.rename(target)
        log.info("Đã chuyển %d dòng từ bộ đệm cũ %s sang spool (máy %s)", len(decoded), legacy.name, LEGACY_MACHINE)

    # ------------------------------------------------------------ memory
    def _remember(self, item) -> None:
        k, m, r = item
        if k == "ev":
            self._next_id = min(self._next_id, int(r.get("id") or 0))
        self.recent.append(item)

    def _prune_locked(self) -> None:
        cutoff = datetime.now() - timedelta(hours=self.hours)
        while self.recent and self.recent[0][2]["ts"] < cutoff:
            self.recent.popleft()

    # ------------------------------------------------------------ writes
    def add(self, items: list[tuple[str, str, dict]]) -> None:
        if not items:
            return
        with self._lock:
            try:
                self._append_locked(items)
            except Exception as exc:
                log.error("Ghi bộ đệm %s lỗi, MẤT %d dòng: %s", self.path, len(items), exc)
                return
            for it in items:
                self._remember(it)
            self.pending += len(items)
            self._prune_locked()

    def add_event(self, machine: str, kind: str, ts: datetime, note: str = "") -> dict:
        with self._lock:
            self._next_id -= 1
            ev = {"id": self._next_id, "ts": ts, "kind": kind, "note": note}
        self.add([("ev", machine, ev)])
        return ev

    # ------------------------------------------------------------ replay
    def take_for_replay(self) -> Path | None:
        """File cần đẩy lên DB (đổi tên spool → replaying nếu chưa có), hoặc None."""
        with self._lock:
            if self.replay_path.exists():
                return self.replay_path
            if self.path.exists() and self.path.stat().st_size > 0:
                self.path.replace(self.replay_path)
                return self.replay_path
            return None

    def iter_file(self, path: Path):
        return self._read(path)

    def done_replay(self, path: Path, n: int) -> None:
        with self._lock:
            path.unlink(missing_ok=True)
            # Đếm lại theo file còn lại (dòng hỏng bị bỏ khi đẩy không làm pending kẹt > 0).
            self.pending = self._count_lines(self.path)

    @staticmethod
    def _count_lines(path: Path) -> int:
        if not path.exists():
            return 0
        with path.open(encoding="utf-8") as f:
            return sum(1 for line in f if line.strip())

    # ------------------------------------------------------------ reads (API khi mất DB)
    def samples_window(self, machine: str, start: datetime, end: datetime) -> list[dict]:
        with self._lock:
            seen: dict[datetime, dict] = {}
            for k, m, r in self.recent:
                if k != "ev" and m == machine and start <= r["ts"] <= end:
                    seen.setdefault(r["ts"], r)
        return [seen[t] for t in sorted(seen)]

    def list_events(self, machine: str | None, limit: int) -> list[dict]:
        with self._lock:
            evs = [{**r, "machine": m} for k, m, r in self.recent
                   if k == "ev" and (machine is None or m == machine)]
        return evs[-limit:][::-1]

    def get_event(self, event_id: int) -> dict | None:
        with self._lock:
            for k, m, r in self.recent:
                if k == "ev" and r.get("id") == event_id:
                    return {**r, "machine": m}
        return None

    def count(self) -> int:
        return self.pending
