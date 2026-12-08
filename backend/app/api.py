"""REST API cho giao diện."""

from __future__ import annotations

import logging
import math
import threading
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, case, func, literal, or_, select, union_all

from . import db
from .analysis import (
    AUTO_NOTE_PREFIX,
    DIGITAL_KEYS,
    SIGNAL_KEYS,
    data_quality,
    detect_anomalies,
    is_real,
)
from .config import get_settings
from .db import Session
from .models import Event, Sample

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")
settings = get_settings()
collector = None  # gán từ main.set_collector

# Thang ngõ ra analog: 8191 counts = 10 V (suy ra từ R3907=1100 ↔ AI1=1,341 V ↔ 201 rpm).
AO_FULL = 8191
ZERO_SPEED_MPM = 5.0  # coi là "máy đã dừng" khi tốc độ ≤ giá trị này
POST_CHECK_S = 30.0  # quy trình: sau khi ấn nối, nếu đứt thì ≤ 30 s máy về 0
MANUAL_EVENT_GAP_S = 10.0  # bấm tay Nối/Đứt cách lần trước < 10 s → từ chối (chặn bấm trùng)
EVENT_DATA_S = 2  # nhãn thật/mô phỏng của sự kiện lấy từ mẫu ±2 s
GAP_GRACE_S = 10.0  # quá mốc 30 s + 10 s mà vẫn thiếu số → "gap", không còn "pending"
OFFLINE_NOTE = "[lúc ghi: mất PLC]"
KIND_LABEL = {"splice": "Nối", "break": "Đứt", "note": "Ghi chú"}
_event_lock = threading.Lock()

POINT_KEYS = (
    "speed_mpm", "dancer_pos", "diameter_mm", "torque_pct", "p_out", "pid_out",
    "base_out", "out_vl", "brake_a", "brake_b", "torque_ao", "speed_ao", "splice_sig",
)


def set_collector(c) -> None:
    global collector
    collector = c


def _pct(v):
    return round(v / AO_FULL * 100, 1) if v is not None else None


def _live_out(row: dict) -> dict:
    out = {"ts": row["ts"].isoformat(timespec="milliseconds")}
    out.update({k: row.get(k) for k in (*SIGNAL_KEYS, *DIGITAL_KEYS)})
    out["ok"] = bool(row.get("ok"))
    out["sim"] = bool(row.get("sim"))
    out["burst"] = bool(row.get("burst"))
    out["brake_a_pct"] = _pct(row.get("brake_a"))
    out["brake_b_pct"] = _pct(row.get("brake_b"))
    out["torque_ao_pct"] = _pct(row.get("torque_ao"))
    out["speed_ao_rpm"] = (
        round(row["speed_ao"] / AO_FULL * 1500) if row.get("speed_ao") is not None else None
    )
    out["alerts"] = row.get("alerts", [])
    return out


def _point(s: Sample) -> dict:
    return {
        "ts": s.ts.isoformat(timespec="milliseconds"),
        **{k: getattr(s, k) for k in POINT_KEYS},
        "sim": s.sim,
        "is_burst": s.is_burst,
    }


def _point_dict(r: dict) -> dict:
    return {
        "ts": r["ts"].isoformat(timespec="milliseconds"),
        **{k: r.get(k) for k in POINT_KEYS},
        "sim": bool(r.get("sim")),
        "is_burst": bool(r.get("is_burst")),
    }


def _row_from_sample(s: Sample) -> dict:
    """Chuẩn hoá một dòng DB về dạng dict (ts giữ datetime)."""
    return {
        "ts": s.ts,
        **{k: getattr(s, k) for k in POINT_KEYS},
        # X10/X6/X9/M4/M1023: quy tắc "xe con ở cữ trái" cần at_left khi phân tích lại.
        **{k: getattr(s, k) for k in DIGITAL_KEYS},
        "ok": s.ok,
        "sim": s.sim,
        "is_burst": s.is_burst,
    }


