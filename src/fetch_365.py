import json,os,time,urllib.request,urllib.error
os.makedirs("hist365",exist_ok=True)
u=json.load(open("universe.json")); ids=u["alive"]+u["dead"]
now=int(time.time()); start=now-365*86400
def j(url):
    r=urllib.request.Request(url,headers={"User-Agent":"julian/1.0","Accept":"application/json"})
    return json.load(urllib.request.urlopen(r,timeout=60))
for i,cid in enumerate(ids):
    p=f"hist365/{cid}.json"
    if os.path.exists(p): continue
    url=f"https://api.coingecko.com/api/v3/coins/{cid}/market_chart/range?vs_currency=usd&from={start}&to={now}"
    for attempt in range(5):
        try:
            d=j(url); json.dump(d,open(p,"w")); print(i,cid,len(d.get("prices",[])),flush=True); break
        except urllib.error.HTTPError as e:
            if e.code==429: time.sleep(25+15*attempt); continue
            json.dump({"error":e.code},open(p,"w")); print(i,cid,"err",e.code,flush=True); break
        except Exception as e:
            print(i,cid,"fail",str(e)[:50],flush=True); time.sleep(8)
    time.sleep(11)
print("DONE",flush=True)
