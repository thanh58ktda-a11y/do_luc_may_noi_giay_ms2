"""FEAT-003 GĐ A — đọc thử CHỈ ĐỌC 5 PLC thật bằng ModbusDevice mới (khối bit + luân phiên), 15 s/máy song song.

Chỉ dùng hàm đọc (read_holding_registers / read_coils). Backend thật vẫn chạy song song → số đo thời gian
CHỈ THAM KHẢO (tiêu chí §3.2 đo 10 phút khi chỉ một tiến trình đọc PLC: anh chạy khi dừng backend).
Chạy: cd D:/May_Noi_GIAY_MS2_feat003 && PYTHONPATH=backend <venv python> <file này> [giây]
"""
import sys, threading, time
from app.tags import load_config
from app.modbus_client import ModbusDevice
sys.stdout.reconfigure(encoding="utf-8")
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 15.0
cfg = load_config()
out = {}

def run(code, spec):
    d = ModbusDevice(spec.device)
    d.rotate_budget_s = 1.0 / cfg.poll_hz - 0.030
    ms, ok_n, fail, last = [], 0, 0, None
    end = time.monotonic() + DUR
    nxt = time.monotonic()
    while time.monotonic() < end:
        nxt += 1.0 / cfg.poll_hz
        t0 = time.perf_counter()
        v, ok = d.read()
        ms.append((time.perf_counter() - t0) * 1000)
        if ok:
            ok_n += 1; last = v
        else:
            fail += 1
        w = nxt - time.monotonic()
        if w > 0:
            time.sleep(w)
        else:
            nxt = time.monotonic()
    d.close()
    s = sorted(ms)
    out[code] = dict(n=len(s), ok=ok_n, fail=fail, p50=round(s[len(s)//2], 1), p95=round(s[int(.95*len(s))-1], 1),
                     within=round(sum(x <= 125 for x in s) / len(s) * 100, 1), rot=d.rotate_stats(), err=d.last_error, last=last)

ths = [threading.Thread(target=run, args=(c, m)) for c, m in cfg.machines.items()]
[t.start() for t in ths]; [t.join() for t in ths]
for c in cfg.machines:
    o = out[c]; v = o["last"] or {}
    print(f"== {c}: {o['n']} vòng, ok {o['ok']}, lỗi {o['fail']}, p50 {o['p50']} ms, p95 {o['p95']} ms, ≤125 ms {o['within']} % {o['err']}")
    print("   luân phiên:", {k: (x if not isinstance(x, dict) else {kk: x[kk] for kk in ('n', 'p95_s', 'fails') if kk in x}) for k, x in o['rot'].items()})
    xb = v.get("xbits"); yb = v.get("ybits")
    print("   mẫu cuối:", {k: v.get(k) for k in ("speed_mpm", "dancer_pos", "sv", "err", "ki_off", "out_vl", "brake_a", "brake_b",
          "torque_cmd", "torque_dir", "diameter_mm", "rev_pulses", "base_max", "base_max_b", "pass_torque",
          "m0_ok", "m5_stop", "m50_zero", "m100_side", "m1020", "m1021", "m1022")})
    print("   X bật:", None if xb is None else [i for i in range(36) if xb >> i & 1], " Y bật:", None if yb is None else [i for i in range(28) if yb >> i & 1])
