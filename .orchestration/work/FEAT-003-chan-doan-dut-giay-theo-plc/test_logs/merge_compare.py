"""So kết quả chấm code main vs code gộp (đầu vào: merge_grade_main.json, merge_grade_merged.json do merge_grade_all.py tạo)."""
import json, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
H = Path(__file__).resolve().parent
a = json.loads((H / "merge_grade_main.json").read_text(encoding="utf-8"))
b = json.loads((H / "merge_grade_merged.json").read_text(encoding="utf-8"))
rules = lambda e: {x for x in (e["rules"] if isinstance(e["rules"], list) else (e["rules"] or "").split(",")) if x}
print("rules_ver", a["rules_ver"], "->", b["rules_ver"], "| events", len(a["events"]), len(b["events"]))
tab, changes, delta = defaultdict(lambda: [Counter(), Counter()]), [], Counter()
for k, x in a["events"].items():
    y = b["events"].get(k)
    if "error" in x or y is None or "error" in y:
        continue
    tab[x["machine"]][0][x["status"]] += 1
    tab[y["machine"]][1][y["status"]] += 1
    ca, cb = Counter(x["an"]), Counter(y["an"])
    delta.update({"+" + r: n for r, n in (cb - ca).items()})
    delta.update({"-" + r: n for r, n in (ca - cb).items()})
    if x["status"] != y["status"]:
        changes.append((int(k), x["machine"], x["status"], y["status"], sorted(rules(x) - rules(y)), sorted(rules(y) - rules(x))))
print("\nKết luận theo máy (main -> gộp):")
for m in ("GM", "SB", "MB", "SC", "MC"):
    if m in tab:
        A, B = tab[m]
        print(f"  {m}: " + ", ".join(f"{s} {A[s]}->{B[s]}" for s in sorted(set(A) | set(B))))
print("\nĐiểm bất thường thêm (+) / bớt (-) trên mọi sự kiện:")
for r, n in sorted(delta.items(), key=lambda kv: (-kv[1], kv[0])):
    print(f"  {r} x{n}")
print(f"\nSự kiện đổi kết luận: {len(changes)}")
for c in sorted(changes):
    print("  #%d %s %s -> %s  bớt=%s thêm=%s" % c)