@router.get("/health")
def health() -> dict:
    return {
        "db": db.db_alive(),
        "collecting": bool(collector and collector.live),
        "burst": bool(collector and collector.burst_active),
        "buffer": collector.buffer.count() if collector and collector.buffer else 0,
        "devices": collector.status if collector else {},
        "last_splice": (
            collector.last_splice["ts"].isoformat(timespec="seconds")
            if collector and collector.last_splice
            else None
        ),
    }


@router.get("/live")
def live() -> dict:
    if collector is None or collector.live is None:
        raise HTTPException(503, "Chưa có dữ liệu thu thập")
    return _live_out(collector.live)


@router.get("/samples")
def samples(
    minutes: int = Query(15, ge=1, le=1440),
    max_points: int = Query(1200, ge=100, le=5000),
) -> dict:
    since = datetime.now() - timedelta(minutes=minutes)
    points: list[dict]
    source = "db"
    try:
        with Session() as session:
            rows = session.scalars(
                select(Sample).where(Sample.ts >= since).order_by(Sample.ts, Sample.id)
            ).all()
        points = [_point(r) for r in rows]
    except Exception:
        # Chưa có MySQL → đọc bộ đệm JSON (giữ BUFFER_HOURS giờ).
        if collector is None or collector.buffer is None:
            raise HTTPException(503, "Chưa có MySQL và chưa có bộ đệm") from None
        raw = collector.buffer.samples_window(since, datetime.now())
        points = [_point_dict(r) for r in raw]
        source = "json-buffer"

    step = max(1, len(points) // max_points)
    return {
        "minutes": minutes,
        "count": len(points),
        "step": step,
        "source": source,
        "points": points[::step],
    }


@router.get("/stats")
def stats(hours: int = Query(24, ge=1, le=720)) -> dict:
    since = datetime.now() - timedelta(hours=hours)
    thr = collector.cfg.thresholds if collector else {}
    dancer_min = thr.get("dancer_min", 1500.0)
    try:
        with Session() as session:
            count, avg_torque, max_torque, min_dancer, max_speed = session.execute(
                select(
                    func.count(Sample.id),
                    func.avg(Sample.torque_pct),
                    func.max(Sample.torque_pct),
                    func.min(Sample.dancer_pos),
                    func.max(Sample.speed_mpm),
                ).where(Sample.ts >= since, Sample.sim.is_(False), Sample.ok.is_(True))
            ).one()
            drained = session.scalar(
                select(func.count(Sample.id)).where(
                    Sample.ts >= since, Sample.dancer_pos <= dancer_min,
                    Sample.sim.is_(False), Sample.ok.is_(True),
                )
            )
            kinds = dict(
                session.execute(
                    select(Event.kind, func.count(Event.id))
                    .where(Event.ts >= since)
                    .group_by(Event.kind)
                ).all()
            )
    except Exception as exc:
        raise HTTPException(503, f"MySQL không sẵn sàng: {exc}") from exc

    splices = kinds.get("splice", 0)
    breaks = kinds.get("break", 0)
    return {
        "hours": hours,
        "samples": count,
        "avg_torque_pct": round(avg_torque, 1) if avg_torque is not None else None,
        "max_torque_pct": max_torque,
        "min_dancer": min_dancer,
        "max_speed_mpm": round(max_speed, 1) if max_speed is not None else None,
        "drained_samples": drained,
        "drained_ratio": round(drained / count * 100, 1) if count else None,
        "events": kinds,
        "splice_success_ratio": (
            round(splices / (splices + breaks) * 100, 1) if splices + breaks else None
        ),
    }


@router.get("/tags")
def tags() -> dict:
    if collector is None:
        raise HTTPException(503, "Chưa nạp cấu hình")
    devices = []
    for dev in collector.cfg.devices.values():
        items = []
        for area, group in (
            ("holding", dev.holding),
            ("input", dev.input),
            ("coil", dev.coils),
        ):
            for tag in group.values():
                items.append(
                    {
                        "key": tag.key,
                        "label": tag.label,
                        "unit": tag.unit,
                        "addr": tag.addr,
                        "area": area,
                    }
                )
        devices.append(
            {
                "name": dev.name,
                "host": dev.host,
                "port": dev.port,
                "unit_id": dev.unit_id,
                "tags": items,
            }
        )
    return {
        "poll_hz": collector.cfg.poll_hz,
        "thresholds": collector.cfg.thresholds,
        "ao_full": AO_FULL,
        "devices": devices,
    }


# ------------------------------------------------------------------ events


class EventIn(BaseModel):
    kind: str = Field(pattern="^(splice|break|note)$")
    note: str = ""


def _event_dict(e: Event) -> dict:
    return {"id": e.id, "ts": e.ts.isoformat(timespec="seconds"), "kind": e.kind, "note": e.note}


def _is_manual(note: str | None) -> bool:
    return not (note or "").startswith(AUTO_NOTE_PREFIX)


def _events_data_query(events: list[dict]):
    """Truy vấn: có mẫu thật / mẫu mô phỏng trong ±EVENT_DATA_S giây quanh từng sự kiện.

    UNION ALL, mỗi sự kiện một khoảng thời gian HẰNG (tính sẵn ở Python) để
    MySQL/MariaDB dùng index ix_samples_ts (range). Viết dạng EXISTS phụ thuộc
    e.ts thì MariaDB 10.4 quét toàn bảng samples cho từng sự kiện.
    """
    w = timedelta(seconds=EVENT_DATA_S)
    real_case = case((and_(Sample.sim.is_(False), Sample.ok.is_(True)), 1), else_=0)
    sim_case = case((Sample.sim.is_(True), 1), else_=0)
    parts = []
    for e in events:
        ts = e["ts_dt"]
        parts.append(
            select(
                literal(e["id"]).label("id"),
                func.coalesce(func.max(real_case), 0).label("has_real"),
                func.coalesce(func.max(sim_case), 0).label("has_sim"),
            ).where(Sample.ts.between(ts - w, ts + w))
        )
    if not parts:
        return None
    return parts[0] if len(parts) == 1 else union_all(*parts)


def _events_data_flags(session, events: list[dict]) -> dict[int, tuple[bool, bool]]:
    query = _events_data_query(events)
    if query is None:
        return {}
    return {r.id: (bool(r.has_real), bool(r.has_sim)) for r in session.execute(query)}


def _data_label(has_real: bool, has_sim: bool) -> str:
    return "real" if has_real else ("sim" if has_sim else "none")


@router.get("/events")
def list_events(limit: int = Query(50, ge=1, le=500)) -> dict:
    try:
        with Session() as session:
            rows = session.scalars(
                select(Event).order_by(Event.ts.desc()).limit(limit)
            ).all()
            events = [_event_dict(e) for e in rows]
            try:
                flags = _events_data_flags(
                    session, [{"id": e.id, "ts_dt": e.ts} for e in rows]
                )
                for e in events:
                    e["data"] = _data_label(*flags.get(e["id"], (False, False)))
            except Exception as exc:  # nhãn là phụ: lỗi thì vẫn trả danh sách MySQL
                log.warning("Không gắn được nhãn dữ liệu cho sự kiện: %s", exc)
                for e in events:
                    e["data"] = "unknown"
    except Exception:
        if collector is None or collector.buffer is None:
            raise HTTPException(503, "Chưa có MySQL và chưa có bộ đệm") from None
        events = []
        for e in collector.buffer.list_events(limit):
            near = collector.buffer.samples_window(
                e["ts"] - timedelta(seconds=EVENT_DATA_S), e["ts"] + timedelta(seconds=EVENT_DATA_S)
            )
            events.append(
                {"id": e["id"], "ts": e["ts"].isoformat(timespec="seconds"),
                 "kind": e["kind"], "note": e["note"],
                 "data": _data_label(any(is_real(r) for r in near), any(r.get("sim") for r in near))}
            )
    return {"events": events}


def _last_manual_event(since: datetime) -> dict | None:
    """Sự kiện nối/đứt bấm tay gần nhất kể từ `since` (MySQL, hoặc bộ đệm JSON)."""
    try:
        with Session() as session:
            ev = session.scalars(
                select(Event)
                .where(
                    Event.ts >= since,
                    Event.kind.in_(("splice", "break")),
                    or_(Event.note.is_(None), ~Event.note.startswith(AUTO_NOTE_PREFIX)),
                )
                .order_by(Event.ts.desc())
                .limit(1)
            ).first()
            return {"ts": ev.ts, "kind": ev.kind} if ev else None
    except Exception:
        if collector is None or collector.buffer is None:
            return None
        for e in collector.buffer.list_events(50):
            if e["ts"] >= since and e["kind"] in ("splice", "break") and _is_manual(e["note"]):
                return {"ts": e["ts"], "kind": e["kind"]}
        return None


@router.post("/events")
def add_event(body: EventIn) -> dict:
    note = body.note.strip()
    with _event_lock:  # kiểm tra trùng + ghi là một bước (2 lần bấm cùng lúc)
        ts = datetime.now()
        if body.kind in ("splice", "break"):
            prev = _last_manual_event(ts - timedelta(seconds=MANUAL_EVENT_GAP_S))
            if prev is not None:
                wait = MANUAL_EVENT_GAP_S - (ts - prev["ts"]).total_seconds()
                raise HTTPException(
                    409,
                    f"Vừa ghi {KIND_LABEL.get(prev['kind'], prev['kind'])} lúc "
                    f"{prev['ts']:%H:%M:%S} — bấm lại sau {max(1, math.ceil(wait))} s "
                    "(chặn bấm trùng)",
                )
            plc_ok = bool(collector and collector.live and collector.live.get("ok")
                          and not collector.live.get("sim"))
            if collector is not None and not plc_ok:
                note = f"{note} {OFFLINE_NOTE}".strip()

        event_id: int
        try:
            with Session() as session:
                event = Event(ts=ts, kind=body.kind, note=note)
                session.add(event)
                session.commit()
                session.refresh(event)
                event_id = event.id
        except Exception:
            if collector is None or collector.buffer is None:
                raise HTTPException(503, "Chưa có MySQL và chưa có bộ đệm") from None
            event_id = collector.buffer.add_event(body.kind, ts, note)["id"]

    # Bấm tay chỉ ghi sự kiện; ghi dày 500 ms/30 s chỉ do tín hiệu X10 (collector).
    return {"id": event_id, "kind": body.kind, "note": note}


def _save_period_s() -> float:
    """Nhịp lưu khi ổn định (s) — dùng làm thước đo khoảng hở dữ liệu."""
    cfg = getattr(collector, "cfg", None)
    return float(getattr(cfg, "save_period_s", 3.0) or 3.0)


def _fetch_post_s(post: int) -> int:
    """Số giây cần nạp sau sự kiện: đủ mốc 30 s + một nhịp lưu dài nhất + 3 s dư."""
    cfg = getattr(collector, "cfg", None)
    period = max(float(getattr(cfg, "save_period_s", 3.0) or 3.0),
                 float(getattr(cfg, "burst_period_s", 1.0) or 1.0))
    return max(post, int(math.ceil(POST_CHECK_S + period)) + 3)


def _post_check(rows: list[dict], event_ts: datetime, kind: str = "splice") -> dict:
    """Kiểm tra tốc độ sau sự kiện, chỉ trên mẫu PLC thật.

    - Nối: quy trình — sau khi ấn nối, nếu đứt thì ≤ 30 s tốc độ về 0.
    - Đứt: tốc độ phải về 0 trong 30 s sau lúc ghi, nếu không → chưa xác nhận đứt.
    """
    rows = [r for r in rows if is_real(r)]
    after = [r for r in rows if r["ts"] >= event_ts]
    if not rows:
        return {"verdict": "no_real_data",
                "text": "Không có dữ liệu PLC thật quanh sự kiện (đang mô phỏng / mất PLC)"}
    if not after:
        return {"verdict": "no_data", "text": "Không có dữ liệu PLC thật sau thời điểm sự kiện"}

    horizon = event_ts + timedelta(seconds=POST_CHECK_S)
    in30 = [r for r in after if r["ts"] <= horizon]
    speed30 = next((r["speed_mpm"] for r in reversed(in30) if r["speed_mpm"] is not None), None)
    # Đủ 30 s dữ liệu khi đã có ít nhất một mẫu thật ở/sau mốc 30 s (nhịp lưu 3 s nên
    # mẫu có thể rơi lệch pha, không đòi mẫu cuối cùng trùng mốc).
    covered = any(r["ts"] >= horizon for r in after)
    save_p = _save_period_s()
    # Khoảng hở lớn nhất giữa các mẫu thật trong [sự kiện, mẫu đầu tiên ≥ mốc 30 s].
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
    prev_s = 0.0  # giây của mẫu thật liền trước mẫu tốc độ 0 đầu tiên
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
        # Nhịp lưu 3 s: máy về 0 giữa mẫu trước mốc và mẫu sau mốc 30 s → không
        # biết được về 0 trước hay sau mốc, không kết luận "quá 30 s".
        verdict = "zero_near_limit"
        text_ = (f"Tốc độ về 0 trong khoảng {prev_s:.0f}–{time_to_zero:.0f} s (nhịp lưu "
                 f"{_save_period_s():.0f} s) — không xác định được có quá {POST_CHECK_S:.0f} s không")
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
    elif hole_s > 2 * save_p:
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
    return {
        "verdict": verdict,
        "text": text_,
        "time_to_zero_s": time_to_zero,
        "speed_at_30s": speed30,
        "limit_s": POST_CHECK_S,
    }


def _nearest(rows: list[dict], ts: datetime) -> dict | None:
    return min(rows, key=lambda r: abs((r["ts"] - ts).total_seconds())) if rows else None


def _split(event: dict, rows: list[dict], post: int) -> tuple[list[dict], list[dict], dict]:
    """→ (mẫu thật trong cửa sổ hiển thị, mẫu thật cho kiểm tra 30 s, chất lượng dữ liệu)."""
    end = event["ts_dt"] + timedelta(seconds=post)
    shown = [r for r in rows if r["ts"] <= end]
    return [r for r in shown if is_real(r)], [r for r in rows if is_real(r)], data_quality(shown)


DANCER_RULES = ("dancer_min", "dancer_splice_low")


def _anomalies(event: dict, real: list[dict]) -> list[dict]:
    """Luật bất thường cho một cửa sổ; sự kiện nối thì mốc sự kiện cũng tính là lúc nối."""
    if not real:
        return []
    thr = collector.cfg.thresholds if collector else {}
    splice_at = event["ts_dt"] if event.get("kind") == "splice" else None
    return detect_anomalies(real, thr, splice_at=splice_at)


def _build_window(event: dict, rows: list[dict], pre: int, post: int) -> dict:
    real, check_rows, quality = _split(event, rows, post)
    points = [_point_dict(r) for r in real]
    at = _nearest(real, event["ts_dt"])

    def _mx(attr):
        vals = [r[attr] for r in real if r.get(attr) is not None]
        return max(vals) if vals else None

    def _mn(attr):
        vals = [r[attr] for r in real if r.get(attr) is not None]
        return min(vals) if vals else None

    min_dancer = _mn("dancer_pos")
    # Cùng luật với tab bất thường: khi nối, xe con tụt dưới 1500 là bình thường.
    dancer_low = any(a["rule"] in DANCER_RULES for a in _anomalies(event, real))
    return {
        "event": {
            "id": event["id"],
            "ts": event["ts_dt"].isoformat(timespec="seconds"),
            "kind": event["kind"],
            "note": event["note"],
        },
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
            "min_dancer_pos": min_dancer,
            "max_dancer_pos": _mx("dancer_pos"),
            "max_speed_mpm": _mx("speed_mpm"),
            "dancer_hit_min": dancer_low,
        },
        "post_check": _post_check(check_rows, event["ts_dt"], event["kind"]),
        "points": points,
    }


