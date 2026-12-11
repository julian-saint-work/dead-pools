"""Scan a fixed finalized slot range for DEX pool-creation instructions.

Complete by construction: every finalized block in the range is read. Both
Raydium AMM v4 and Raydium CPMM are checked; any other program can be added to
PROGRAMS without changing the method.
"""
import base58, hashlib, json, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

def anchor(name):
    return hashlib.sha256(f"global:{name}".encode()).digest()[:8]

RPC = "https://solana-rpc.publicnode.com"
# Anchor discriminators are eight bytes, not a single byte: a one-byte test both
# misses real creations (CPMM initialize starts 0xaf) and matches unrelated
# instructions. AMM v4 is not Anchor and uses a one-byte tag.
PROGRAMS = {
    "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8": ("raydium-amm", {b"\x00", b"\x01"}),
    "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C": ("raydium-cpmm", {anchor("initialize")}),
}

def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)

def block(slot, tries=6):
    """Return (slot, block, status): ok, skipped (never produced) or failed."""
    for a in range(tries):
        try:
            d = rpc("getBlock", [slot, {"encoding": "json", "transactionDetails": "full",
                                        "maxSupportedTransactionVersion": 1, "rewards": False}])
            if "error" in d:
                if d["error"].get("code") == -32007:
                    return slot, None, "skipped"
                raise RuntimeError(d["error"].get("message", "rpc error"))
            return slot, d.get("result"), "ok"
        except Exception:
            time.sleep(0.5 + a)
    return slot, None, "failed"

def scan(start, end):
    found, missing, skipped = [], [], []
    slots = list(range(start, end + 1))
    with ThreadPoolExecutor(max_workers=8) as pool:
        for i, (slot, blk, status) in enumerate(pool.map(block, slots)):
            if status == "skipped":
                skipped.append(slot); continue
            if status != "ok" or blk is None:
                missing.append(slot); continue
            for tx in blk.get("transactions", []):
                if (tx.get("meta") or {}).get("err"):
                    continue  # a failed transaction created nothing
                msg = tx["transaction"]["message"]
                keys = [k["pubkey"] if isinstance(k, dict) else k for k in msg["accountKeys"]]
                # v0 transactions load extra accounts by lookup; inner-instruction
                # indexes point into the combined list, not accountKeys alone.
                la = (tx.get("meta") or {}).get("loadedAddresses") or {}
                keys += list(la.get("writable") or []) + list(la.get("readonly") or [])
                inner = [i for i in ((tx.get("meta") or {}).get("innerInstructions") or [])
                         for i in i.get("instructions", [])]
                for ix in list(msg.get("instructions", [])) + inner:
                    prog = keys[ix["programIdIndex"]]
                    if prog not in PROGRAMS:
                        continue
                    name, discs = PROGRAMS[prog]
                    try:
                        raw = base58.b58decode(ix["data"])
                    except Exception:
                        continue
                    if any(raw.startswith(d) for d in discs):
                        found.append({"slot": slot, "program": name,
                                      "sig": tx["transaction"]["signatures"][0],
                                      "accounts": [keys[j] for j in ix.get("accounts", [])]})
            if i % 100 == 0:
                print(f"{i}/{len(slots)} blocks, {len(found)} creations", flush=True)
    return found, missing, skipped

if __name__ == "__main__":
    start, end = int(sys.argv[1]), int(sys.argv[2])
    found, missing, skipped = scan(start, end)
    json.dump({"range": [start, end], "creations": found, "skipped_slots": skipped,
               "failed_blocks": missing}, open(f"scan/creations_{start}_{end}.json", "w"), indent=1)
    print(f"done: {len(found)} creations, {len(skipped)} skipped slots, "
          f"{len(missing)} failed blocks in {start}-{end}")
