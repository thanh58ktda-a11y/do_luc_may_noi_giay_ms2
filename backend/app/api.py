"""REST API cho giao diện (FEAT-002: 5 máy).

Mọi API dữ liệu nhận `machine` (mã 2 ký tự trong config/tags.json). Để trang cũ vẫn chạy
trong lúc chuyển đổi (GĐ1), các API GET mặc định là máy SC (Sóng C).
Mẫu đọc từ bảng mới: `samples2` (1 mẫu/giây) ghép `splice_samples` (mẫu dày quanh nối).
"""

from __future__ import annotations

import logging
import math
import threading
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, literal, or_, select, union_all
from sqlalchemy.exc import SQLAlchemyError

from . import db
from .analysis import (
    AUTO_NOTE_PREFIX,
    DIGITAL_KEYS,
    PACKED_KEYS,
    SIGNAL_KEYS,
    DIAG_POST_S,
    DIAG_PRE_S,
    data_quality,
    detect_anomalies,
    diagnose,
    is_real,
    scan_anomalies,
)
from .config import get_settings
from . import checks
from .db import Session
from .models import Event, from_db_row, samples2, splice_checks, splice_marks, splice_samples

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")
settings = get_settings()
collector = None  # Hub, gán từ main.set_collector

DEFAULT_MACHINE = "SC"  # GĐ1: trang cũ chưa có bộ chọn máy
# Thang ngõ ra analog: 8191 counts = 10 V (suy ra từ R3907=1100 ↔ AI1=1,341 V ↔ 201 rpm).
AO_FULL = 8191
ZERO_SPEED_MPM = 5.0  # coi là "máy đã dừng" khi tốc độ ≤ giá trị này
POST_CHECK_S = 30.0  # quy trình: sau khi ấn nối, nếu đứt thì ≤ 30 s máy về 0
MANUAL_EVENT_GAP_S = 10.0  # bấm tay Nối/Đứt cùng máy cách lần trước < 10 s → từ chối
EVENT_DATA_S = 2  # nhãn "có dữ liệu" của sự kiện lấy từ mẫu ±2 s
GAP_GRACE_S = 10.0  # quá mốc 30 s + 10 s mà vẫn thiếu số → "gap", không còn "pending"
LEGACY_SAVE_S = 3.0  # nhịp lưu của bản cũ (trước FEAT-002): khe hở > 2 × max(nhịp, 3 s) mới là "gap"
OFFLINE_NOTE = "[lúc ghi: mất PLC]"
KIND_LABEL = {"splice": "Nối", "break": "Đứt", "note": "Ghi chú"}
DANCER_RULES = ("dancer_min", "dancer_splice_low")
_event_lock = threading.Lock()

POINT_KEYS = (
    "speed_mpm", "dancer_pos", "diameter_mm", "torque_pct", "p_out", "pid_out",
    "base_out", "out_vl", "brake_a", "brake_b", "torque_ao", "speed_ao", "splice_sig",
)


def set_collector(c) -> None:
    global collector
    collector = c


# ------------------------------------------------------------------ helpers


def _hub():
    if collector is None:
        raise HTTPException(503, "Chưa khởi động thu thập")
    return collector


def _machine(code: str | None):
    """Mã máy → MachineCollector; sai mã → 404."""
    hub = _hub()
    mc = hub.get(code or DEFAULT_MACHINE)
    if mc is None:
        raise HTTPException(404, f"Không có máy {code!r} (có: {', '.join(hub.machines)})")
    return mc


def _thr(code: str) -> dict:
    """Ngưỡng của máy; máy đã bỏ khỏi cấu hình (sự kiện cũ) thì dùng ngưỡng chung + mặc định theo máy."""
    from .tags import DEFAULT_THRESHOLDS, MACHINE_THRESHOLDS
    hub = collector
    per = MACHINE_THRESHOLDS.get(str(code).upper(), {})
    if hub is None:
        return {**DEFAULT_THRESHOLDS, **per}
    mc = hub.get(code)
    return mc.spec.thresholds if mc is not None else {**hub.cfg.thresholds, **per}


def _pct(v):
    return round(v / AO_FULL * 100, 1) if v is not None else None


def _live_out(row: dict) -> dict:
    out = {"ts": row["ts"].isoformat(timespec="milliseconds")}
    out.update({k: row.get(k) for k in (*SIGNAL_KEYS, *DIGITAL_KEYS, *PACKED_KEYS)})
    out["machine"] = row.get("machine")
    out["provisional"] = bool(row.get("provisional"))
    out["ok"] = bool(row.get("ok"))
    out["sim"] = False
    out["burst"] = bool(row.get("burst"))
    out["brake_a_pct"] = _pct(row.get("brake_a"))
    out["brake_b_pct"] = _pct(row.get("brake_b"))
    out["torque_ao_pct"] = _pct(row.get("torque_ao"))
    out["speed_ao_rpm"] = (
        round(row["speed_ao"] / AO_FULL * 1500) if row.get("speed_ao") is not None else None
    )
    out["alerts"] = row.get("alerts", [])
    return out


def _point_dict(r: dict) -> dict:
    return {
        "ts": r.get("ts_disp", r["ts"]).isoformat(timespec="milliseconds"),
        **{k: r.get(k) for k in POINT_KEYS},
        "sim": False,
        "ts_est": bool(r.get("ts_est")),
    }


