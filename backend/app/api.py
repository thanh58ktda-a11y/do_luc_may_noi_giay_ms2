"""REST API cho giao diện."""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from . import db
from .analysis import DIGITAL_KEYS, SIGNAL_KEYS
from .config import get_settings
from .db import Session
from .models import Event, Sample

router = APIRouter(prefix="/api")
settings = get_settings()
collector = None  # gán từ main.set_collector

# Thang ngõ ra analog: 8191 counts = 10 V (suy ra từ R3907=1100 ↔ AI1=1,341 V ↔ 201 rpm).
AO_FULL = 8191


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
        "speed_mpm": s.speed_mpm,
        "dancer_pos": s.dancer_pos,
        "diameter_mm": s.diameter_mm,
        "torque_pct": s.torque_pct,
        "p_out": s.p_out,
        "pid_out": s.pid_out,
        "base_out": s.base_out,
        "out_vl": s.out_vl,
        "brake_a": s.brake_a,
        "brake_b": s.brake_b,
        "torque_ao": s.torque_ao,
        "speed_ao": s.speed_ao,
        "splice_sig": s.splice_sig,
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
    try:
        with Session() as session:
            rows = session.scalars(
                select(Sample).where(Sample.ts >= since).order_by(Sample.ts)
            ).all()
    except Exception as exc:
        raise HTTPException(503, f"MySQL không sẵn sàng: {exc}") from exc

    step = max(1, len(rows) // max_points)
    return {
        "minutes": minutes,
        "count": len(rows),
        "step": step,
        "points": [_point(r) for r in rows[::step]],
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


class EventIn(BaseModel):
    kind: str = Field(pattern="^(splice|break|note)$")
    note: str = ""


@router.get("/events")
def list_events(limit: int = Query(50, ge=1, le=500)) -> dict:
    try:
        with Session() as session:
            rows = session.scalars(
                select(Event).order_by(Event.ts.desc()).limit(limit)
            ).all()
    except Exception as exc:
        raise HTTPException(503, f"MySQL không sẵn sàng: {exc}") from exc
    return {
        "events": [
            {"id": e.id, "ts": e.ts.isoformat(timespec="seconds"), "kind": e.kind, "note": e.note}
            for e in rows
        ]
    }


@router.post("/events")
def add_event(body: EventIn) -> dict:
    event = Event(ts=datetime.now(), kind=body.kind, note=body.note)
    try:
        with Session() as session:
            session.add(event)
            session.commit()
            session.refresh(event)
    except Exception as exc:
        raise HTTPException(503, f"MySQL không sẵn sàng: {exc}") from exc

    queued = 0
    if collector is not None and body.kind in ("splice", "break"):
        queued = collector.trigger_burst()
    return {"id": event.id, "kind": event.kind, "queued_samples": queued}


@router.get("/events/{event_id}/window")
def event_window(
    event_id: int,
    pre: int = Query(10, ge=1, le=120),
    post: int = Query(15, ge=1, le=300),
) -> dict:
    """Dữ liệu ±giây quanh một lần nối: trả lời "lúc nối lực căng thế nào"."""
    try:
        with Session() as session:
            event = session.get(Event, event_id)
            if event is None:
                raise HTTPException(404, "Không có sự kiện này")
            rows = session.scalars(
                select(Sample)
                .where(
                    Sample.ts >= event.ts - timedelta(seconds=pre),
                    Sample.ts <= event.ts + timedelta(seconds=post),
                )
                .order_by(Sample.ts)
            ).all()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, f"MySQL không sẵn sàng: {exc}") from exc

    points = [_point(r) for r in rows]
    at = min(rows, key=lambda r: abs((r.ts - event.ts).total_seconds())) if rows else None

    def _mx(attr):
        vals = [getattr(r, attr) for r in rows if getattr(r, attr) is not None]
        return max(vals) if vals else None

    def _mn(attr):
        vals = [getattr(r, attr) for r in rows if getattr(r, attr) is not None]
        return min(vals) if vals else None

    return {
        "event": {
            "id": event.id,
            "ts": event.ts.isoformat(timespec="seconds"),
            "kind": event.kind,
            "note": event.note,
        },
        "pre_s": pre,
        "post_s": post,
        "count": len(rows),
        "at": _point(at) if at else None,
        "summary": {
            "max_torque_pct": _mx("torque_pct"),
            "max_pid_out": _mx("pid_out"),
            "max_brake_a": _mx("brake_a"),
            "max_brake_b": _mx("brake_b"),
            "max_torque_ao": _mx("torque_ao"),
            "min_dancer_pos": _mn("dancer_pos"),
            "max_dancer_pos": _mx("dancer_pos"),
        },
        "points": points,
    }
