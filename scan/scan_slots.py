"""Scan finalized blocks over a fixed slot range for Raydium AMM initializes.

A creation interval is defined by its slot range, so the set of pools created
in it is complete by construction: every finalized block in the range is read.
"""
import base58, json, sys, time, urllib.request

RPC = "https://solana-rpc.publicnode.com"
RAYDIUM = "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8"
INIT = {"0", "1"}  # Initialize, Initialize2

def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)

def scan(start, end):
    found = []
    for slot in range(start, end + 1):
        for attempt in range(4):
            try:
                d = rpc("getBlock", [slot, {"encoding": "json", "transactionDetails": "full",
                                            "maxSupportedTransactionVersion": 1, "rewards": False}])
                break
            except Exception as e:
                if attempt == 3:
                    print(f"slot {slot} failed: {e}", flush=True); d = {"result": None}
                else:
                    time.sleep(1 + attempt)
        blk = d.get("result")
        if not blk:
            continue
        for tx in blk.get("transactions", []):
            msg = tx.get("transaction", {}).get("message", {})
            keys = [k.get("pubkey") if isinstance(k, dict) else k for k in msg.get("accountKeys", [])]
            for ix in msg.get("instructions", []):
                if keys[ix["programIdIndex"]] != RAYDIUM:
                    continue
                try:
                    raw = base58.b58decode(ix["data"])
                except Exception:
                    continue
                if raw[:1].hex() in ("00", "01"):
                    found.append({"slot": slot, "sig": tx.get("transaction", {}).get("signatures", [None])[0],
                                  "disc": raw[0], "accounts": keys, "ix_accounts": ix.get("accounts", [])})
        if slot % 10 == 0:
            print(f"slot {slot}: {len(found)} initializes so far", flush=True)
    return found

if __name__ == "__main__":
    start, end = int(sys.argv[1]), int(sys.argv[2])
    out = scan(start, end)
    json.dump(out, open(f"scan/inits_{start}_{end}.json", "w"), indent=1)
    print(f"done: {len(out)} initialize instructions in slots {start}-{end}")
