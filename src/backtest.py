import json,os,statistics,glob
CACHE="hist"; u=json.load(open("universe.json"))
def series(cid):
    p=f"{CACHE}/{cid}.json"
    if not os.path.exists(p): return None
    d=json.load(open(p))
    if "prices" not in d or not d["prices"]: return None
    return [(t/1000.0,px) for t,px in d["prices"]]

def day_close(s):
    out={}
    for t,px in s:
        out[int(t//86400)]=px
    return dict(sorted(out.items()))

def stats(name, rets):
    if not rets: print(name,"no data"); return
    rets=sorted(rets)
    print(f"{name:26} n={len(rets):3}  mean={statistics.mean(rets)*100:8.2f}%  median={statistics.median(rets)*100:8.2f}%  ruined(<-90%)={sum(1 for r in rets if r<-0.9)}")

alive, dead = u["alive"], u["dead"]
def bh(group):
    r=[]
    for cid in group:
        s=series(cid)
        if not s or len(s)<24: continue
        d=day_close(s)
        days=list(d.values())
        if len(days)<2 or days[0]<=0: continue
        r.append(days[-1]/days[0]-1)
    return r

a=bh(alive); b=bh(dead)
stats("buy&hold survivors", a)
stats("buy&hold dead/unlisted", b)
stats("buy&hold all", a+b)

def momentum(group, look=7, hold=7, fee=0.0005):
    # equal-weight momentum on daily closes; rebalance every `hold` days
    ser={}
    for cid in group:
        s=series(cid)
        if not s or len(s)<48: continue
        ser[cid]=day_close(s)
    if not ser: return None
    alldays=sorted({d for v in ser.values() for d in v})
    equity=1.0
    for i in range(look, len(alldays)-hold, hold):
        d0=alldays[i]
        picks=[]
        for cid,v in ser.items():
            past=[v.get(x) for x in alldays[i-look:i]]
            if any(p is None for p in past): continue
            r=past[-1]/past[0]-1
            if r>0: picks.append((cid,v))
        if not picks: continue
        w=1.0/len(picks)
        for cid,v in picks:
            p0=v.get(d0); p1=v.get(alldays[min(i+hold,len(alldays)-1)])
            if p0 and p1:
                equity*= (1+ (p1/p0-1)*w - fee*w*2)
    return equity-1

print()
print("momentum 7d/7d survivors:", round(momentum(alive)*100,2),"%")
print("momentum 7d/7d with dead:", round(momentum(alive+dead)*100,2),"%")
