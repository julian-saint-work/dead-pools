import json,os,random,time,urllib.request,urllib.error
CACHE="hist"; os.makedirs(CACHE,exist_ok=True)
def j(u):
    r=urllib.request.Request(u,headers={"User-Agent":"julian/1.0","Accept":"application/json"})
    return json.load(urllib.request.urlopen(r,timeout=45))
markets=json.load(open("markets250.json"))
alive=[c["id"] for c in markets if (c["total_volume"] or 0)>0]
sol=json.load(open("sol_list.json"))
aliveset=set(alive)
dead=[c["id"] for c in sol if c["id"] not in aliveset]
random.seed(11)
alive_pick=random.sample(alive,40); dead_pick=random.sample(dead,40)
json.dump({"alive":alive_pick,"dead":dead_pick},open("universe.json","w"))
now=int(time.time()); start=now-90*86400
todo=[("alive",i) for i in alive_pick]+[("dead",i) for i in dead_pick]
for i,(grp,cid) in enumerate(todo):
    path=f"{CACHE}/{cid}.json"
    if os.path.exists(path): continue
    u=f"https://api.coingecko.com/api/v3/coins/{cid}/market_chart/range?vs_currency=usd&from={start}&to={now}"
    for attempt in range(6):
        try:
            d=j(u); json.dump(d,open(path,"w")); print(i,grp,cid,"ok",len(d.get("prices",[])),flush=True); break
        except urllib.error.HTTPError as e:
            if e.code==429:
                time.sleep(30+attempt*15); continue
            json.dump({"error":e.code},open(path,"w")); print(i,grp,cid,"err",e.code,flush=True); break
        except Exception as e:
            print(i,grp,cid,"fail",str(e)[:60],flush=True); time.sleep(10)
    time.sleep(13)
print("DONE",flush=True)
