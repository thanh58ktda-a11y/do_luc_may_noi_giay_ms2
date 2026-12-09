"""FEAT-003 GĐ A — kiểm thử không cần DB (PLC giả, đồng hồ giả).

Chạy từ thư mục worktree FEAT-003:
    cd D:/May_Noi_GIAY_MS2_feat003
    PYTHONPATH=backend D:/May_Noi_GIAY_MS2/.venv/Scripts/python.exe \
        D:/May_Noi_GIAY_MS2/.orchestration/work/FEAT-003-chan-doan-dut-giay-theo-plc/test_logs/feat003_gd_a_test.py

Không đọc/ghi PLC thật, không đụng DB, không đụng backend đang chạy.
Ca theo plan.md §8: 16 (E-stop), 17 (drift), 18 phần to_db_row; §3.1–3.3 (cụm đọc, luân phiên, có dấu).
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

FAILS: list[str] = []
sys.stdout.reconfigure(encoding="utf-8")


def check(name: str, cond: bool, detail: str = "") -> None:
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
    if not cond:
        FAILS.append(name)


from app.analysis import evaluate  # noqa: E402
from app.machine import MachineCollector  # noqa: E402
from app.modbus_client import ModbusDevice  # noqa: E402
from app.models import from_db_row, to_db_row  # noqa: E402
from app.tags import parse_config  # noqa: E402

RAW = json.loads(Path("config/tags.json").read_text(encoding="utf-8"))
cfg = parse_config(RAW)
GM = cfg.machines["GM"]

# ---------------------------------------------------------------- A. cấu hình + cụm đọc (§3.1)
dev = ModbusDevice(GM.device)
check("A1 cụm thanh ghi nhanh: R100–114, R500–554, R3800–3907 (108 ≤ 120)",
      [(a, b) for a, b, _ in dev._fast] == [(100, 115), (500, 555), (3800, 3908)], str([(a, b) for a, b, _ in dev._fast]))
check("A2 coil M0–M1023 một cụm, X không đọc riêng (lấy từ xbits)",
      [(a, b) for a, b, _ in dev._coils] == [(2000, 3024)], str([(a, b) for a, b, _ in dev._coils]))
check("A3 X10/X6/X9 lấy từ khối xbits", sorted(t.key for t in dev._block_tags["xbits"]) == ["x10_splice", "x6_left", "x9_right"])
check("A4 vẫn 5 lần hỏi mỗi vòng (không tăng)", dev.requests == 5, str(dev.requests))
check("A5 ĐK cuộn rời nhóm slow, chỉ còn D1020 slow", [(a, b) for a, b, _ in dev._slow] == [(7020, 7021)])
check("A6 4 khối luân phiên đúng thứ tự", [b.key for b in GM.device.rotate] == ["ybits", "rev_dia", "base_max_b", "pass_torque"])
check("A7 4 ngõ ra analog đọc có dấu",
      all(GM.device.holding[k].type == "int16" for k in ("brake_a", "brake_b", "torque_ao", "speed_ao")))
bad = json.loads(json.dumps(RAW))
bad["profile"]["bit_blocks"]["xbits"]["count"] = 70
try:
    parse_config(bad)
    check("A8 từ chối xbits > 64 bit", False)
except ValueError:
    check("A8 từ chối xbits > 64 bit", True)
bad = json.loads(json.dumps(RAW))
bad["profile"]["coils"]["sv"] = {"addr": 2001}
try:
    parse_config(bad)
    check("A9 từ chối trùng khóa tag", False)
except ValueError:
    check("A9 từ chối trùng khóa tag", True)


# ---------------------------------------------------------------- B. PLC giả cho ModbusDevice
class _Resp:
    def __init__(self, registers=None, bits=None, err=False):
        self.registers, self.bits, self._err = registers or [], bits or [], err

    def isError(self):
        return self._err


class FakeClient:
    """Mô phỏng pymodbus: thanh ghi R n = mem[n], coil c = coils[c]. Chỉ có hàm đọc."""

    def __init__(self):
        self.connected = True
        self.mem: dict[int, int] = {}
        self.coils: dict[int, bool] = {}
        self.delay_s = 0.0
        self.err_addr: set[int] = set()  # địa chỉ đầu khối trả mã lỗi Modbus
        self.raise_addr: set[int] = set()  # địa chỉ đầu khối ném lỗi socket
        self.log: list[tuple[str, int, int]] = []

    def _go(self, kind, address, count):
        self.log.append((kind, address, count))
        time.sleep(self.delay_s)
        if address in self.raise_addr:
            raise TimeoutError("giả: hết giờ")
        return address in self.err_addr

    def read_holding_registers(self, address, count=1, slave=None, device_id=None):
        if self._go("hr", address, count):
            return _Resp(err=True)
        return _Resp(registers=[self.mem.get(address + i, 0) for i in range(count)])

    def read_input_registers(self, address, count=1, slave=None, device_id=None):
        return _Resp(registers=[0] * count)

    def read_coils(self, address, count=1, slave=None, device_id=None):
        if self._go("co", address, count):
            return _Resp(err=True)
        n = (count + 7) // 8 * 8  # pymodbus đệm tới bội số 8
        return _Resp(bits=[self.coils.get(address + i, False) for i in range(n)])

    def close(self):
        pass


class FakeDevice(ModbusDevice):
    def __init__(self, spec, client):
        self._fake = client
        super().__init__(spec)

    def _new_client(self):
        return self._fake

    def _connect(self):
        self._fake.connected = True


fc = FakeClient()
fc.mem.update({114: 150, 500: 2500, 502: 2000, 504: 500, 518: 65526, 3904: 65331, 3905: 2617, 3906: 850,
               3907: 1100, 3800: 1234, 3802: 1, 900: 321, 1004: 980, 640: 700, 50: 820})
for x in (6, 10, 11, 35):
    fc.coils[1000 + x] = True
for y in (9, 14, 27):
    fc.coils[y] = True
fc.coils[2000] = True  # M0
fc.coils[2100] = True  # M100
fdev = FakeDevice(GM.device, fc)
vals, ok = fdev.read()
check("B1 đọc có dấu: R3904 65331 → −205, R518 65526 → −10", ok and vals["brake_a"] == -205 and vals["ki_off"] == -10,
      f"{vals['brake_a']}, {vals['ki_off']}")
xb = vals["xbits"]
check("B2 xbits gói đúng X6/X10/X11/X35, X10 = True", xb == (1 << 6 | 1 << 10 | 1 << 11 | 1 << 35) and vals["x10_splice"] is True
      and vals["x9_right"] is False, f"{xb:#x}")
check("B3 bit M: M0 = True, M100 = True, M50 = False", vals["m0_ok"] is True and vals["m100_side"] is True and vals["m50_zero"] is False)
check("B4 vòng đầu đọc khối luân phiên ybits", vals["ybits"] == (1 << 9 | 1 << 14 | 1 << 27) and vals["diameter_mm"] is None,
      f"ybits={vals['ybits']}, dia={vals['diameter_mm']}")
for _ in range(3):
    vals, ok = fdev.read()
check("B5 sau 4 vòng có đủ 4 khối (giá trị gần nhất)",
      (vals["ybits"], vals["rev_pulses"], vals["diameter_mm"], vals["base_max_b"], vals["pass_torque"])
      == ((1 << 9 | 1 << 14 | 1 << 27), 321, 980, 700, 820),
      str((vals["ybits"], vals["rev_pulses"], vals["diameter_mm"], vals["base_max_b"], vals["pass_torque"])))
reads = [x for x in fc.log if x[0] == "hr" and x[1] == 900]
check("B6 khối R900–R1004 đọc 105 thanh ghi một lần", bool(reads) and reads[0][2] == 105, str(reads[:1]))

# B7: vòng chậm → không đọc khối luân phiên, vòng sau lấy đúng khối đó
fc.log.clear()
nxt = fdev.spec.rotate[fdev._rot_i].key
fdev.rotate_budget_s = -1.0  # mọi vòng coi như hết thời gian
fdev.read()
skipped = fdev.rot_skipped
fdev.rotate_budget_s = 0.095
fdev.read()
rot_addr = {"ybits": 0, "rev_dia": 900, "base_max_b": 640, "pass_torque": 50}[nxt]
rot_reads = [x for x in fc.log if x[1] == rot_addr and (x[0] == "co" if nxt == "ybits" else x[0] == "hr")]
check("B7 hết thời gian: bỏ lượt, vòng sau vẫn đọc đúng khối đó", skipped >= 1 and len(rot_reads) == 1, f"{nxt}, {rot_reads}")

# B8: khối trả mã lỗi → chỉ khối đó trống, cả vòng vẫn ok, không reset socket
fd2 = FakeDevice(GM.device, FakeClient())
fd2._fake.mem.update(fc.mem)
fd2._fake.err_addr.add(640)
resets = []
fd2.reset = lambda: resets.append(1)
for _ in range(8):
    v2, ok2 = fd2.read()
check("B8 R640 trả lỗi: base_max_b trống, vòng vẫn ok, không reset", ok2 and v2["base_max_b"] is None
      and v2["pass_torque"] == 820 and not resets and fd2._rot_fails["base_max_b"] == 2,
      f"fails={fd2._rot_fails}, resets={len(resets)}")
# B9: khối ném lỗi socket → khối trống, vòng vẫn ok, socket được làm mới
fd3 = FakeDevice(GM.device, FakeClient())
fd3._fake.raise_addr.add(0)
v3, ok3 = fd3.read()
check("B9 lỗi socket ở khối luân phiên: vòng vẫn ok, ybits trống, last_error rỗng", ok3 and v3["ybits"] is None and fd3.last_error == "")
# B10: quá 2 s chưa đọc lại → trống
fd4 = FakeDevice(GM.device, FakeClient())
fd4._fake.mem.update(fc.mem)
for _ in range(4):
    fd4.read()
fd4._rot_at = {k: t - 2.5 for k, t in fd4._rot_at.items()}
fd4.rotate_budget_s = -1.0
pend = fd4.spec.rotate[fd4._rot_i].key
v4, _ = fd4.read()
stale = {"ybits": ("ybits",), "rev_dia": ("rev_pulses", "diameter_mm"), "base_max_b": ("base_max_b",),
         "pass_torque": ("pass_torque",)}
check("B10 khối quá 2 s chưa đọc lại → NULL; khối đến lượt (quá hạn) bị ép đọc lại",
      all(v4[k] is None for b_, ks in stale.items() if b_ != pend for k in ks)
      and all(v4[k] is not None for k in stale[pend]) and fd4.rot_forced == 1, f"đến lượt {pend}")
# B11: lỗi vòng chính → ok False (như cũ)
fd5 = FakeDevice(GM.device, FakeClient())
fd5._fake.err_addr.add(2000)
_, ok5 = fd5.read()
check("B11 lỗi cụm chính (M) → cả vòng hỏng như trước", ok5 is False)
# B13: vòng nào cũng quá giờ (vd 2 tiến trình cùng đọc PLC) → mỗi khối vẫn được đọc lại ≤ 1,5 s (lưới ép đọc)
fd6 = FakeDevice(GM.device, FakeClient())
fd6._fake.mem.update(fc.mem)
fd6.rotate_budget_s = -1.0
t_end = time.monotonic() + 4.0
while time.monotonic() < t_end:
    fd6.read()
    time.sleep(0.125)
st6 = fd6.rotate_stats()
check("B13 vòng luôn quá giờ: mỗi khối p95 tuổi ≤ 1,5 s, có đọc ép",
      all(st6[k]["n"] >= 2 and st6[k]["p95_s"] <= 1.5 for k in ("ybits", "rev_dia", "base_max_b", "pass_torque"))
      and st6["forced"] > 0, str({k: (v["p95_s"] if isinstance(v, dict) and "p95_s" in v else v) for k, v in st6.items()}))
st = fdev.rotate_stats()
check("B12 rotate_stats có đủ 4 khối", all(k in st for k in ("ybits", "rev_dia", "base_max_b", "pass_torque")), str(st)[:120])

# ---------------------------------------------------------------- C. to_db_row / from_db_row (§3.3, ca 18 phần code)
T = datetime(2026, 12, 9, 10, 0, 0)
old_spool = {"ts": T, "brake_a": 65331.0, "brake_b": 65370.0, "torque_ao": 850.0, "speed_ao": 1100.0, "out_vl": -205.0,
             "splice_sig": True}
r = to_db_row("SC", old_spool)
check("C1 dòng bản cũ trong bộ đệm: 65331 → −205, 65370 → −166", r["brake_a"] == -205 and r["brake_b"] == -166, str((r["brake_a"], r["brake_b"])))
check("C2 dòng bản cũ: cột mới NULL, mbits NULL (không giả 0), bits giữ", r["sv"] is None and r["xbits"] is None
      and r["mbits"] is None and r["bits"] == 1)
r = to_db_row("SC", {"ts": T, "speed_mpm": -5.0, "rev_pulses": 70000.0, "brake_a": -205.0})
check("C3 cột không dấu nhận số âm / quá 65535 → NULL (không kẹp âm thầm)", r["speed_mpm"] is None and r["rev_pulses"] is None
      and r["brake_a"] == -205)
new = {"ts": T, "xbits": (1 << 35) | (1 << 11), "ybits": 1 << 27, "m0_ok": True, "m5_stop": False, "m50_zero": False,
       "m100_side": True, "m1020": False, "m1021": True, "m1022": False}
r = to_db_row("SC", new)
check("C4 mbits b0 M0, b3 M100, b5 M1021", r["mbits"] == (1 | 8 | 32) and r["xbits"] == (1 << 35) | (1 << 11)
      and r["ybits"] == 1 << 27, str(r["mbits"]))
back = from_db_row({**r, "ts_est": 0})
check("C5 from_db_row: bit M tách lại, xbits giữ nguyên", back["m0_ok"] is True and back["m1021"] is True
      and back["m50_zero"] is False and back["xbits"] == (1 << 35) | (1 << 11))
back_old = from_db_row({**to_db_row("SC", {"ts": T}), "ts_est": 0, "brake_a": 65331, "mbits": None})
check("C6 from_db_row bảng chưa chuyển: 65331 → −205; mbits NULL → bit M None", back_old["brake_a"] == -205.0
      and back_old["m0_ok"] is None)

# ---------------------------------------------------------------- D. luật trực tiếp (§4.3a)
thr = GM.thresholds
base = {"ok": True, "speed_mpm": 150.0, "dancer_pos": 2500.0, "m0_ok": True, "auto_mode": True}


def codes(row):
    return {a["code"] for a in evaluate(row, thr)}


check("D1 estop: M0 = 0 → serious", any(a["code"] == "estop" and a["level"] == "serious"
                                        for a in evaluate({**base, "m0_ok": False}, thr)))
check("D2 M0 = None (mẫu thiếu) → không báo", "estop" not in codes({**base, "m0_ok": None}))
check("D3 base_zero: Base Out R544 = 0 khi chạy → warning", "base_zero" in codes({**base, "base_out": 0.0}))
check("D4 base_zero: R544 > 0 không báo", "base_zero" not in codes({**base, "base_out": 720.0}))
check("D5 base_zero chỉ khi đang chạy (≥ 20)", "base_zero" not in codes({**base, "speed_mpm": 15.0, "base_out": 0.0}))
# Số đọc thật MB 09/12/2026 07:13 (DA1-01): X11 = 1, R640 = 0 nhưng R544 = R540·R524/100 = 1015 → không báo
check("D7 số thật MB (X11 = 1, R640 = 0, R544 = 1015) → không báo base_zero",
      "base_zero" not in codes({**base, "speed_mpm": 108.0, "xbits": 1 << 11, "m100_side": True, "base_max": 1080.0,
                                "base_max_b": 0.0, "p_ratio": 94.0, "base_out": 1015.0}))
check("D8 đang chạy cần M4 ≠ 0: M4 = 0 thì không xét base_zero", "base_zero" not in codes({**base, "run": False, "base_out": 0.0}))
check("D6 dancer_mode: M1022 khi chạy → info; M1021 không báo (F11)",
      "dancer_mode" in codes({**base, "m1022": True}) and "dancer_mode" not in codes({**base, "m1021": True}))


# ---------------------------------------------------------------- E. sự kiện theo sườn 8 Hz (ca 16, 17)
class Sink:
    def __init__(self):
        self.items = []

    def put(self, kind, machine, row):
        self.items.append((kind, machine, row))


class SeqDevice:
    """Trả lần lượt các mẫu cho trước (mỗi lần read một mẫu); ok_mask[i] = False → lần đọc lỗi."""

    def __init__(self, rows, ok_mask=None):
        self.rows, self.ok_mask, self.i, self.last_error = rows, ok_mask, 0, ""

    def read(self):
        i = self.i
        self.i += 1
        if self.ok_mask and not self.ok_mask[i]:
            return {}, False
        return dict(self.rows[i]), True

    def close(self):
        pass


def run(rows, ok_mask=None):
    sink = Sink()
    m = MachineCollector(GM, cfg, sink, device=SeqDevice(rows, ok_mask))
    clock = [0.0]
    m._mono = lambda: clock[0]
    t0 = datetime(2026, 12, 9, 10, 0, 0)
    for i in range(len(rows)):
        m.tick(now=t0 + timedelta(seconds=i / 8))
        clock[0] += 1 / 8
    return m, [it for it in sink.items if it[0] == "ev"]


B = {"speed_mpm": 150.0, "dancer_pos": 2500.0, "m0_ok": True, "auto_mode": True, "x10_splice": False,
     "x6_left": False, "x9_right": False}
# ca 16: M0 1 → 0, về 1, lặp lại sau 5 s → chỉ 1 sự kiện estop (chặn trùng 10 s); lần sau 12 s → thêm 1
rows = [B] * 8 + [{**B, "m0_ok": False}] * 8 + [B] * 32 + [{**B, "m0_ok": False}] * 8 + [B] * 56 + [{**B, "m0_ok": False}] * 4
m, evs = run(rows)
est = [e for e in evs if e[2]["kind"] == "estop"]
check("E1 (ca 16) E-stop lặp sau 5 s: 1 sự kiện; lần sau cách lần ghi 13 s: thêm 1", len(est) == 2,
      str([e[2]["ts"].strftime('%M:%S.%f')[:-3] for e in est]))
check("E2 sự kiện estop có note Tự động", bool(est) and est[0][2]["note"].startswith("Tự động:"))
check("E3 cảnh báo trực tiếp estop khi M0 = 0", any(a["code"] == "estop" for a in m.live["alerts"]))
# mất PLC hẳn (≥ 3 lần lỗi → offline) rồi đọc lại thấy M0 = 0: không biết sườn → không tạo sự kiện
rows = [B] * 4 + [{**B, "m0_ok": False}] * 30
_, evs = run(rows, ok_mask=[True] * 4 + [False] * 3 + [True] * 27)
check("E4 kết nối lại sau mất PLC hẳn khi M0 đã = 0: không tạo sự kiện giả", not [e for e in evs if e[2]["kind"] == "estop"])
# DA1-06: 1 lần đọc lỗi xen giữa M0 = 1 và M0 = 0 → vẫn ghi sự kiện E-stop
rows = [B] * 4 + [{**B, "m0_ok": False}] * 4
_, evs = run(rows, ok_mask=[True] * 4 + [False] + [True] * 3)
check("E12 lỗi đọc ngắn xen giữa sườn M0: vẫn có 1 sự kiện estop", len([e for e in evs if e[2]["kind"] == "estop"]) == 1)
# ca 17: X6 lên, R500 mẫu trước 350 → drift; 120 → không
rows = [B] * 4 + [{**B, "dancer_pos": 350.0}] + [{**B, "x6_left": True, "dancer_pos": 0.0}] * 4
m, evs = run(rows)
dr = [e for e in evs if e[2]["kind"] == "drift"]
check("E5 (ca 17) X6 lên, R500 trước = 350 → 1 sự kiện drift", len(dr) == 1 and "X6 lên, R500 trước = 350" in dr[0][2]["note"],
      dr[0][2]["note"] if dr else "")
check("E6 cảnh báo dancer_drift giữ trên màn hình trực tiếp", any(a["code"] == "dancer_drift" for a in m.live["alerts"]))
rows = [B] * 4 + [{**B, "dancer_pos": 120.0}] + [{**B, "x6_left": True, "dancer_pos": 0.0}] * 4
_, evs = run(rows)
check("E7 (ca 17) R500 trước = 120 → không báo", not [e for e in evs if e[2]["kind"] == "drift"])
rows = [B] * 4 + [{**B, "dancer_pos": 2650.0}] + [{**B, "x9_right": True, "dancer_pos": 3000.0}] * 4
_, evs = run(rows)
check("E8 X9 lên, R500 trước 2650 (lệch 350 so với 3000) → drift", len([e for e in evs if e[2]["kind"] == "drift"]) == 1)
# DA1-05: cữ X9 rung (lên/xuống/lên < 1 s), cả 2 lần lệch > 200 → chỉ 1 sự kiện drift (chặn trùng 10 s)
rows = ([B] * 4 + [{**B, "dancer_pos": 2650.0}] + [{**B, "x9_right": True, "dancer_pos": 3000.0}] * 2
        + [{**B, "dancer_pos": 2650.0}] + [{**B, "x9_right": True, "dancer_pos": 3000.0}] * 2)
_, evs = run(rows)
check("E11 cữ X9 rung: 1 sự kiện drift", len([e for e in evs if e[2]["kind"] == "drift"]) == 1)
rows = [B] * 4 + [{**B, "x10_splice": True}] * 4
_, evs = run(rows)
check("E9 X10 vẫn tạo đúng 1 sự kiện nối", [e[2]["kind"] for e in evs] == ["splice"])
check("E10 ngân sách luân phiên theo nhịp: 125 − 30 = 95 ms",
      abs(MachineCollector(GM, cfg, Sink(), device=FakeDevice(GM.device, FakeClient())).dev.rotate_budget_s - 0.095) < 1e-9)

print()
print("ĐẠT: 0 ca hỏng" if not FAILS else f"HỎNG {len(FAILS)} ca: {FAILS}")
sys.exit(1 if FAILS else 0)