def _db_rows(session, table, machine: str, start: datetime, end: datetime) -> list[dict]:
    q = (select(table)
         .where(table.c.machine == machine, table.c.ts >= start, table.c.ts <= end)
         .order_by(table.c.ts))
    return [from_db_row(r) for r in session.execute(q)]


def _merge(*lists: list[dict]) -> list[dict]:
    """Ghép, bỏ trùng theo mốc lưu trong DB (mẫu thường và mẫu dày của cùng một vòng đọc
    có cùng mốc). Sắp theo (ts phân tích, mốc lưu) — với dữ liệu cũ là thứ tự id như trước."""
    seen: dict[datetime, dict] = {}
    for rows in lists:
        for r in rows:
            seen.setdefault(r.get("ts_disp", r["ts"]), r)
    return sorted(seen.values(), key=lambda r: (r["ts"], r.get("ts_disp", r["ts"])))


def _window_rows(machine: str, start: datetime, end: datetime,
                 db_only: bool = False) -> tuple[list[dict], str]:
    """Mẫu của một máy trong [start, end]: splice_samples ∪ samples2 (hoặc bộ đệm khi mất DB).

    db_only: luồng chấm — lỗi DB thì ném ra, KHÔNG lấy bộ đệm (tránh chấm trên dữ liệu thiếu).
    """
    try:
        with Session() as session:
            # Nạp dư 1 s: mẫu cũ ts_est lưu mốc ms rải trong giây, nhưng thuộc giây gốc.
            pad = end + timedelta(seconds=1)
            dense = _db_rows(session, splice_samples, machine, start, pad)
            normal = _db_rows(session, samples2, machine, start, pad)
        return [r for r in _merge(dense, normal) if start <= r["ts"] <= end], "db"
    except SQLAlchemyError:
        if db_only:
            raise
        hub = _hub()
        return hub.buffer.samples_window(machine, start, end), "buffer"


# ------------------------------------------------------------------ status


@router.get("/machines")
def machines() -> dict:
    hub = _hub()
    return {
        "machines": [
            {"code": m.code, "name": m.spec.name, "host": m.spec.host, "sort_no": m.spec.sort_no,
             "provisional": m.spec.provisional, "connected": m.status["connected"],
             "last_ok": m.status["last_ok"]}
            for m in hub.machines.values()
        ]
    }


@router.get("/health")
def health() -> dict:
    hub = collector
    if hub is None:
        return {"db": db.db_alive(), "collecting": False, "machines": {}, "devices": {}}
    sc = hub.get(DEFAULT_MACHINE)
    per = {}
    for code, m in hub.machines.items():
        per[code] = {
            "name": m.spec.name, "host": m.spec.host, **m.status, "burst": m.burst_active,
            "provisional": m.spec.provisional, "read": m.stats(),
            "last_splice": m.last_splice["ts"].isoformat(timespec="seconds") if m.last_splice else None,
        }
    return {
        "db": db.db_alive(),
        "db_ready": hub.writer.db_ok,
        "schema_error": db.schema_error,
        "collecting": any(m.live for m in hub.machines.values()),
        # Tương thích trang cũ (máy SC)
        "burst": bool(sc and sc.burst_active),
        "last_splice": (sc.last_splice["ts"].isoformat(timespec="seconds")
                        if sc and sc.last_splice else None),
        "devices": {code: m.status for code, m in hub.machines.items()},
        "buffer": hub.buffer.count(),
        "machines": per,
        "writer": {"queue": hub.writer.queue_size, **hub.writer.stats, "last_error": hub.writer.last_error},
        "partitions": {"last_ok": str(hub.keeper.last_ok) if hub.keeper.last_ok else None,
                       "last_error": hub.keeper.last_error},
        "checks": dict(hub.checker.status) if getattr(hub, "checker", None) else None,
    }


@router.get("/live")
def live(machine: str = Query(DEFAULT_MACHINE)) -> dict:
    mc = _machine(machine)
    if mc.live is None:
        raise HTTPException(503, "Chưa có dữ liệu thu thập")
    return _live_out(mc.live)


@router.get("/samples")
def samples(
    machine: str = Query(DEFAULT_MACHINE),
    minutes: int = Query(15, ge=1, le=1440),
    max_points: int = Query(1200, ge=100, le=5000),
) -> dict:
    mc = _machine(machine)
    since = datetime.now() - timedelta(minutes=minutes)
    try:
        with Session() as session:
            rows = _db_rows(session, samples2, mc.code, since, datetime.now() + timedelta(seconds=5))
        source = "db"
    except SQLAlchemyError:
        rows = _hub().buffer.samples_window(mc.code, since, datetime.now())
        source = "buffer"
    points = [_point_dict(r) for r in rows]
    step = max(1, math.ceil(len(points) / max_points))
    return {"machine": mc.code, "minutes": minutes, "count": len(points), "step": step,
            "source": source, "points": points[::step]}