def _load_event(event_id: int, pre: int, post: int) -> tuple[dict, list[dict]]:
    """Nạp một sự kiện + các mẫu xung quanh (từ MySQL hoặc bộ đệm JSON).

    Luôn nạp quá mốc POST_CHECK_S một nhịp lưu để kiểm tra 30 s đủ dữ liệu.
    """
    fetch_post = _fetch_post_s(post)
    if event_id < 0:  # sự kiện nằm trong bộ đệm JSON (id âm)
        if collector is None or collector.buffer is None:
            raise HTTPException(503, "Chưa có bộ đệm") from None
        ev = collector.buffer.get_event(event_id)
        if ev is None:
            raise HTTPException(404, "Không có sự kiện này")
        event = {**ev, "ts_dt": ev["ts"]}
        rows = collector.buffer.samples_window(
            ev["ts"] - timedelta(seconds=pre), ev["ts"] + timedelta(seconds=fetch_post)
        )
        return event, rows

    try:
        with Session() as session:
            ev = session.get(Event, event_id)
            if ev is None:
                raise HTTPException(404, "Không có sự kiện này")
            event = {"id": ev.id, "ts_dt": ev.ts, "kind": ev.kind, "note": ev.note}
            rows = [
                _row_from_sample(s)
                for s in session.scalars(
                    select(Sample)
                    .where(
                        Sample.ts >= ev.ts - timedelta(seconds=pre),
                        Sample.ts <= ev.ts + timedelta(seconds=fetch_post),
                    )
                    .order_by(Sample.ts, Sample.id)
                ).all()
            ]
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, f"MySQL không sẵn sàng: {exc}") from exc
    return event, rows


