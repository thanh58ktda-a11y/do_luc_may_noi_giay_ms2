"""REST API cho giao diện."""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from . import db
from .analysis import DIGITAL_KEYS, SIGNAL_KEYS, detect_anomalies
from .config import get_settings
from .db import Session
from .models import Event, Sample

router = APIRouter(prefix="/api")
settings = get_settings()
collector = None  # gán từ main.set_collector

# Thang ngõ ra analog: 8191 counts = 10 V (suy ra từ R3907=1100 ↔ AI1=1,341 V ↔ 201 rpm).
AO_FULL = 8191
ZERO_SPEED_MPM = 5.0  # coi là "máy đã dừng" khi tốc độ ≤ giá trị này
POST_CHECK_S = 30.0  # quy trình: sau khi ấn nối, nếu đứt thì ≤ 30 s máy về 0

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
        "sim": s.sim,
        "is_burst": s.is_burst,
    }


@router.get("/health")
def health() -> dict:
    return {
        "db": db.db_alive(),
        "collecting": bool(collector and collector.live),
        "burst": bool(collector and collector.burst_active),
        "simulate": settings.simulate,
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
                select(Sample).where(Sample.ts >= since).order_by(Sample.ts)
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
                ).where(Sample.ts >= since)
            ).one()
            drained = session.scalar(
                select(func.count(Sample.id)).where(
                    Sample.ts >= since, Sample.dancer_pos <= dancer_min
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


@router.get("/events")
def list_events(limit: int = Query(50, ge=1, le=500)) -> dict:
    try:
        with Session() as session:
            rows = session.scalars(
                select(Event).order_by(Event.ts.desc()).limit(limit)
            ).all()
        events = [_event_dict(e) for e in rows]
    except Exception:
        if collector is None or collector.buffer is None:
            raise HTTPException(503, "Chưa có MySQL và chưa có bộ đệm") from None
        events = [
            {"id": e["id"], "ts": e["ts"].isoformat(timespec="seconds"),
             "kind": e["kind"], "note": e["note"]}
            for e in collector.buffer.list_events(limit)
        ]
    return {"events": events}


@router.post("/events")
def add_event(body: EventIn) -> dict:
    ts = datetime.now()
    event_id: int
    try:
        with Session() as session:
            event = Event(ts=ts, kind=body.kind, note=body.note)
            session.add(event)
            session.commit()
            session.refresh(event)
            event_id = event.id
    except Exception:
        if collector is None or collector.buffer is None:
            raise HTTPException(503, "Chưa có MySQL và chưa có bộ đệm") from None
        event_id = collector.buffer.add_event(body.kind, ts, body.note)["id"]

    queued = 0
    if collector is not None and body.kind in ("splice", "break"):
        queued = collector.trigger_burst()
    return {"id": event_id, "kind": body.kind, "queued_samples": queued}


def _post_check(rows: list[dict], event_ts: datetime) -> dict:
    """Kiểm tra quy trình: sau khi ấn nối, nếu đứt thì ≤ 30 s tốc độ về 0."""
    after = [r for r in rows if r["ts"] >= event_ts]
    if not after:
        return {"verdict": "no_data", "text": "Không có dữ liệu sau thời điểm nối"}

    horizon = event_ts + timedelta(seconds=POST_CHECK_S)
    in30 = [r for r in after if r["ts"] <= horizon]
    speed30 = next((r["speed_mpm"] for r in reversed(in30) if r["speed_mpm"] is not None), None)

    time_to_zero = None
    for r in after:
        sp = r["speed_mpm"]
        if sp is not None and sp <= ZERO_SPEED_MPM:
            time_to_zero = (r["ts"] - event_ts).total_seconds()
            break

    if time_to_zero is not None and time_to_zero <= POST_CHECK_S:
        verdict, text = "ok_zero", f"Tốc độ về 0 sau {time_to_zero:.0f} s (đạt yêu cầu ≤ 30 s)"
    elif time_to_zero is not None:
        verdict, text = "late_zero", f"Tốc độ về 0 sau {time_to_zero:.0f} s — quá 30 s theo quy trình"
    elif speed30 is not None and speed30 <= ZERO_SPEED_MPM:
        verdict, text = "ok_zero", f"Tốc độ về 0 trong vòng {POST_CHECK_S:.0f} s"
    elif speed30 is not None:
        verdict, text = "still_running", (
            f"Sau {POST_CHECK_S:.0f} s máy vẫn chạy {speed30:.0f} m/phút "
            "(nối thành công hoặc chưa xử lý dừng)"
        )
    else:
        verdict, text = "no_data", "Không có số tốc độ sau thời điểm nối"
    return {
        "verdict": verdict,
        "text": text,
        "time_to_zero_s": time_to_zero,
        "speed_at_30s": speed30,
        "limit_s": POST_CHECK_S,
    }


def _build_window(event: dict, rows: list[dict], pre: int, post: int) -> dict:
    points = [_point_dict(r) for r in rows]
    at = min(rows, key=lambda r: abs((r["ts"] - event["ts_dt"]).total_seconds())) if rows else None

    def _mx(attr):
        vals = [r[attr] for r in rows if r.get(attr) is not None]
        return max(vals) if vals else None

    def _mn(attr):
        vals = [r[attr] for r in rows if r.get(attr) is not None]
        return min(vals) if vals else None

    dancer_min = collector.cfg.thresholds["dancer_min"] if collector else 1500.0
    min_dancer = _mn("dancer_pos")
    return {
        "event": {
            "id": event["id"],
            "ts": event["ts_dt"].isoformat(timespec="seconds"),
            "kind": event["kind"],
            "note": event["note"],
        },
        "pre_s": pre,
        "post_s": post,
        "count": len(rows),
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
            "dancer_hit_min": min_dancer is not None and min_dancer <= dancer_min,
        },
        "post_check": _post_check(rows, event["ts_dt"]),
        "points": points,
    }


def _load_event(event_id: int, pre: int, post: int) -> tuple[dict, list[dict]]:
    """Nạp một sự kiện + các mẫu xung quanh (từ MySQL hoặc bộ đệm JSON)."""
    if event_id < 0:  # sự kiện nằm trong bộ đệm JSON (id âm)
        if collector is None or collector.buffer is None:
            raise HTTPException(503, "Chưa có bộ đệm") from None
        ev = collector.buffer.get_event(event_id)
        if ev is None:
            raise HTTPException(404, "Không có sự kiện này")
        event = {**ev, "ts_dt": ev["ts"]}
        rows = collector.buffer.samples_window(
            ev["ts"] - timedelta(seconds=pre), ev["ts"] + timedelta(seconds=post)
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
                        Sample.ts <= ev.ts + timedelta(seconds=post),
                    )
                    .order_by(Sample.ts)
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
    """Dữ liệu ±giây quanh một lần nối + kiểm tra 30 s tốc độ về 0."""
    event, rows = _load_event(event_id, pre, post)
    return _build_window(event, rows, pre, post)


@router.get("/events/{event_id}/anomalies")
def event_anomalies(
    event_id: int,
    pre: int = Query(10, ge=1, le=120),
    post: int = Query(15, ge=1, le=300),
) -> dict:
    """Các điểm bất thường quanh một lần nối, kèm lý do từng điểm."""
    event, rows = _load_event(event_id, pre, post)
    thr = collector.cfg.thresholds if collector else {}
    anomalies = detect_anomalies(rows, thr)
    levels = {"serious": 0, "warning": 1, "info": 2}
    anomalies.sort(key=lambda a: (a["ts"], levels.get(a["level"], 3)))
    return {
        "event": {
            "id": event["id"],
            "ts": event["ts_dt"].isoformat(timespec="seconds"),
            "kind": event["kind"],
            "note": event["note"],
        },
        "count": len(rows),
        "total": len(anomalies),
        "anomalies": anomalies,
        "post_check": _post_check(rows, event["ts_dt"]),
        "at": _point_dict(
            min(rows, key=lambda r: abs((r["ts"] - event["ts_dt"]).total_seconds()))
        ) if rows else None,
    }