@router.get("/stats")
def stats(machine: str = Query(DEFAULT_MACHINE), hours: int = Query(24, ge=1, le=720)) -> dict:
    mc = _machine(machine)
    since = datetime.now() - timedelta(hours=hours)
    dancer_min = mc.spec.thresholds.get("dancer_min", 1500.0)
    t = samples2.c
    try:
        with Session() as session:
            count, avg_torque, max_torque, min_dancer, max_speed = session.execute(
                select(func.count(), func.avg(t.torque_pct), func.max(t.torque_pct),
                       func.min(t.dancer_pos), func.max(t.speed_mpm))
                .where(t.machine == mc.code, t.ts >= since)
            ).one()
            drained = session.scalar(
                select(func.count()).where(t.machine == mc.code, t.ts >= since, t.dancer_pos <= dancer_min)
            )
            kinds = dict(session.execute(
                select(Event.kind, func.count(Event.id))
                .where(Event.machine == mc.code, Event.ts >= since).group_by(Event.kind)
            ).all())
    except SQLAlchemyError as exc:
        raise HTTPException(503, f"MySQL không sẵn sàng: {exc}") from exc
    splices, breaks = kinds.get("splice", 0), kinds.get("break", 0)
    return {
        "machine": mc.code,
        "hours": hours,
        "samples": count,
        "avg_torque_pct": round(float(avg_torque), 1) if avg_torque is not None else None,
        "max_torque_pct": max_torque,
        "min_dancer": min_dancer,
        "max_speed_mpm": max_speed,
        "drained_samples": drained,
        "drained_ratio": round(drained / count * 100, 1) if count else None,
        "events": kinds,
        "splice_success_ratio": round(splices / (splices + breaks) * 100, 1) if splices + breaks else None,
    }


@router.get("/tags")
def tags(machine: str = Query(DEFAULT_MACHINE)) -> dict:
    mc = _machine(machine)
    hub = _hub()
    dev = mc.spec.device
    items = [{"key": t.key, "label": t.label, "unit": t.unit, "addr": t.addr, "area": area, "slow": t.slow}
             for area, group in (("holding", dev.holding), ("coil", dev.coils)) for t in group.values()]
    items += [{"key": b.key, "label": b.label, "unit": "bit", "addr": b.addr, "area": "coil", "slow": False}
              for b in dev.bit_blocks.values()]
    for blk in dev.rotate:  # khối luân phiên (FEAT-003 §3.2)
        if blk.area == "coil":
            items.append({"key": blk.key, "label": blk.label, "unit": "bit", "addr": blk.addr, "area": "coil",
                          "slow": True})
        else:
            items += [{"key": f.key, "label": f.label, "unit": f.unit, "addr": blk.addr + f.offset,
                       "area": "holding", "slow": True} for f in blk.fields]
    return {
        "machine": mc.code,
        "poll_hz": hub.cfg.poll_hz,
        "save_period_s": hub.cfg.save_period_s,
        "splice_pre_s": hub.cfg.splice_pre_s,
        "splice_post_s": hub.cfg.splice_post_s,
        "thresholds": mc.spec.thresholds,
        "provisional": mc.spec.provisional,
        "ao_full": AO_FULL,
        "machines": [{"code": m.code, "name": m.spec.name, "host": m.spec.host} for m in hub.machines.values()],
        "devices": [{"name": mc.code, "host": dev.host, "port": dev.port, "unit_id": dev.unit_id, "tags": items}],
    }


# ------------------------------------------------------------------ events


class EventIn(BaseModel):
    kind: str = Field(pattern="^(splice|break|note)$")
    machine: str = Field(min_length=2, max_length=2)
    note: str = ""


def _event_dict(e) -> dict:
    return {"id": e.id, "machine": e.machine, "ts": e.ts.isoformat(timespec="seconds"),
            "kind": e.kind, "note": e.note}


def _is_manual(note: str | None) -> bool:
    return not (note or "").startswith(AUTO_NOTE_PREFIX)


def _events_data_flags(session, events: list) -> dict[int, bool]:
    """Có mẫu PLC (samples2, hoặc splice_samples — giữ lâu hơn) trong ±EVENT_DATA_S quanh sự kiện.

    UNION ALL, mỗi sự kiện một khoảng HẰNG (tính ở Python) trên khoá chính (machine, ts)
    để MariaDB dùng range scan, không quét bảng.
    """
    w = timedelta(seconds=EVENT_DATA_S)
    parts = [
        select(literal(e.id).label("id"), func.count().label("n"))
        .where(t.c.machine == e.machine, t.c.ts.between(e.ts - w, e.ts + w))
        for e in events
        for t in (samples2, splice_samples)  # mẫu thường hết hạn sau 60 ngày, mẫu nối giữ 1 năm
    ]
    if not parts:
        return {}
    query = parts[0] if len(parts) == 1 else union_all(*parts)
    out: dict[int, bool] = {}
    for r in session.execute(query):
        out[r.id] = out.get(r.id, False) or bool(r.n)
    return out


@router.get("/events")
def list_events(
    machine: str = Query(DEFAULT_MACHINE, description="mã máy, hoặc ALL"),
    limit: int = Query(50, ge=1, le=500),
) -> dict:
    code = None if machine.upper() == "ALL" else _machine(machine).code
    try:
        with Session() as session:
            q = select(Event).order_by(Event.ts.desc()).limit(limit)
            if code:
                q = q.where(Event.machine == code)
            rows = session.scalars(q).all()
            events = [_event_dict(e) for e in rows]
            try:
                flags = _events_data_flags(session, rows)
                for e in events:
                    e["data"] = "real" if flags.get(e["id"]) else "none"
            except Exception as exc:  # nhãn là phụ: lỗi thì vẫn trả danh sách
                log.warning("Không gắn được nhãn dữ liệu cho sự kiện: %s", exc)
                for e in events:
                    e["data"] = "unknown"
    except SQLAlchemyError:
        hub = _hub()
        events = []
        for e in hub.buffer.list_events(code, limit):
            near = hub.buffer.samples_window(e["machine"], e["ts"] - timedelta(seconds=EVENT_DATA_S),
                                             e["ts"] + timedelta(seconds=EVENT_DATA_S))
            events.append({"id": e["id"], "machine": e["machine"], "ts": e["ts"].isoformat(timespec="seconds"),
                           "kind": e["kind"], "note": e["note"], "data": "real" if near else "none"})
    return {"machine": code or "ALL", "events": events}


