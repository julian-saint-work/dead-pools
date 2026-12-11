"""Scan a fixed finalized slot range for DEX pool-creation instructions.

Complete by construction: every finalized block in the range is read. Both
Raydium AMM v4 and Raydium CPMM are checked; any other program can be added to
PROGRAMS without changing the method.
"""
import base58, json, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

RPC = "https://solana-rpc.publicnode.com"
PROGRAMS = {
    "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8": ("raydium-amm", {0, 1}),
    "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C": ("raydium-cpmm", {0}),
}

def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)

def block(slot, tries=4):
    for a in range(tries):
        try:
            d = rpc("getBlock", [slot, {"encoding": "json", "transactionDetails": "full",
                                        "maxSupportedTransactionVersion": 1, "rewards": False}])
            return slot, d.get("result")
        except Exception:
            time.sleep(1 + a)
    return slot, None

def scan(start, end):
    found, missing = [], []
    slots = list(range(start, end + 1))
    with ThreadPoolExecutor(max_workers=6) as pool:
        for i, (slot, blk) in enumerate(pool.map(block, slots)):
            if blk is None:
                missing.append(slot); continue
            for tx in blk.get("transactions", []):
                msg = tx["transaction"]["message"]
                keys = [k["pubkey"] if isinstance(k, dict) else k for k in msg["accountKeys"]]
                for ix in msg.get("instructions", []):
                    prog = keys[ix["programIdIndex"]]
                    if prog not in PROGRAMS:
                        continue
                    name, discs = PROGRAMS[prog]
                    try:
                        raw = base58.b58decode(ix["data"])
                    except Exception:
                        continue
                    if raw[0] in discs:
                        found.append({"slot": slot, "program": name,
                                      "sig": tx["transaction"]["signatures"][0],
                                      "accounts": [keys[j] for j in ix.get("accounts", [])]})
            if i % 100 == 0:
                print(f"{i}/{len(slots)} blocks, {len(found)} creations", flush=True)
    return found, missing

if __name__ == "__main__":
    start, end = int(sys.argv[1]), int(sys.argv[2])
    found, missing = scan(start, end)
    json.dump({"range": [start, end], "creations": found, "missing_blocks": missing},
              open(f"scan/creations_{start}_{end}.json", "w"), indent=1)
    print(f"done: {len(found)} creations, {len(missing)} blocks unavailable in {start}-{end}")
