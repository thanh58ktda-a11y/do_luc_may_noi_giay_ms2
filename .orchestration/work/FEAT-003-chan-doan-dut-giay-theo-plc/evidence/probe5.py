# CHI DOC PLC - khong co lenh ghi. Doc thu 5 may, do thoi gian tung khoi.
import time, json
from pymodbus.client import ModbusTcpClient
M=[("GM","192.168.111.16"),("SB","192.168.111.15"),("MB","192.168.111.14"),("SC","192.168.111.13"),("MC","192.168.111.12")]
s16=lambda v: v-65536 if v>32767 else v
def rd(c, fn, a, n):
    t=time.perf_counter()
    try: r=fn(a,count=n,device_id=1)
    except TypeError: r=fn(a,count=n,slave=1)
    dt=(time.perf_counter()-t)*1000
    if r.isError(): return None, dt
    return (list(map(int,r.bits[:n])) if fn.__name__=="read_coils" else [s16(x) for x in r.registers]), dt
res={}
for code,ip in M:
    c=ModbusTcpClient(ip,port=502,timeout=1.5); c.connect()
    blk={"X0-35":(c.read_coils,1000,36),"Y0-27":(c.read_coils,0,28),"S0-202":(c.read_coils,6000,203),
         "M0-1023":(c.read_coils,2000,1024),"R50-115":(c.read_holding_registers,50,66),
         "R500-555":(c.read_holding_registers,500,56),"R600-640":(c.read_holding_registers,600,41),
         "R900-1010":(c.read_holding_registers,900,111),"R3800-3907":(c.read_holding_registers,3800,108),
         "R4096-4105":(c.read_holding_registers,4096,10),"R131-141":(c.read_holding_registers,131,11)}
    d={}; tm={}
    for k,(fn,a,n) in blk.items():
        v,dt=rd(c,fn,a,n); d[k]=v; tm[k]=round(dt,1)
    c.close()
    X=d["X0-35"]; Y=d["Y0-27"]; Sb=d["S0-202"]; Mb=d["M0-1023"]; R=lambda blk,a,base: d[blk][a-base] if d[blk] else None
    spd=R("R50-115",114,50); bb=R("R3800-3907",3905,3800)
    res[code]=dict(ms=tm, X_on=[i for i,v in enumerate(X) if v] if X else None, Y_on=[i for i,v in enumerate(Y) if v] if Y else None,
      S10=Sb[10] if Sb else None, M100=Mb[100] if Mb else None, M1020_22=Mb[1020:1023] if Mb else None, M5=Mb[5] if Mb else None, M0=Mb[0] if Mb else None,
      R50=R("R50-115",50,50), speed=spd, brakeB=bb, ratioB=round(bb/spd,2) if spd else None, R604=R("R600-640",604,600), R601_603=d["R600-640"][1:4] if d["R600-640"] else None, R640=R("R600-640",640,600),
      R500_504=d["R500-555"][0:5] if d["R500-555"] else None, R518=R("R500-555",518,500), R554=R("R500-555",554,500), brakeA=R("R3800-3907",3904,3800),
      R900=R("R900-1010",900,900), R1004=R("R900-1010",1004,900), R3800_3804=d["R3800-3907"][0:5] if d["R3800-3907"] else None, R3906=R("R3800-3907",3906,3800),
      HSC=d["R4096-4105"], R131_141=d["R131-141"])
for k,v in res.items(): print(k, json.dumps(v, ensure_ascii=False))