def _last_manual_event(machine: str, since: datetime) -> dict | None:
    """Sự kiện nối/đứt bấm tay gần nhất của MỘT máy kể từ `since` (MySQL, hoặc bộ đệm)."""
    try:
        with Session() as session:
            ev = session.scalars(
                select(Event)
                .where(
                    Event.machine == machine,
                    Event.ts >= since,
                    Event.kind.in_(("splice", "break")),
                    or_(Event.note.is_(None), ~Event.note.startswith(AUTO_NOTE_PREFIX)),
                )
                .order_by(Event.ts.desc())
                .limit(1)
            ).first()
            return {"ts": ev.ts, "kind": ev.kind} if ev else None
    except SQLAlchemyError:
        for e in _hub().buffer.list_events(machine, 50):
            if e["ts"] >= since and e["kind"] in ("splice", "break") and _is_manual(e["note"]):
                return {"ts": e["ts"], "kind": e["kind"]}
        return None


@router.post("/events")
def add_event(body: EventIn) -> dict:
    mc = _hub().get(body.machine)
    if mc is None:  # dữ liệu gửi lên sai → 422 (plan §5)
        raise HTTPException(422, f"Không có máy {body.machine!r} (có: {', '.join(_hub().machines)})")
    note = body.note.strip()
    with _event_lock:  # kiểm tra trùng + ghi là một bước (2 lần bấm cùng lúc)
        ts = datetime.now()
        if body.kind in ("splice", "break"):
            prev = _last_manual_event(mc.code, ts - timedelta(seconds=MANUAL_EVENT_GAP_S))
            if prev is not None:
                wait = MANUAL_EVENT_GAP_S - (ts - prev["ts"]).total_seconds()
                raise HTTPException(
                    409,
                    f"{mc.spec.name}: vừa ghi {KIND_LABEL.get(prev['kind'], prev['kind'])} lúc "
                    f"{prev['ts']:%H:%M:%S} — bấm lại sau {max(1, math.ceil(wait))} s (chặn bấm trùng)",
                )
            if not (mc.live and mc.live.get("ok")):
                note = f"{note} {OFFLINE_NOTE}".strip()
        try:
            with Session() as session:
                event = Event(machine=mc.code, ts=ts, kind=body.kind, note=note)
                session.add(event)
                session.commit()
                session.refresh(event)
                event_id = event.id
        except SQLAlchemyError:
            event_id = _hub().buffer.add_event(mc.code, body.kind, ts, note)["id"]
    # Bấm tay chỉ ghi sự kiện; ghi dày chỉ do tín hiệu X10 (machine.py).
    return {"id": event_id, "machine": mc.code, "kind": body.kind, "note": note}


# ------------------------------------------------------------------ cửa sổ sự kiện


def _save_period_s() -> float:
    """Nhịp lưu mẫu thường (s) — dùng làm thước đo khoảng hở dữ liệu."""
    cfg = getattr(collector, "cfg", None)
    return float(getattr(cfg, "save_period_s", 1.0) or 1.0)


def _fetch_post_s(post: int) -> int:
    """Số giây cần nạp sau sự kiện: đủ mốc 30 s + một nhịp lưu + 3 s dư."""
    return max(post, int(math.ceil(POST_CHECK_S + _save_period_s())) + 3)


