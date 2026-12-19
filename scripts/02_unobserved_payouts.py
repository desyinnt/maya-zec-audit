#!/usr/bin/env python3
"""The two ZEC vault payouts MAYAChain never observed, and where their inputs came from.

For each payout: its transparent inputs and outputs, the value moved into the
Sapling pool, and the fee. Then every input's funding transaction: who sent it,
when, and the memo it carried. Finally the related payouts that MAYAChain did
observe, for comparison of their shape.
"""

import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (BLOCKCHAIR, RELATED_PAYOUTS, UNOBSERVED, ZEC_VAULTS,  # noqa: E402
                    blockchair_txs, fetch, header, op_return_text, write_csv, write_json, zec)


def shape(x):
    tx, ins, outs = x["transaction"], x["inputs"], x["outputs"]
    transparent = [o for o in outs if o.get("type") != "nulldata"]
    return {"hash": tx["hash"], "time_utc": tx["time"], "block": tx["block_id"],
            "vault": sorted({ZEC_VAULTS.get(i["recipient"], i["recipient"]) for i in ins}),
            "inputs": len(ins), "input_total": tx["input_total"],
            "transparent_outputs": [(ZEC_VAULTS.get(o["recipient"], o["recipient"]), o["value"]) for o in transparent],
            "into_sapling": tx["shielded_value_delta"], "fee": tx["fee"]}


def main():
    header("02  Unobserved ZEC vault payouts and the origin of their inputs")
    result, funding_rows = {}, []
    funding_hashes = set()
    payouts = {h: fetch(f"{BLOCKCHAIR}/transaction/{h}")["data"][h] for h in UNOBSERVED}
    for h, x in payouts.items():
        s = shape(x)
        dist = collections.Counter(i["value"] for i in x["inputs"])
        s["input_values"] = {str(k): v for k, v in dist.items()}
        s["exact"] = s["input_total"] == s["into_sapling"] + s["fee"] and not s["transparent_outputs"]
        result[h] = s
        funding_hashes |= {i["transaction_hash"] for i in x["inputs"]}
        print(f"\n{h}  ({s['time_utc']} UTC, ZEC block {s['block']}, vault …{s['vault'][0]})")
        print(f"  inputs: {s['inputs']}  values: {dict(dist)}  total {zec(s['input_total'])} ZEC")
        print(f"  transparent outputs: {s['transparent_outputs'] or 'none'}")
        print(f"  into Sapling: {zec(s['into_sapling'])} ZEC   fee: {zec(s['fee'])} ZEC")
        print(f"  inputs == payout + fee with no change: {s['exact']}")

    funding = blockchair_txs(sorted(funding_hashes))
    senders = collections.Counter()
    for fh, fx in funding.items():
        tx = fx["transaction"]
        src = sorted({i["recipient"] for i in fx["inputs"]})
        memo = next((op_return_text(o.get("script_hex")) for o in fx["outputs"] if o.get("type") == "nulldata"), "")
        to_vault = [(ZEC_VAULTS[o["recipient"]], o["value"]) for o in fx["outputs"] if o["recipient"] in ZEC_VAULTS]
        spent_by = [h for h, x in payouts.items() if any(i["transaction_hash"] == fh for i in x["inputs"])]
        for s_ in src:
            senders[s_] += 1
        funding_rows.append([tx["time"], tx["block_id"], fh, ";".join(src),
                             ";".join(f"{v}:{a}" for v, a in to_vault), memo, ";".join(spent_by)])
    funding_rows.sort()
    print(f"\nfunding transactions of those inputs: {len(funding_rows)}")
    print("  senders:", dict(senders))
    by_payout = collections.defaultdict(list)
    for r in funding_rows:
        by_payout[r[6]].append(r)
    for h, rows in by_payout.items():
        memos = collections.Counter(r[5] for r in rows)
        print(f"  for {h[:12]}…: {len(rows)} txs, {rows[0][0]} .. {rows[-1][0]} UTC, memos {dict(memos)}")
    write_csv("unobserved_payout_inputs.csv",
              ["funding_time_utc", "zec_block", "funding_txid", "sender", "to_vault_zat", "memo", "spent_by_payout"],
              funding_rows)

    related = [shape(x) for x in blockchair_txs(RELATED_PAYOUTS).values()]
    related.sort(key=lambda s: s["time_utc"])
    print("\nrelated payouts that MAYAChain observed (all have a transparent change output back to the vault):")
    for s in related:
        print(f"  {s['time_utc']}  {s['hash'][:12]}…  vault …{s['vault'][0]}  inputs {s['inputs']:2d}  "
              f"change {s['transparent_outputs']}  into Sapling {zec(s['into_sapling'])}")
    write_json("unobserved_payouts.json", {"unobserved": result, "funding_senders": dict(senders),
                                           "related_observed": related})


if __name__ == "__main__":
    main()
