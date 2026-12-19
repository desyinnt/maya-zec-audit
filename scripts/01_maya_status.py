#!/usr/bin/env python3
"""MAYAChain ZEC state: version, halts, vault records vs. on-chain balances, price."""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (BLOCKCHAIR, COINGECKO, MAYANODE, MIDGARD, VAULTS, fetch,  # noqa: E402
                    header, write_json, zec)

GLOBAL_KEYS = ("HALTSIGNING", "HALTTRADING", "HALTCHURNING", "MAXOUTBOUNDATTEMPTS")


def main():
    header("01  MAYAChain ZEC status snapshot")
    snap = {"queried_at_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())}
    snap["version"] = fetch(f"{MAYANODE}/mayachain/version", cache=False)
    mimir = fetch(f"{MAYANODE}/mayachain/mimir", cache=False)
    snap["mimir"] = {k: v for k, v in mimir.items() if "ZEC" in k or k in GLOBAL_KEYS}
    snap["lastblock_zec"] = [x for x in fetch(f"{MAYANODE}/mayachain/lastblock", cache=False) if x["chain"] == "ZEC"]
    records = {}
    for v in fetch(f"{MAYANODE}/mayachain/vaults/asgard", cache=False):
        for k, info in VAULTS.items():
            if info["pubkey"] == v["pub_key"]:
                records[k] = int(next((c["amount"] for c in v["coins"] if c["asset"] == "ZEC.ZEC"), "0"))
    snap["vaults"] = {}
    for k, info in VAULTS.items():
        # On-chain balance from Blockchair (cached: the free API rate-limits).
        d = fetch(f"{BLOCKCHAIR}/address/{info['ZEC']}?limit=100&offset=0")
        a = d["data"][info["ZEC"]]["address"]
        snap["vaults"][k] = {"address": info["ZEC"], "maya_record_zat": records.get(k),
                             "onchain_balance_zat": a["balance"],
                             "onchain_snapshot": d["context"].get("cache", {}).get("since") or d["context"].get("time"),
                             "record_minus_onchain_zat": (records.get(k) or 0) - a["balance"]}
    prices = {}
    try:
        p = fetch(f"{MIDGARD}/pool/ZEC.ZEC", cache=False)
        prices["maya_pool_ZEC"] = {"assetPriceUSD": float(p["assetPriceUSD"]), "status": p["status"]}
    except Exception as e:
        prices["maya_pool_ZEC"] = {"error": str(e)}
    try:
        prices["coingecko_zec_usd"] = fetch(f"{COINGECKO}/simple/price?ids=zcash&vs_currencies=usd",
                                            cache=False)["zcash"]["usd"]
    except Exception as e:
        prices["coingecko_zec_usd"] = {"error": str(e)}
    snap["prices"] = prices

    print("version:", snap["version"])
    print("ZEC-related and global mimir:", snap["mimir"])
    print("ZEC lastblock:", snap["lastblock_zec"])
    for k, v in snap["vaults"].items():
        print(f"  vault …{k} {v['address']}: MAYA record {zec(v['maya_record_zat'] or 0)} ZEC, "
              f"on chain {zec(v['onchain_balance_zat'])} ZEC, record - chain {zec(v['record_minus_onchain_zat'])} ZEC")
    print("prices:", prices)
    write_json("maya_status.json", snap)


if __name__ == "__main__":
    main()
