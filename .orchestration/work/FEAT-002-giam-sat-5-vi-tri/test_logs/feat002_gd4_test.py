"""FEAT-002 GĐ4 — kiểm thử chấm lần nối (plan_gd4.md §7 + §7b + §7c).

Hai chế độ (chạy 2 tiến trình riêng vì DB lấy từ biến môi trường lúc import):
  real   : DB thật, CHỈ ĐỌC. Chấm (không ghi) mọi sự kiện, so với baseline lưu TRƯỚC khi gom code
           (test_logs/baseline_brake, 105 sự kiện) + 2 thay đổi luật phanh đã biết (#49, #52).
           In bảng kết quả theo máy để anh Dũng đối chiếu.
  testdb : DB thử paper_tension_test (DB_NAME=paper_tension_test). Chạy feat002_up + gd4_up,
           kiểm luồng chấm / API, rồi gd4_down + feat002_down trả DB thử về như cũ.

  PYTHONPATH=backend .venv/Scripts/python.exe <file> real
  DB_NAME=paper_tension_test PYTHONPATH=backend .venv/Scripts/python.exe <file> testdb
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
MODE = sys.argv[1] if len(sys.argv) > 1 else "real"

from fastapi import HTTPException  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import analysis, api, checks  # noqa: E402
from app.db import engine  # noqa: E402
from app.tags import load_config  # noqa: E402

fails: list[str] = []


def check(name, ok, info=""):
    print(("ĐẠT " if ok else "HỎNG"), name, info)
    if not ok:
        fails.append(name)


class StubMC:
    def __init__(self, code, spec):
        self.code, self.spec = code, spec


class StubHub:
    def __init__(self, cfg):
        self.cfg = cfg
        self.machines = {c: StubMC(c, s) for c, s in cfg.machines.items()}
        self.checker = None
        self.buffer = None

    def get(self, code):
        return self.machines.get((code or "").upper())


cfg = load_config()
hub = StubHub(cfg)
api.set_collector(hub)
CHK = checks.SpliceChecker(engine, ready_fn=lambda: True, splice_days=cfg.splice_days, api_mod=api)
hub.checker = CHK

# ---------------------------------------------------------------- mã nguồn luật ↔ RULES_VER
SRC_FILE = HERE / "rules_src.sha"
src = hashlib.sha1(b"".join((ROOT / "backend/app" / f).read_bytes()
                            for f in ("analysis.py", "checks.py"))).hexdigest()
if MODE == "real":
    saved = json.loads(SRC_FILE.read_text()) if SRC_FILE.exists() else None
    if saved is None or os.environ.get("UPDATE_RULES_SHA"):
        SRC_FILE.write_text(json.dumps({"rules_ver": analysis.RULES_VER, "sha": src}))
        print(f"(ghi rules_src.sha: {analysis.RULES_VER} {src[:10]})")
    else:
        check("S1 sửa analysis.py/checks.py thì phải tăng RULES_VER",
              saved["sha"] == src or saved["rules_ver"] != analysis.RULES_VER,
              f"lưu {saved['rules_ver']}/{saved['sha'][:10]} · hiện {analysis.RULES_VER}/{src[:10]} "
              "(đã tăng RULES_VER thì chạy lại với UPDATE_RULES_SHA=1)")


def is_auto(ev):
    return ev["kind"] == "splice" and (ev["note"] or "").startswith(analysis.AUTO_NOTE_PREFIX)


# ======================================================================= GOLDEN (hàm thuần, không DB)
if MODE == "real":
    T0 = datetime(2026, 12, 9, 10, 0, 0)

    def rep_of(real_s=None, anomalies=(), post="still_running", step=0.5):
        secs = real_s if real_s is not None else [i * step for i in range(int(-10 / step), int(15 / step) + 1)]
        real = [{"ts": T0 + timedelta(seconds=s), "dancer_pos": 2000 - (100 if s == 3 else 0)} for s in secs]
        return {"event": {"id": 1, "machine": "SC", "ts_dt": T0, "kind": "splice", "note": "Tự động:"},
                "real": real, "anomalies": [{"rule": r, "level": lv} for r, lv in anomalies],
                "post_check": {"verdict": post, "speed_at_30s": 150}}

    G = lambda rep: checks.grade(rep, 10, 15)["verdict"]  # noqa: E731
    S, W = ("x_serious", "serious"), ("x_warn", "warning")
    cases = [
        ("G1 không có gì → normal", rep_of(), "normal"),
        ("G2 chỉ cảnh báo → warning", rep_of(anomalies=[W]), "warning"),
        ("G3 có nghiêm trọng → abnormal", rep_of(anomalies=[W, S]), "abnormal"),
        ("G4 máy dừng ≤30 s thắng bất thường → stopped", rep_of(anomalies=[S], post="ok_zero"), "stopped"),
        ("G5 zero_near_limit → stopped", rep_of(post="zero_near_limit"), "stopped"),
        ("G6 late_zero → stopped", rep_of(post="late_zero"), "stopped"),
        ("G7 thiếu dữ liệu thắng tất cả", rep_of(anomalies=[S], post="gap"), "no_data"),
        ("G8 không có mẫu → no_data", rep_of(real_s=[]), "no_data"),
        ("G9 post pending → no_data (kiểm toán #2)", rep_of(post="pending"), "no_data"),
        ("G10 khe hở 6,5 s trong cửa sổ → no_data", rep_of(real_s=[-10, -5, 1.5, 8, 15]), "no_data"),
        ("G11 khe hở đúng 6 s → không phải no_data", rep_of(real_s=[-10, -4, 2, 8, 14, 15]), "normal"),
        ("G12 thiếu đầu cửa sổ (mẫu đầu ở −3 s) → no_data", rep_of(real_s=[-3, 0, 5, 10, 15]), "no_data"),
    ]
    for name, rep, exp in cases:
        got = G(rep)
        check(name, got == exp, f"{got} (kỳ vọng {exp})")
    g = checks.grade(rep_of(anomalies=[S], post="ok_zero"), 10, 15)
    check("G13 stopped thêm mã stop_after_splice, giữ luật gốc",
          g["rules"] == "stop_after_splice,x_serious" and g["min_dancer"] == 1900, g)
    # mã nguồn api.py đổi → code_signature đổi (kiểm toán #3)
    sig0 = checks.code_signature(api)
    orig = api._post_check
    try:
        checks._code_sig = None

        def _post_check(rows, event_ts, kind="splice"):  # bản khác
            return orig(rows, event_ts, kind)

        api._post_check = _post_check
        sig1 = checks.code_signature(api)
    finally:
        api._post_check = orig
        checks._code_sig = None
    check("G14 sửa hàm kiểm tra 30 s trong api.py → phiên bản chấm đổi", sig0 != sig1)
    v_a = checks.rules_ver({"x": 1}, 1.0, {}, "s")
    orig_round = checks.ROUND_S
    checks.ROUND_S = 99.0
    v_b = checks.rules_ver({"x": 1}, 1.0, {}, "s")
    checks.ROUND_S = orig_round
    check("G15 đổi hằng số điều phối (ROUND_S) → KHÔNG chấm lại", v_a == v_b)


# ======================================================================= REAL (chỉ đọc)
if MODE == "real":
    base = HERE / "baseline_brake"
    BRAKE_FIX = {49: {"drop": {"brake_sat_A", "brake_jump"}, "add": Counter({"brake_range_A": 2})},
                 52: {"drop": {"brake_sat_A", "brake_jump"}, "add": Counter({"brake_range_A": 1})}}
    DELETED = {69, 1, 2, 3, 4, 6, 11, 12, 13, 14, 15, 17, 18, 19, *range(21, 39)}
    mism, table, rows = [], defaultdict(Counter), []
    files = sorted(base.glob("ev*.json"), key=lambda f: int(f.stem[2:]))
    for f in files:
        old = json.loads(f.read_text(encoding="utf-8"))
        eid = old["event"]["id"]
        try:
            rep = api.event_report(eid, api.CHECK_PRE_S, api.CHECK_POST_S, db_only=True)
        except HTTPException as exc:
            if exc.status_code == 404 and eid in DELETED:  # #69 (C6) + 31 sự kiện mô phỏng (anh duyệt xoá)
                continue
            raise
        exp = Counter((a["rule"], a["level"]) for a in old["anomalies"])
        if eid in BRAKE_FIX:
            fx = BRAKE_FIX[eid]
            exp = Counter({k: v for k, v in exp.items() if k[0] not in fx["drop"]})
            exp.update({(r, "serious"): n for r, n in fx["add"].items()})
        got = Counter((a["rule"], a["level"]) for a in rep["anomalies"])
        if exp != got:
            mism.append((eid, dict(exp - got), dict(got - exp)))
        g = checks.grade(rep, api.CHECK_PRE_S, api.CHECK_POST_S)
        ev = rep["event"]
        status = g["verdict"] if is_auto(ev) else "manual"
        table[ev["machine"]][status] += 1
        rows.append((eid, ev["machine"], ev["ts_dt"], status, g["rules"], g["post_check"]))
        if eid == 49 or eid == 52:
            check(f"R2 #{eid}: bất thường vì phanh A vượt dải",
                  g["verdict"] == "abnormal" and "brake_range_A" in g["rules"], g)
    check(f"R1 luật bất thường của {len(rows)} sự kiện còn trên DB trùng baseline (trước khi gom code) + 2 sửa phanh",
          not mism and len(files) == 105 and len(rows) == 105 - len(DELETED), mism[:5])
    # (#15 → #16 "đứt": dữ liệu thật cho thấy máy VẪN chạy sau 30 s — #16 là break_unconfirmed —
    #  nên #15 không phải "máy dừng". Kiểm tính nhất quán thay vì một sự kiện cố định.)
    bad3 = [r for r in rows if r[3] not in ("manual", "no_data")
            and ((r[3] == "stopped") != (r[5] in checks.STOP_POST) or (r[3] == "stopped") != ("stop_after_splice" in r[4]))]
    stops = sorted(r[0] for r in rows if r[3] == "stopped")
    check("R3 'máy dừng sau nối' ⇔ kiểm tra 30 s thấy máy dừng (ok_zero/zero_near_limit/late_zero)",
          not bad3, bad3[:3])
    check("R3a danh sách 'máy dừng sau nối' (id ≤ 105) = #59, #92, #102, #104 (kiểm toán đã tính tay)",
          stops == [59, 92, 102, 104], stops)
    r15 = next((r for r in rows if r[0] == 15), None)
    check("R3b #15 (sự kiện mô phỏng) đã xoá khỏi DB", r15 is None, r15)
    sc = table.get("SC", Counter())
    check("R4 bảng SC sau khi xoá mô phỏng = 26/1/2/1/1/14 (kiểm toán tính tay)",
          [sc[k] for k in ("normal", "warning", "abnormal", "stopped", "no_data", "manual")] == [26, 1, 2, 1, 1, 14],
          dict(sc))
    print("\nBảng đối chiếu theo máy (sự kiện id 1–105, trừ #69 và 31 sự kiện mô phỏng đã xoá):")
    cols = ["normal", "warning", "abnormal", "stopped", "no_data", "manual"]
    print("  máy | " + " | ".join(cols) + " | tổng")
    for m in ("GM", "SB", "MB", "SC", "MC"):
        c = table.get(m, Counter())
        print(f"  {m}  | " + " | ".join(f"{c[k]:>{len(k)}}" for k in cols) + f" | {sum(c.values())}")
    print("\nChi tiết sự kiện không 'normal':")
    for eid, m, ts, st, rules, pc in rows:
        if st not in ("normal",):
            print(f"  #{eid:<4} {m} {ts:%d/%m %H:%M:%S} {st:<9} post={pc} rules={rules}")

# ======================================================================= TESTDB
if MODE == "testdb":
    assert engine.url.database == "paper_tension_test", engine.url.database
    PY = sys.executable
    RUN = [PY, str(ROOT / "backend/migrations/run.py")]

    def mig(name):
        r = subprocess.run(RUN + [str(ROOT / "backend/migrations" / name), "--db", "paper_tension_test"],
                           capture_output=True, text=True, encoding="utf-8")
        ok = r.returncode == 0
        if not ok:
            print(r.stdout[-800:], r.stderr[-800:])
        return ok

    def q(sql, **kw):
        with engine.begin() as c:
            return c.execute(text(sql), kw)

    check("T0 chạy feat002_up.sql trên DB thử", mig("feat002_up.sql"))
    try:
        # T1 chưa có bảng GĐ4: luồng chấm ngủ, không ném lỗi, không đụng gì khác
        w = CHK.run_once()
        check("T1 thiếu bảng → luồng chấm 'missing', chờ 60 s", CHK.status["state"] == "missing" and w == 60.0,
              CHK.status)
        try:
            api.list_splice_checks("ALL", None, None, None, 500)
            check("T1b API /splice-checks khi thiếu bảng → 503", False)
        except HTTPException as exc:
            check("T1b API /splice-checks khi thiếu bảng → 503", exc.status_code == 503, exc.detail)

        check("T2 chạy feat002_gd4_up.sql", mig("feat002_gd4_up.sql"))
        check("T2b chạy lại gd4_up lần 2 không lỗi (IF NOT EXISTS)", mig("feat002_gd4_up.sql"))

        # T3 dữ liệu chưa lên DB hết → chờ
        CHK.ready_fn = lambda: False
        CHK.run_once()
        n = q("SELECT COUNT(*) FROM splice_checks").scalar()
        check("T3 bộ đệm chưa đẩy xong → không chấm", CHK.status["state"] == "waiting" and n == 0, (CHK.status, n))
        CHK.ready_fn = lambda: True

        # T4 chấm toàn bộ: chỉ nối X10
        n_auto = q("SELECT COUNT(*) FROM events WHERE kind='splice' AND note LIKE 'Tự động:%'").scalar()
        for _ in range(10):
            CHK.run_once()
            if CHK.status["pending_new"] == 0:
                break
        n_chk = q("SELECT COUNT(*) FROM splice_checks").scalar()
        n_bad = q("SELECT COUNT(*) FROM splice_checks c JOIN events e ON e.id=c.event_id "
                  "WHERE NOT (e.kind='splice' AND e.note LIKE 'Tự động:%')").scalar()
        check("T4 mỗi lần nối X10 đúng 1 dòng chấm, không chấm sự kiện bấm tay",
              n_chk == n_auto and n_bad == 0 and n_auto > 0, f"X10 {n_auto} · dòng chấm {n_chk} · sai loại {n_bad}")
        dist = dict(q("SELECT verdict, COUNT(*) FROM splice_checks GROUP BY verdict").all())
        print("     phân bố kết quả DB thử:", dist)

        # T5 ghi trùng (2 backend / chấm lại) → upsert, không lỗi
        eid = q("SELECT event_id FROM splice_checks ORDER BY event_id LIMIT 1").scalar()
        ver = CHK.versions(list(hub.machines))[0]["SC"]
        CHK.check_event(eid, ver, True)
        CHK.check_event(eid, ver, True)
        check("T5 chấm 1 sự kiện 2 lần → vẫn 1 dòng", q("SELECT COUNT(*) FROM splice_checks WHERE event_id=:e",
                                                          e=eid).scalar() == 1)

        # T6 đổi ngưỡng 1 máy → chỉ phiên bản máy đó đổi
        per0, _ = CHK.versions(list(hub.machines))
        hub.machines["GM"].spec.thresholds = {**hub.machines["GM"].spec.thresholds, "dancer_min": 1234.0}
        per1, _ = CHK.versions(list(hub.machines))
        changed = [m for m in per0 if per0[m] != per1[m]]
        check("T6 đổi ngưỡng GM → chỉ rules_ver của GM đổi", changed == ["GM"], changed)

        # T7 đổi RULES_VER + có lần nối mới → lần nối mới được chấm ngay vòng đầu (ưu tiên)
        src_ev = q("SELECT id, machine, ts FROM events WHERE kind='splice' AND note LIKE 'Tự động:%' "
                   "ORDER BY ts DESC LIMIT 1").one()
        new_ts = src_ev.ts + timedelta(milliseconds=7)
        q("INSERT INTO events (machine, ts, kind, note) VALUES (:m, :t, 'splice', 'Tự động: X10 = 1 (test GĐ4)')",
          m=src_ev.machine, t=new_ts)
        new_id = q("SELECT id FROM events WHERE note='Tự động: X10 = 1 (test GĐ4)'").scalar()
        old_ver = analysis.RULES_VER
        analysis.RULES_VER = "test.T7"
        try:
            CHK.run_once()
            got_new = q("SELECT rules_ver FROM splice_checks WHERE event_id=:e", e=new_id).scalar()
            n_rechecked = q("SELECT COUNT(*) FROM splice_checks WHERE rules_ver LIKE 'test.T7-%'").scalar()
            check("T7 lần nối mới chấm ngay vòng đầu dù đang chấm lại hàng loạt",
                  got_new is not None and got_new.startswith("test.T7-"), got_new)
            check("T7b vòng đầu chấm lại ≤ 20 dòng cũ", n_rechecked - 1 <= checks.RECHECK_PER_ROUND, n_rechecked)
            for _ in range(20):
                CHK.run_once()
                if CHK.status["pending_recheck"] == 0:
                    break
            left = q("SELECT COUNT(*) FROM splice_checks WHERE rules_ver NOT LIKE 'test.T7-%'").scalar()
            check("T7c sau vài vòng mọi dòng đã theo luật mới", left == 0, left)

            # T8 (C4) chấm lại ra no_data vì mẫu hết hạn → giữ kết quả cũ
            analysis.RULES_VER = "test.T8"
            keep_id = q("SELECT event_id FROM splice_checks WHERE verdict <> 'no_data' ORDER BY event_id "
                        "LIMIT 1").scalar()
            before = q("SELECT verdict, rules_ver FROM splice_checks WHERE event_id=:e", e=keep_id).one()
            real_report = api.event_report

            def expired(event_id, *a, **k):
                rep = real_report(event_id, *a, **k)
                if event_id == keep_id:
                    rep = {**rep, "real": [], "anomalies": [], "post_check": {"verdict": "no_real_data"}}
                return rep

            api.event_report = expired
            try:
                ver8 = CHK.versions(list(hub.machines))[0]
                mach = q("SELECT machine FROM events WHERE id=:e", e=keep_id).scalar()
                CHK.check_event(keep_id, ver8[mach], False)
            finally:
                api.event_report = real_report
            after = q("SELECT verdict, rules_ver FROM splice_checks WHERE event_id=:e", e=keep_id).one()
            check("T8 (C4) mẫu hết hạn → giữ kết quả cũ, không ghi đè thành no_data",
                  tuple(after) == tuple(before), (tuple(before), tuple(after)))
        finally:
            analysis.RULES_VER = old_ver

        # T9 chờ dữ liệu: lần nối của máy không có mẫu mới → chỉ chấm sau t0 + 5 phút (no_data)
        t9 = datetime.now().replace(microsecond=0) - timedelta(seconds=40)
        q("INSERT INTO events (machine, ts, kind, note) VALUES ('MB', :t, 'splice', 'Tự động: X10 = 1 (test T9)')", t=t9)
        id9 = q("SELECT id FROM events WHERE note='Tự động: X10 = 1 (test T9)'").scalar()
        CHK.run_once(now=t9 + timedelta(seconds=60))
        early = q("SELECT COUNT(*) FROM splice_checks WHERE event_id=:e", e=id9).scalar()
        CHK.run_once(now=t9 + timedelta(seconds=301))
        late = q("SELECT verdict FROM splice_checks WHERE event_id=:e", e=id9).scalar()
        check("T9 chưa có mẫu sau nối → chưa chấm ở t0+60 s, t0+5 phút mới chấm no_data",
              early == 0 and late == "no_data", (early, late))

        # T10 API đánh dấu + thống kê
        def call(fn, *a):
            try:
                return fn(*a), None
            except HTTPException as exc:
                return None, exc.status_code

        ok, st = call(api.put_splice_mark, new_id, api.MarkIn(issue="break", note="đứt test"))
        check("T10 đánh dấu 'Đứt giấy' cho lần nối X10 → 200", st is None and ok["label"] == "Đứt giấy", (ok, st))
        ok, st = call(api.put_splice_mark, new_id, api.MarkIn(issue="stop", note=""))
        n_m = q("SELECT COUNT(*) FROM splice_marks WHERE event_id=:e", e=new_id).scalar()
        check("T10b đánh dấu lại → ghi đè, vẫn 1 dòng", st is None and n_m == 1, (st, n_m))
        _, st = call(api.put_splice_mark, new_id, api.MarkIn(issue="xyz"))
        check("T10c loại vấn đề sai → 422", st == 422, st)
        manual_id = q("SELECT id FROM events WHERE NOT (kind='splice' AND note LIKE 'Tự động:%') LIMIT 1").scalar()
        _, st = call(api.put_splice_mark, manual_id, api.MarkIn(issue="break"))
        check("T10d sự kiện bấm tay cũ → 422", manual_id is None or st == 422, (manual_id, st))
        _, st = call(api.put_splice_mark, 99999999, api.MarkIn(issue="break"))
        check("T10e sự kiện không có → 404", st == 404, st)
        lst = api.list_splice_checks("ALL", "2026-01-01", None, None, 5000)
        item = next((x for x in lst["items"] if x["id"] == new_id), None)
        check("T10f danh sách có đánh dấu", item and item["mark"] and item["mark"]["issue"] == "stop", item)
        stats = api.splice_check_stats("2026-01-01", None)
        tot = {s["machine"]: s for s in stats["machines"]}
        n_auto2 = dict(q("SELECT machine, COUNT(*) FROM events WHERE kind='splice' AND note LIKE 'Tự động:%' "
                         "AND ts >= '2026-01-01' GROUP BY machine").all())
        n_man2 = dict(q("SELECT machine, COUNT(*) FROM events WHERE kind IN ('splice','break') AND NOT "
                        "(kind='splice' AND note LIKE 'Tự động:%') AND ts >= '2026-01-01' GROUP BY machine").all())
        check("T10g thống kê: số lần nối = số sự kiện X10, bấm tay đếm riêng",
              all(tot[m]["splices"] == n and tot[m]["manual"] == n_man2.get(m, 0) for m, n in n_auto2.items()),
              {m: (tot[m]["splices"], tot[m]["manual"]) for m in tot})
        check("T10h thống kê: tổng các kết quả + chờ chấm = số lần nối",
              all(s["splices"] == sum(s[v] for v in checks.VERDICTS) + s["pending"] for s in stats["machines"]))
        check("T10i thống kê đếm đánh dấu", tot[src_ev.machine]["issues"].get("stop") == 1, tot[src_ev.machine]["issues"])
        ok, st = call(api.delete_splice_mark, new_id)
        check("T10j bỏ đánh dấu", st is None and ok["deleted"] == 1, (ok, st))
        lst = api.list_splice_checks("ALL", "2026-01-01", None, "manual", 5000)
        check("T10k lọc 'bấm tay (cũ)' chỉ ra sự kiện không phải X10",
              all(x["status"] == "manual" for x in lst["items"]), len(lst["items"]))

        # T11 xoá sự kiện → dòng chấm/đánh dấu thừa được dọn
        api.put_splice_mark(new_id, api.MarkIn(issue="other"))
        q("DELETE FROM events WHERE id IN (:a, :b)", a=new_id, b=id9)
        CHK._cleanup()
        left = q("SELECT (SELECT COUNT(*) FROM splice_checks WHERE event_id IN (:a,:b)) + "
                 "(SELECT COUNT(*) FROM splice_marks WHERE event_id IN (:a,:b))", a=new_id, b=id9).scalar()
        check("T11 xoá sự kiện → dọn dòng chấm + đánh dấu", left == 0, left)

        # T12 lỗi 1 sự kiện không làm chết vòng
        real_report = api.event_report

        def boom(event_id, *a, **k):
            raise RuntimeError("lỗi giả")

        api.event_report = boom
        analysis.RULES_VER = "test.T12"
        try:
            CHK._skip.clear()
            w = CHK.run_once()
            check("T12 lỗi khi chấm → ghi lỗi, luồng vẫn chạy", CHK.status["state"] == "ok"
                  and CHK.status["last_error"].startswith("#"), CHK.status)
        finally:
            api.event_report = real_report
            analysis.RULES_VER = old_ver
    finally:
        check("T99 dọn: gd4_down + feat002_down trả DB thử về như cũ",
              mig("feat002_gd4_down.sql") and mig("feat002_down.sql"))

print("\nĐẠT:" if not fails else "\nHỎNG:", len(fails), "ca hỏng", fails)
sys.exit(1 if fails else 0)
