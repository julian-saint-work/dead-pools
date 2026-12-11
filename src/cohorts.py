import json,os,statistics,time
NOW=int(time.time()); D=86400
ORDER=1000.0; FEE=0.0005; IMPACT=0.0025; MAX_PARTICIPATION=0.05

def load(cid):
    p=f"hist365/{cid}.json"
    if not os.path.exists(p): return None
    d=json.load(open(p))
    pr=d.get("prices") or []; vo=d.get("total_volumes") or []
    if len(pr)<40: return None
    px={int(t/1000//D):v for t,v in pr}
    vol={int(t/1000//D):v for t,v in vo}
    days=sorted(px)
    return {"px":px,"vol":vol,"days":days}

def tradable(rec,day):
    v=rec["vol"].get(day) or 0
    return v>0 and ORDER <= MAX_PARTICIPATION*v

def run(cid, hold=21, look=7):
    r=load(cid)
    if not r: return None
    days=r["days"]; first=days[0]
    entry=first
    if entry not in r["px"]: return None
    mom=None
    if entry-look in r["px"] or True:
        base=r["px"].get(entry)
        earlier=[d for d in days if entry-look<=d<entry]
        if earlier: mom=r["px"][entry]/r["px"][earlier[0]]-1
    exit_day=entry+hold
    exit_days=[d for d in days if d<=exit_day]
    if not exit_days: return None
    last=exit_days[-1]
    died = exit_day not in r["px"]
    fill_in=tradable(r,entry); fill_out=tradable(r,last) and not died
    p0=r["px"][entry]; p1=r["px"][last]
    gross=(p1/p0-1)
    if fill_in: gross-=IMPACT+FEE
    if not fill_out: gross-=0.10   # stated exit haircut when the exit is not tradable
    return {"id":cid,"first":first,"entry":entry,"exit":last,"mom":mom,"died":died,
            "fill_in":fill_in,"fill_out":fill_out,"ret":gross}

def cohort(f):
    age=(NOW//D)-f
    if 180<=age<365: return "A_older"
    if 30<=age<180: return "B_newer"
    return None

u=json.load(open("universe.json")); ids=u["alive"]+u["dead"]
rows=[]
for cid in ids:
    x=run(cid)
    if not x: continue
    c=cohort(x["first"])
    if c: x["cohort"]=c; rows.append(x)
print("cohort rows",len(rows))
for c in ("A_older","B_newer"):
    g=[r for r in rows if r["cohort"]==c]
    if not g: print(c,"none"); continue
    rets=[r["ret"] for r in g]
    print(f"{c}: n={len(g)} mean={statistics.mean(rets)*100:7.2f}% median={statistics.median(rets)*100:7.2f}% "
          f"no_fill_in={sum(1 for r in g if not r['fill_in'])} no_fill_out={sum(1 for r in g if not r['fill_out'])} "
          f"unrecoverable={sum(1 for r in g if r['died'])}")
    mom=[r["ret"] for r in g if (r["mom"] or 0)>0]
    print(f"   momentum-positive subset: n={len(mom)} mean={statistics.mean(mom)*100 if mom else 0:7.2f}%")
json.dump(rows,open("cohort_rows.json","w"),indent=1)