@router.get("/events/{event_id}/window")
def event_window(
    event_id: int,
    pre: int = Query(10, ge=1, le=120),
    post: int = Query(15, ge=1, le=300),
) -> dict:
    """Dữ liệu ±giây quanh một sự kiện + kiểm tra 30 s tốc độ về 0 (chỉ số PLC thật)."""
    event, rows = _load_event(event_id, pre, post)
    return _build_window(event, rows, pre, post)


@router.get("/events/{event_id}/anomalies")
def event_anomalies(
    event_id: int,
    pre: int = Query(10, ge=1, le=120),
    post: int = Query(15, ge=1, le=300),
) -> dict:
    """Các điểm bất thường quanh một sự kiện, kèm lý do từng điểm (chỉ số PLC thật)."""
    event, rows = _load_event(event_id, pre, post)
    real, check_rows, quality = _split(event, rows, post)
    anomalies = _anomalies(event, real)
    levels = {"serious": 0, "warning": 1, "info": 2}
    anomalies.sort(key=lambda a: (a["ts"], levels.get(a["level"], 3)))
    at = _nearest(real, event["ts_dt"])
    return {
        "event": {
            "id": event["id"],
            "ts": event["ts_dt"].isoformat(timespec="seconds"),
            "kind": event["kind"],
            "note": event["note"],
        },
        "count": len(real),
        "data_quality": quality,
        "total": len(anomalies),
        "anomalies": anomalies,
        "post_check": _post_check(check_rows, event["ts_dt"], event["kind"]),
        "at": _point_dict(at) if at else None,
    }