def _post_check(rows: list[dict], event_ts: datetime, kind: str = "splice") -> dict:
    """Kiểm tra tốc độ sau sự kiện, chỉ trên mẫu PLC thật.

    - Nối: quy trình — sau khi ấn nối, nếu đứt thì ≤ 30 s tốc độ về 0.
    - Đứt: tốc độ phải về 0 trong 30 s sau lúc ghi, nếu không → chưa xác nhận đứt.
    """
    rows = [r for r in rows if is_real(r)]
    after = [r for r in rows if r["ts"] >= event_ts]
    if not rows:
        return {"verdict": "no_real_data", "text": "Không có dữ liệu PLC thật quanh sự kiện (đang mô phỏng / mất PLC)"}
    if not after:
        return {"verdict": "no_data", "text": "Không có dữ liệu PLC thật sau thời điểm sự kiện"}

    horizon = event_ts + timedelta(seconds=POST_CHECK_S)
    in30 = [r for r in after if r["ts"] <= horizon]
    speed30 = next((r["speed_mpm"] for r in reversed(in30) if r["speed_mpm"] is not None), None)
    covered = any(r["ts"] >= horizon for r in after)
    save_p = _save_period_s()
    marks = [event_ts]
    for r in after:
        marks.append(r["ts"])
        if r["ts"] >= horizon:
            break
    hole_s, hole_at = 0.0, 0.0
    for a, b in zip(marks, marks[1:]):
        d = (b - a).total_seconds()
        if d > hole_s:
            hole_s, hole_at = d, (a - event_ts).total_seconds()

    time_to_zero = None
    prev_s = 0.0
    for r in after:
        sp = r["speed_mpm"]
        if sp is not None and sp <= ZERO_SPEED_MPM:
            time_to_zero = (r["ts"] - event_ts).total_seconds()
            break
        prev_s = (r["ts"] - event_ts).total_seconds()

    is_break = kind == "break"
    if time_to_zero is not None and time_to_zero <= POST_CHECK_S:
        verdict = "ok_zero"
        text_ = (f"Tốc độ về 0 sau {time_to_zero:.0f} s kể từ lúc ghi Đứt (máy đã dừng)"
                 if is_break else f"Tốc độ về 0 sau {time_to_zero:.0f} s (đạt yêu cầu ≤ 30 s)")
    elif time_to_zero is not None and prev_s < POST_CHECK_S:
        verdict = "zero_near_limit"
        text_ = (f"Tốc độ về 0 trong khoảng {prev_s:.0f}–{time_to_zero:.0f} s (nhịp lưu "
                 f"{save_p:.0f} s) — không xác định được có quá {POST_CHECK_S:.0f} s không")
    elif time_to_zero is not None:
        verdict = "late_zero"
        text_ = f"Tốc độ về 0 sau {time_to_zero:.0f} s — quá {POST_CHECK_S:.0f} s theo quy trình"
    elif not covered and datetime.now() <= horizon + timedelta(seconds=GAP_GRACE_S):
        verdict = "pending"
        text_ = f"Chưa đủ {POST_CHECK_S:.0f} s dữ liệu sau sự kiện để kết luận"
    elif not covered:
        last_s = (after[-1]["ts"] - event_ts).total_seconds()
        verdict = "gap"
        text_ = (f"Thiếu dữ liệu PLC thật sau {last_s:.0f} s (mất kết nối) — "
                 "không kết luận được")
    elif hole_s > 2 * max(save_p, LEGACY_SAVE_S):
        verdict = "gap"
        text_ = (f"Thiếu dữ liệu PLC thật {hole_s:.0f} s (từ giây {hole_at:.0f} sau sự kiện, "
                 "mất kết nối) — không kết luận được")
    elif speed30 is not None and is_break:
        verdict = "break_unconfirmed"
        text_ = (f"Sau {POST_CHECK_S:.0f} s tốc độ vẫn {speed30:.0f} m/phút — tốc độ không giảm "
                 "sau khi ghi Đứt, kiểm tra lại có đứt thật không")
    elif speed30 is not None:
        verdict = "still_running"
        text_ = (f"Sau {POST_CHECK_S:.0f} s máy vẫn chạy {speed30:.0f} m/phút "
                 "(nối thành công hoặc chưa xử lý dừng)")
    else:
        verdict, text_ = "no_data", "Không có số tốc độ sau thời điểm sự kiện"
    return {"verdict": verdict, "text": text_, "time_to_zero_s": time_to_zero,
            "speed_at_30s": speed30, "limit_s": POST_CHECK_S}


def _nearest(rows: list[dict], ts: datetime) -> dict | None:
    return min(rows, key=lambda r: abs((r["ts"] - ts).total_seconds())) if rows else None


def _split(event: dict, rows: list[dict], post: int) -> tuple[list[dict], list[dict], dict]:
    """→ (mẫu trong cửa sổ hiển thị, mẫu cho kiểm tra 30 s, chất lượng dữ liệu)."""
    end = event["ts_dt"] + timedelta(seconds=post)
    shown = [r for r in rows if r["ts"] <= end]
    return [r for r in shown if is_real(r)], [r for r in rows if is_real(r)], data_quality(shown)


def _anomalies(event: dict, real: list[dict]) -> list[dict]:
    """Luật bất thường cho một cửa sổ (ngưỡng của đúng máy đó)."""
    if not real:
        return []
    splice_at = event["ts_dt"] if event.get("kind") == "splice" else None
    out = detect_anomalies(real, _thr(event["machine"]), splice_at=splice_at, machine=event["machine"])
    # Trang hiện có gán mọi mức ≠ serious thành "CẢNH BÁO" → chưa trả mức info tới khi làm giao diện
    # GĐ C (kiểm toán DB1-03). Mức info vẫn có đủ trong /diagnosis.
    return [a for a in out if a["level"] != "info"]


def _event_out(event: dict) -> dict:
    return {"id": event["id"], "machine": event["machine"],
            "ts": event["ts_dt"].isoformat(timespec="seconds"), "kind": event["kind"],
            "note": event["note"]}


def _build_window(event: dict, rows: list[dict], pre: int, post: int) -> dict:
    real, check_rows, quality = _split(event, rows, post)
    at = _nearest(real, event["ts_dt"])

    def _mx(attr):
        vals = [r[attr] for r in real if r.get(attr) is not None]
        return max(vals) if vals else None

    def _mn(attr):
        vals = [r[attr] for r in real if r.get(attr) is not None]
        return min(vals) if vals else None

    # Cùng luật với tab bất thường: khi nối, xe con tụt dưới 1500 là bình thường.
    dancer_low = any(a["rule"] in DANCER_RULES for a in _anomalies(event, real))
    return {
        "event": _event_out(event),
        "pre_s": pre,
        "post_s": post,
        "count": len(real),
        "data_quality": quality,
        "at": _point_dict(at) if at else None,
        "summary": {
            "max_torque_pct": _mx("torque_pct"),
            "max_pid_out": _mx("pid_out"),
            "max_brake_a": _mx("brake_a"),
            "max_brake_b": _mx("brake_b"),
            "max_torque_ao": _mx("torque_ao"),
            "min_dancer_pos": _mn("dancer_pos"),
            "max_dancer_pos": _mx("dancer_pos"),
            "max_speed_mpm": _mx("speed_mpm"),
            "dancer_hit_min": dancer_low,
        },
        "post_check": _post_check(check_rows, event["ts_dt"], event["kind"]),
        "points": [_point_dict(r) for r in real],
    }


