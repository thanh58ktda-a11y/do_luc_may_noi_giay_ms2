"""GĐ4 · Chấm từng lần nối X10 và lưu vào `splice_checks` (plan_gd4.md bản 3).

Luồng `SpliceChecker` chạy riêng, 10 s/vòng, KHÔNG đụng luồng đọc PLC hay luồng ghi:
  1. Bảng `splice_checks`/`splice_marks` chưa có (chưa chạy feat002_gd4_up.sql) → ngủ 60 s.
  2. Bộ đệm còn dữ liệu chưa đẩy / hàng đợi ghi tồn → chờ (dữ liệu sau nối có thể chưa vào DB).
  3. Chấm sự kiện CHƯA có dòng (mới nhất trước), rồi ≤ 20 dòng chấm lại (đổi luật/ngưỡng,
     hoặc `no_data` trong 2 giờ đầu). Mỗi sự kiện một giao dịch, lỗi 1 sự kiện không chặn vòng.
Chỉ chấm sự kiện nối do X10 tự tạo (anh Dũng: "100% nối giấy đều qua x10"), id > 0.
Kết quả dùng đúng hàm của tab Bất thường (`api.event_report`) nên luôn trùng nhau.
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from datetime import datetime, timedelta

from sqlalchemy import and_, case, func, or_, select, text
from sqlalchemy.dialects.mysql import insert as mysql_insert

from . import analysis
from .models import Event, samples2, splice_checks

log = logging.getLogger(__name__)

# ---------------------------------------------------------------- hằng số chấm
SETTLE_S = 35.0          # DB phải có mẫu của máy tới ≥ t0 + 35 s (đủ cho kiểm tra 30 s)
MAX_WAIT_S = 300.0       # quá t0 + 5 phút mà vẫn thiếu thì chấm luôn (kết quả no_data)
HOLE_MAX_S = 6.0         # khe hở dữ liệu > 6 s trong cửa sổ → no_data (= 2 × nhịp lưu cũ 3 s)
RECHECK_NODATA_S = 7200  # dòng no_data được chấm lại trong 2 giờ đầu (dữ liệu đẩy lên muộn)
NEW_PER_ROUND = 50
RECHECK_PER_ROUND = 20
ROUND_S = 10.0
FAIL_SKIP_S = 600.0      # sự kiện chấm lỗi → bỏ qua 10 phút
STOP_POST = ("ok_zero", "zero_near_limit", "late_zero")  # máy dừng ≤ 30 s sau nối
# "pending": chưa đủ 30 s dữ liệu lúc chấm (vd mất PLC giây 29→35) → no_data, được chấm lại trong 2 giờ
NODATA_POST = ("gap", "no_data", "no_real_data", "pending")

# FIX-002: "Nối khi máy đứng" — tốc độ lớn nhất trong IDLE_PRE_S giây trước X10 ≤ IDLE_SPEED_MPM:
# máy đã đứng từ trước khi nối (luồn/nối lúc dây chuyền dừng), KHÔNG phải dừng vì nối.
IDLE_PRE_S = 3.0
IDLE_SPEED_MPM = 5.0
VERDICTS = ("normal", "warning", "abnormal", "stopped", "no_data", "idle")
# Loại vấn đề người vận hành đánh dấu (C2) — sửa danh sách ở đây.
ISSUE_TYPES = {
    "break": "Đứt giấy",
    "stop": "Dừng máy (không đứt)",
    "joint": "Mối nối hở/lệch",
    "wrinkle": "Nhăn/gấp giấy",
    "other": "Khác",
}


# Hằng số chỉ điều phối nhịp chạy (không đổi kết quả chấm) → không đưa vào phiên bản chấm.
_SCHED = {"SETTLE_S", "MAX_WAIT_S", "RECHECK_NODATA_S", "NEW_PER_ROUND", "RECHECK_PER_ROUND",
          "ROUND_S", "FAIL_SKIP_S", "ISSUE_TYPES", "VERDICTS"}


def _consts(module) -> dict:
    return {k: v for k, v in sorted(vars(module).items())
            if k.isupper() and isinstance(v, (int, float, str, tuple, dict))
            and not k.endswith("_KEYS") and k not in _SCHED}


_code_sig: str | None = None


def code_signature(api_mod) -> str:
    """Băm MÃ NGUỒN mọi hàm quyết định kết quả chấm (analysis.py, grade, và các hàm nạp/kiểm tra
    30 s trong api.py) → sửa logic ở đâu cũng tự chấm lại, không phụ thuộc người nhớ tăng RULES_VER."""
    global _code_sig
    if _code_sig is None:
        import inspect
        from . import models

        parts = [inspect.getsource(analysis), inspect.getsource(grade), inspect.getsource(_max_hole_s),
                 inspect.getsource(models.from_db_row)]
        for name in ("_post_check", "_split", "_anomalies", "event_report", "_load_event",
                     "_window_rows", "_merge", "_db_rows", "_fetch_post_s"):
            parts.append(inspect.getsource(getattr(api_mod, name)))
        _code_sig = hashlib.sha1("\n".join(parts).encode()).hexdigest()
    return _code_sig


def rules_ver(thr: dict, save_period_s: float, api_consts: dict, code_sig: str = "") -> str:
    """Phiên bản chấm của một máy: RULES_VER + băm(ngưỡng + hằng số luật/kiểm tra + mã nguồn chấm)."""
    import sys

    blob = json.dumps({"thr": thr, "save": save_period_s, "an": _consts(analysis),
                       "ck": _consts(sys.modules[__name__]), "api": api_consts, "code": code_sig},
                      sort_keys=True, default=str, ensure_ascii=True)
    return f"{analysis.RULES_VER}-{hashlib.sha1(blob.encode()).hexdigest()[:10]}"


def _max_hole_s(real: list[dict], start: datetime, end: datetime) -> float:
    marks = [start] + [r["ts"] for r in real if start <= r["ts"] <= end] + [end]
    return max((b - a).total_seconds() for a, b in zip(marks, marks[1:]))


def grade(rep: dict, pre_s: float, post_s: float) -> dict:
    """Báo cáo của một sự kiện (api.event_report) → một dòng `splice_checks` (chưa có rules_ver)."""
    ev, real, anomalies, pc = rep["event"], rep["real"], rep["anomalies"], rep["post_check"]
    t0 = ev["ts_dt"]
    n_serious = sum(1 for a in anomalies if a["level"] == "serious")
    n_warning = sum(1 for a in anomalies if a["level"] == "warning")
    rules = sorted({a["rule"] for a in anomalies})
    pcv = (pc or {}).get("verdict")
    hole = _max_hole_s(real, t0 - timedelta(seconds=pre_s), t0 + timedelta(seconds=post_s)) if real else None
    pre_speeds = [r["speed_mpm"] for r in real
                  if t0 - timedelta(seconds=IDLE_PRE_S) <= r["ts"] <= t0 and r.get("speed_mpm") is not None]
    if not real or pcv in NODATA_POST or hole > HOLE_MAX_S:
        verdict = "no_data"
    elif pre_speeds and max(pre_speeds) <= IDLE_SPEED_MPM:
        verdict = "idle"  # vẫn giữ rules/số điểm để tra cứu, không tính vào dừng/bất thường
    elif pcv in STOP_POST:
        verdict = "stopped"
        rules = sorted(set(rules) | {"stop_after_splice"})
    elif n_serious:
        verdict = "abnormal"
    elif n_warning:
        verdict = "warning"
    else:
        verdict = "normal"
    dancers = [r["dancer_pos"] for r in real if r.get("dancer_pos") is not None]
    speed30 = (pc or {}).get("speed_at_30s")
    return {
        "event_id": ev["id"], "machine": ev["machine"], "ts": t0, "kind": ev["kind"],
        "verdict": verdict, "n_serious": min(n_serious, 65535), "n_warning": min(n_warning, 65535),
        "rules": ",".join(rules)[:512], "post_check": (pcv or None) and pcv[:24],
        "min_dancer": min(dancers) if dancers else None,
        "speed_at_30s": int(round(speed30)) if speed30 is not None else None,
        "n_samples": min(len(real), 65535),
    }


def tables_ready(conn) -> bool:
    n = conn.execute(text(
        "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE() "
        "AND TABLE_NAME IN ('splice_checks', 'splice_marks')")).scalar()
    return n == 2


def auto_splice():
    """Điều kiện SQL: sự kiện nối do X10 tự tạo."""
    return and_(Event.kind == "splice", Event.note.like(analysis.AUTO_NOTE_PREFIX + "%"), Event.id > 0)


class SpliceChecker:
    """Luồng chấm. `api_mod` = module app.api (đã có collector), `ready_fn()` → dữ liệu đã lên DB hết."""

    def __init__(self, engine, ready_fn, splice_days: int, api_mod=None):
        self.engine = engine
        self.ready_fn = ready_fn
        self.splice_days = splice_days
        self._api = api_mod
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._skip: dict[int, float] = {}      # event_id → hết hạn bỏ qua (monotonic)
        self._keep_old: set[tuple[int, str]] = set()  # (event_id, ver): chấm lại ra no_data → giữ dòng cũ (C4)
        self._last_cleanup = 0.0
        self.status = {"state": "starting", "checked": 0, "pending_new": None,
                       "pending_recheck": None, "last_run": None, "last_error": ""}

    # ---------------------------------------------------------- vòng đời
    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="splice-checker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    @property
    def api(self):
        if self._api is None:
            from . import api as api_mod
            self._api = api_mod
        return self._api

    def versions(self, machines) -> tuple[dict, str]:
        api = self.api
        consts = {k: getattr(api, k) for k in ("POST_CHECK_S", "ZERO_SPEED_MPM", "GAP_GRACE_S",
                                                 "LEGACY_SAVE_S", "CHECK_PRE_S", "CHECK_POST_S")}
        sp = api._save_period_s()
        sig = code_signature(api)
        per = {code: rules_ver(api._thr(code), sp, consts, sig) for code in machines}
        default = rules_ver(api._thr(""), sp, consts, sig)
        return per, default

    def _run(self) -> None:
        while not self._stop.is_set():
            wait = ROUND_S
            try:
                wait = self.run_once()
            except Exception as exc:  # không bao giờ để luồng chết
                self.status.update(state="error", last_error=str(exc)[:300])
                log.warning("Luồng chấm lỗi: %s", exc)
                wait = 60.0
            self._stop.wait(wait)

    # ---------------------------------------------------------- một vòng
    def run_once(self, now: datetime | None = None) -> float:
        now = now or datetime.now()
        with self.engine.connect() as conn:
            if not tables_ready(conn):
                self.status.update(state="missing",
                                   last_error="Chưa có bảng splice_checks/splice_marks — chạy feat002_gd4_up.sql")
                return 60.0
        if not self.ready_fn():
            self.status.update(state="waiting", last_error="Chờ bộ đệm/hàng đợi ghi đẩy hết lên DB")
            return ROUND_S
        hub_machines = list(getattr(self.api.collector, "machines", {}) or {})
        per, default = self.versions(hub_machines)
        ver_expr = case(per, value=Event.machine, else_=default) if per else default
        c = splice_checks.c
        with self.engine.connect() as conn:
            latest = dict(conn.execute(
                select(samples2.c.machine, func.max(samples2.c.ts))
                .where(samples2.c.ts >= now - timedelta(days=1)).group_by(samples2.c.machine)).all())
            base = select(Event.id, Event.machine, Event.ts).select_from(
                Event.__table__.outerjoin(splice_checks, c.event_id == Event.id)).where(auto_splice())
            new = conn.execute(base.where(c.event_id.is_(None), Event.ts <= now - timedelta(seconds=SETTLE_S))
                               .order_by(Event.ts.desc()).limit(NEW_PER_ROUND)).all()
            redo_q = base.where(c.event_id.isnot(None), or_(
                and_(c.rules_ver != ver_expr, Event.ts >= now - timedelta(days=self.splice_days)),
                and_(c.verdict == "no_data", Event.ts >= now - timedelta(seconds=RECHECK_NODATA_S),
                     c.checked_at <= now - timedelta(seconds=60)),
            ))
            redo = conn.execute(redo_q.order_by(Event.ts.desc()).limit(RECHECK_PER_ROUND * 3)).all()
            self.status["pending_new"] = conn.execute(
                select(func.count()).select_from(base.where(c.event_id.is_(None)).subquery())).scalar()
            self.status["pending_recheck"] = conn.execute(
                select(func.count()).select_from(redo_q.subquery())).scalar()
        mono = time.monotonic()
        done = 0
        todo = [(r, True) for r in new] + [(r, False) for r in redo]
        n_redo = 0
        for (eid, machine, ts), is_new in todo:
            if self._stop.is_set():
                break
            if self._skip.get(eid, 0) > mono:
                continue
            ver = per.get(machine, default)
            if not is_new:
                if (eid, ver) in self._keep_old or n_redo >= RECHECK_PER_ROUND:
                    continue
                n_redo += 1
            # Dữ liệu sau nối đã vào DB chưa (hoặc đã quá hạn chờ)?
            if (latest.get(machine) is None or latest[machine] < ts + timedelta(seconds=SETTLE_S)) \
                    and now < ts + timedelta(seconds=MAX_WAIT_S):
                continue
            try:
                self.check_event(eid, ver, is_new, now)
                done += 1
            except Exception as exc:
                self._skip[eid] = mono + FAIL_SKIP_S
                self.status["last_error"] = f"#{eid}: {str(exc)[:200]}"
                log.warning("Không chấm được sự kiện #%s: %s", eid, exc)
        if mono - self._last_cleanup > 3600:
            self._cleanup()
            self._last_cleanup = mono
        self.status.update(state="ok", checked=self.status["checked"] + done,
                           last_run=now.isoformat(timespec="seconds"))
        if done and not self.status["last_error"].startswith("#"):
            self.status["last_error"] = ""
        return 1.0 if done >= NEW_PER_ROUND else ROUND_S

    def check_event(self, event_id: int, ver: str, is_new: bool, now: datetime | None = None) -> dict | None:
        api = self.api
        rep = api.event_report(event_id, api.CHECK_PRE_S, api.CHECK_POST_S, db_only=True)
        row = grade(rep, api.CHECK_PRE_S, api.CHECK_POST_S)
        row.update(rules_ver=ver, checked_at=(now or datetime.now()).replace(microsecond=0))
        c = splice_checks.c
        with self.engine.begin() as conn:
            if not is_new and row["verdict"] == "no_data":
                old = conn.execute(select(c.verdict).where(c.event_id == event_id)).scalar()
                if old is not None and old != "no_data":
                    self._keep_old.add((event_id, ver))  # C4: mẫu đã hết hạn → giữ kết quả cũ
                    return None
            stmt = mysql_insert(splice_checks).values(**row)
            conn.execute(stmt.on_duplicate_key_update(
                **{k: stmt.inserted[k] for k in row if k != "event_id"}))
        return row

    def _cleanup(self) -> None:
        """Dòng chấm/đánh dấu của sự kiện đã bị xoá."""
        try:
            with self.engine.begin() as conn:
                for t in ("splice_checks", "splice_marks"):
                    conn.execute(text(f"DELETE x FROM {t} x LEFT JOIN events e ON e.id = x.event_id "
                                      "WHERE e.id IS NULL"))
        except Exception as exc:
            log.warning("Dọn dòng chấm thừa lỗi: %s", exc)
