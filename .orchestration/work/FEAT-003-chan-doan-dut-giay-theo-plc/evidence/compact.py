import re,sys
S=sys.argv[1]
L=open(S+"/ctr.txt",encoding="utf-8",errors="replace").read().splitlines()
cm={}
for ln in open(sys.argv[2],encoding="latin-1").read().splitlines()[1:]:
    p=ln.split("\t")
    if len(p)>=2 and p[1].strip(): cm[p[0].strip()]=p[1].strip()
def ann(s):
    found=[]
    for a in re.findall(r"\b([XYMSTCRD]\d+)\b",s):
        if a in cm and a not in found: found.append(a)
    return s+("   ; "+", ".join(f"{a}={cm[a]}" for a in found) if found else "")
out=[]
for unit,(a,b) in {"MAIN":(711,1177),"SUB":(3727,5488)}.items():
    out.append(f"##### {unit}")
    cur=None
    for ln in L[a-1:b]:
        if ln.startswith("Printed Item") or not ln.strip(): continue
        m=re.match(r"^(\d{5})[MS]\s+(.*)$",ln)
        if m:
            if cur: out.append(ann(cur))
            cur=f"{m.group(1)} {m.group(2).strip()}"
        else:
            if cur is None: continue
            cur+=" | "+re.sub(r"\s+"," ",ln.strip())
    if cur: out.append(ann(cur))
open(S+"/mn.txt","w",encoding="utf-8").write("\n".join(out))
print(len(out))