def _load_event(event_id: int, pre: int, post: int, db_only: bool = False) -> tuple[dict, list[dict]]:
    """Nạp một sự kiện + mẫu của ĐÚNG máy đó quanh sự kiện (MySQL, hoặc bộ đệm).

    Luôn nạp quá mốc POST_CHECK_S một nhịp lưu để kiểm tra 30 s đủ dữ liệu.
    """
    fetch_post = _fetch_post_s(post)
    if event_id < 0:  # sự kiện nằm trong bộ đệm (id âm)
        ev = _hub().buffer.get_event(event_id)
        if ev is None:
            raise HTTPException(404, "Không có sự kiện này")
        event = {**ev, "ts_dt": ev["ts"]}
    else:
        try:
            with Session() as session:
                ev = session.get(Event, event_id)
                if ev is None:
                    raise HTTPException(404, "Không có sự kiện này")
                event = {"id": ev.id, "machine": ev.machine, "ts_dt": ev.ts, "kind": ev.kind, "note": ev.note}
        except HTTPException:
            raise
        except SQLAlchemyError as exc:
            raise HTTPException(503, f"MySQL không sẵn sàng: {exc}") from exc
    rows, _ = _window_rows(event["machine"], event["ts_dt"] - timedelta(seconds=pre),
                           event["ts_dt"] + timedelta(seconds=fetch_post), db_only=db_only)
    return event, rows


@router.get("/events/{event_id}/window")
def event_window(
    event_id: int,
    pre: int = Query(10, ge=1, le=120),
    post: int = Query(15, ge=1, le=300),
) -> dict:
    """Dữ liệu ±giây quanh một sự kiện + kiểm tra 30 s tốc độ về 0."""
    event, rows = _load_event(event_id, pre, post)
    return _build_window(event, rows, pre, post)


CHECK_PRE_S, CHECK_POST_S = 10, 15  # cửa sổ chấm = cửa sổ mặc định của tab Bất thường


def event_report(event_id: int, pre: int = CHECK_PRE_S, post: int = CHECK_POST_S,
                 db_only: bool = False) -> dict:
    """Mọi thứ cần để đánh giá một sự kiện — dùng chung cho API và luồng chấm (checks.py),
    nên kết quả chấm luôn trùng với tab Bất thường. db_only: chỉ đọc DB (luồng chấm)."""
    event, rows = _load_event(event_id, pre, post, db_only=db_only)
    real, check_rows, quality = _split(event, rows, post)
    return {"event": event, "real": real, "quality": quality,
            "anomalies": _anomalies(event, real),
            "post_check": _post_check(check_rows, event["ts_dt"], event["kind"])}


@router.get("/events/{event_id}/anomalies")
def event_anomalies(
    event_id: int,
    pre: int = Query(10, ge=1, le=120),
    post: int = Query(15, ge=1, le=300),
) -> dict:
    """Các điểm bất thường quanh một sự kiện, kèm lý do từng điểm."""
    rep = event_report(event_id, pre, post)
    event, real, quality, anomalies = rep["event"], rep["real"], rep["quality"], rep["anomalies"]
    levels = {"serious": 0, "warning": 1, "info": 2}
    anomalies.sort(key=lambda a: (a["ts"], levels.get(a["level"], 3)))
    at = _nearest(real, event["ts_dt"])
    return {
        "event": _event_out(event),
        "count": len(real),
        "data_quality": quality,
        "total": len(anomalies),
        "anomalies": anomalies,
        "post_check": rep["post_check"],
        "at": _point_dict(at) if at else None,
    }


# ------------------------------------------------------------------ GĐ4: chấm từng lần nối


class MarkIn(BaseModel):
    issue: str = Field(min_length=1, max_length=32)
    note: str = Field("", max_length=255)


def _parse_range(date_from: str | None, date_to: str | None, days: int = 7) -> tuple[datetime, datetime]:
    """'2026-12-09' hoặc '2026-12-09T08:00'. Ngày không giờ ở `to` = hết ngày đó."""
    def p(s: str, end: bool) -> datetime:
        try:
            d = datetime.fromisoformat(s)
        except ValueError as exc:
            raise HTTPException(422, f"Ngày giờ không hợp lệ: {s!r}") from exc
        return d + timedelta(days=1) - timedelta(milliseconds=1) if end and len(s) == 10 else d

    to = p(date_to, True) if date_to else datetime.now()
    fr = p(date_from, False) if date_from else to - timedelta(days=days)
    if fr > to:
        raise HTTPException(422, "Khoảng ngày sai (từ > đến)")
    return fr, to


def _require_check_tables(session) -> None:
    if not checks.tables_ready(session.connection()):
        raise HTTPException(503, "Chưa có bảng splice_checks/splice_marks — chạy "
                                 "backend/migrations/feat002_gd4_up.sql (README mục 10)")


def _current_versions() -> tuple[dict, str]:
    hub = collector
    if hub is None or getattr(hub, "checker", None) is None:
        return {}, ""
    return hub.checker.versions(list(hub.machines))


def _status_of(row) -> str:
    auto = row.kind == "splice" and (row.note or "").startswith(AUTO_NOTE_PREFIX)
    if not auto:
        return "manual"
    return row.verdict or "pending"


@router.get("/issue-types")
def issue_types() -> dict:
    return {"issues": [{"code": k, "label": v} for k, v in checks.ISSUE_TYPES.items()],
            "verdicts": list(checks.VERDICTS)}


@router.get("/splice-checks")
def list_splice_checks(
    machine: str = Query("ALL", description="mã máy, hoặc ALL"),
    date_from: str | None = Query(None, alias="from"),
    date_to: str | None = Query(None, alias="to"),
    verdict: str | None = Query(None, description="normal|warning|abnormal|stopped|no_data|idle|pending|marked|manual"),
    limit: int = Query(500, ge=1, le=5000),
) -> dict:
    """Các lần nối (X10) trong khoảng ngày + kết quả chấm đã lưu + đánh dấu của người vận hành."""
    code = None if machine.upper() == "ALL" else _machine(machine).code
    fr, to = _parse_range(date_from, date_to)
    c, m = splice_checks.c, splice_marks.c
    q = (select(Event.id, Event.machine, Event.ts, Event.kind, Event.note,
                c.verdict, c.n_serious, c.n_warning, c.rules, c.post_check, c.min_dancer,
                c.speed_at_30s, c.n_samples, c.rules_ver, c.checked_at,
                m.issue, m.note.label("mark_note"), m.marked_at)
         .select_from(Event.__table__.outerjoin(splice_checks, c.event_id == Event.id)
                      .outerjoin(splice_marks, m.event_id == Event.id))
         .where(Event.kind.in_(("splice", "break")), Event.ts >= fr, Event.ts <= to)
         .order_by(Event.ts.desc()).limit(limit))
    if code:
        q = q.where(Event.machine == code)
    if verdict:
        if verdict in checks.VERDICTS:
            q = q.where(c.verdict == verdict)
        elif verdict == "pending":
            q = q.where(checks.auto_splice(), c.event_id.is_(None))
        elif verdict == "marked":
            q = q.where(m.event_id.isnot(None))
        elif verdict == "manual":
            q = q.where(~checks.auto_splice())
        else:
            raise HTTPException(422, f"verdict không hợp lệ: {verdict!r}")
    per, default = _current_versions()
    try:
        with Session() as session:
            _require_check_tables(session)
            rows = session.execute(q).all()
    except SQLAlchemyError as exc:
        raise HTTPException(503, f"MySQL không sẵn sàng: {exc}") from exc
    items = []
    for r in rows:
        status = _status_of(r)
        items.append({
            "id": r.id, "machine": r.machine, "ts": r.ts.isoformat(timespec="milliseconds"),
            "kind": r.kind, "note": r.note, "status": status,
            "n_serious": r.n_serious, "n_warning": r.n_warning,
            "rules": [x for x in (r.rules or "").split(",") if x],
            "post_check": r.post_check, "min_dancer": r.min_dancer, "speed_at_30s": r.speed_at_30s,
            "n_samples": r.n_samples,
            # chấm theo luật cũ (đang chờ chấm lại, hoặc mẫu đã hết hạn nên giữ kết quả cũ — C4)
            "stale": bool(r.rules_ver and per and r.rules_ver != per.get(r.machine, default)),
            "mark": ({"issue": r.issue, "label": checks.ISSUE_TYPES.get(r.issue, r.issue),
                      "note": r.mark_note, "marked_at": r.marked_at.isoformat(timespec="seconds")}
                     if r.issue else None),
        })
    return {"machine": code or "ALL", "from": fr.isoformat(timespec="seconds"),
            "to": to.isoformat(timespec="seconds"), "count": len(items), "items": items}


@router.get("/splice-checks/stats")
def splice_check_stats(
    date_from: str | None = Query(None, alias="from"),
    date_to: str | None = Query(None, alias="to"),
) -> dict:
    """Thống kê theo máy: chỉ lần nối X10 (bấm tay cũ đếm riêng ở `manual`)."""
    fr, to = _parse_range(date_from, date_to)
    c, m = splice_checks.c, splice_marks.c
    q = (select(Event.machine, Event.kind, Event.note, c.verdict, c.rules, m.issue)
         .select_from(Event.__table__.outerjoin(splice_checks, c.event_id == Event.id)
                      .outerjoin(splice_marks, m.event_id == Event.id))
         .where(Event.kind.in_(("splice", "break")), Event.ts >= fr, Event.ts <= to))
    try:
        with Session() as session:
            _require_check_tables(session)
            rows = session.execute(q).all()
    except SQLAlchemyError as exc:
        raise HTTPException(503, f"MySQL không sẵn sàng: {exc}") from exc
    hub = collector
    order = list(hub.machines) if hub else []
    out: dict[str, dict] = {}
    for r in rows:
        s = out.setdefault(r.machine, {
            "machine": r.machine, "splices": 0, "manual": 0, "pending": 0,
            **{v: 0 for v in checks.VERDICTS}, "issues": {}, "rules": {}})
        status = _status_of(r)
        if status == "manual":
            s["manual"] += 1
            continue
        s["splices"] += 1
        s[status] += 1
        if r.issue:
            s["issues"][r.issue] = s["issues"].get(r.issue, 0) + 1
        for rule in (r.rules or "").split(","):
            if rule:
                s["rules"][rule] = s["rules"].get(rule, 0) + 1
    for s in out.values():
        s["top_rules"] = sorted(s.pop("rules").items(), key=lambda kv: (-kv[1], kv[0]))[:3]
        s["name"] = hub.get(s["machine"]).spec.name if hub and hub.get(s["machine"]) else s["machine"]
    ordered = [out[k] for k in order if k in out] + [v for k, v in out.items() if k not in order]
    return {"from": fr.isoformat(timespec="seconds"), "to": to.isoformat(timespec="seconds"),
            "machines": ordered, "issue_labels": checks.ISSUE_TYPES}


@router.put("/splice-marks/{event_id}")
def put_splice_mark(event_id: int, body: MarkIn) -> dict:
    """Người vận hành đánh dấu lần nối có vấn đề (C2). Ghi đè đánh dấu cũ của lần nối đó."""
    if body.issue not in checks.ISSUE_TYPES:
        raise HTTPException(422, f"Loại vấn đề không hợp lệ: {body.issue!r} (có: {', '.join(checks.ISSUE_TYPES)})")
    try:
        with Session() as session:
            _require_check_tables(session)
            ev = session.get(Event, event_id)
            if ev is None:
                raise HTTPException(404, "Không có sự kiện này")
            if not (ev.kind == "splice" and (ev.note or "").startswith(AUTO_NOTE_PREFIX)):
                raise HTTPException(422, "Chỉ đánh dấu được lần nối X10 (sự kiện tự động)")
            from sqlalchemy.dialects.mysql import insert as mysql_insert

            row = {"event_id": event_id, "issue": body.issue, "note": body.note.strip(),
                   "marked_at": datetime.now()}
            stmt = mysql_insert(splice_marks).values(**row)
            session.execute(stmt.on_duplicate_key_update(
                issue=stmt.inserted.issue, note=stmt.inserted.note, marked_at=stmt.inserted.marked_at))
            session.commit()
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(503, f"MySQL không sẵn sàng: {exc}") from exc
    return {"event_id": event_id, "issue": body.issue, "label": checks.ISSUE_TYPES[body.issue],
            "note": row["note"]}


@router.delete("/splice-marks/{event_id}")
def delete_splice_mark(event_id: int) -> dict:
    try:
        with Session() as session:
            _require_check_tables(session)
            n = session.execute(splice_marks.delete().where(splice_marks.c.event_id == event_id)).rowcount
            session.commit()
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(503, f"MySQL không sẵn sàng: {exc}") from exc
    return {"event_id": event_id, "deleted": n}


# ------------------------------------------------------------------ FEAT-003 GĐ B

SCAN_MAX_S = 2 * 3600  # /scan tối đa 2 giờ (plan §4.3c)


@router.get("/events/{event_id}/diagnosis")
def event_diagnosis(event_id: int) -> dict:
    """Chỉ số chẩn đoán một lần nối theo logic chương trình PLC (plan FEAT-003 §4.2), cửa sổ −10…+40 s."""
    event, rows = _load_event(event_id, int(DIAG_PRE_S), int(DIAG_POST_S))
    if event.get("kind") != "splice":
        raise HTTPException(400, "Chỉ chẩn đoán sự kiện nối (kind = splice)")
    real = [r for r in rows if is_real(r)]
    out = diagnose(real, event["ts_dt"], _thr(event["machine"]), event["machine"])
    return {"event": _event_out(event), **out}


@router.get("/m/{code}/scan")
def machine_scan(
    code: str,
    start: datetime = Query(..., alias="from"),
    end: datetime = Query(..., alias="to"),
) -> dict:
    """Quét lịch sử một máy (≤ 2 giờ): các luật không phụ thuộc lần nối (plan FEAT-003 §4.3c).

    Dùng khi tra một lần đứt giấy không có X10.
    """
    mc = _machine(code)
    # Có múi giờ (vd ...Z) → đổi về giờ máy chủ rồi bỏ tzinfo (mốc trong DB là giờ máy, không múi giờ) (DB1-08)
    start, end = (t.astimezone().replace(tzinfo=None) if t.tzinfo else t for t in (start, end))
    span = (end - start).total_seconds()
    if span <= 0 or span > SCAN_MAX_S:
        raise HTTPException(400, f"Khoảng quét phải > 0 và ≤ {SCAN_MAX_S // 3600} giờ")
    rows, source = _window_rows(mc.code, start, end)
    real = [r for r in rows if is_real(r)]
    splice_ts: list[datetime] = []
    if source == "db":
        try:
            with Session() as session:
                splice_ts = [e.ts for e in session.execute(
                    select(Event).where(Event.machine == mc.code, Event.kind == "splice",
                                        Event.ts >= start, Event.ts <= end)).scalars()]
        except SQLAlchemyError:
            splice_ts = []
    out = scan_anomalies(real, _thr(mc.code), splice_ts, machine=mc.code)
    return {"machine": mc.code, "from": start.isoformat(timespec="seconds"), "to": end.isoformat(timespec="seconds"),
            "source": source, "count": len(real), "total": len(out["anomalies"]), **out}
