#!/usr/bin/env python3
"""Reconcile the two MAYAChain trade accounts used in the ZEC incident.

Lists every deposit into and withdrawal out of each trade account, checks
the remaining balance against MAYAChain's own record, and lists the swaps
that were sent with an unreachable price limit so that they would be
refunded to a Sapling address.
"""

import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (ACCOUNT_A, ACCOUNT_B, MAYANODE, REFUND_SENDER_B, fetch,  # noqa: E402
                    header, midgard_actions, utc_ns, write_csv, write_json, zec)


def account(addr):
    acts = midgard_actions(f"address={addr}")
    deposits, withdrawals, other = collections.Counter(), [], []
    dep_total = wd_total = 0
    for a in acts:
        i0 = a["in"][0]
        amt = int(i0["coins"][0]["amount"])
        if a["type"] == "trade" and not i0["address"].startswith("maya"):
            deposits[(i0["address"], amt)] += 1
            dep_total += amt
        elif a["type"] == "trade":
            wd_total += amt
            withdrawals.append([utc_ns(a["date"]), a["height"], i0["txID"], amt,
                                ";".join(f"{o['address']}:{o['coins'][0]['amount']}:{o['txID']}" for o in a["out"])])
        else:
            other.append([utc_ns(a["date"]), a["type"], i0["address"], i0["coins"]])
    record = fetch(f"{MAYANODE}/mayachain/trade/account/{addr}", cache=False)
    units = int(record[0]["units"]) if record else 0
    return acts, deposits, withdrawals, other, dep_total, wd_total, units


def main():
    header("04  Trade accounts used in the ZEC incident")
    summary = {}
    for label, addr in (("A", ACCOUNT_A), ("B", ACCOUNT_B)):
        acts, deps, wds, other, dt, wt, units = account(addr)
        print(f"\naccount {label}: {addr}")
        print(f"  actions {len(acts)}: {utc_ns(acts[0]['date'])} .. {utc_ns(acts[-1]['date'])} UTC")
        print("  deposits (sender, amount x count):")
        for (s, v), n in sorted(deps.items(), key=lambda kv: -kv[0][1] * kv[1]):
            print(f"    {s}  {zec(v)} x {n}")
        print(f"  total deposited {zec(dt)} ZEC; total withdrawn {zec(wt)} ZEC; "
              f"difference {zec(dt - wt)}; MAYAChain trade record {zec(units)} -> match: {dt - wt == units}")
        for w in wds:
            print(f"    withdrawal {w[0]}  {w[2][:12]}…  {zec(w[3])} ZEC -> {w[4][:110]}")
        if other:
            print("  other actions:", other[:5])
        write_csv(f"account_{label}_withdrawals.csv",
                  ["time_utc", "maya_height", "withdrawal_txid", "amount_zat", "payout(address:amount:txid)"], wds)
        summary[label] = {"address": addr, "actions": len(acts), "deposited_zat": dt, "withdrawn_zat": wt,
                          "trade_record_units": units,
                          "deposits": [[s, v, n] for (s, v), n in deps.items()], "withdrawals": wds}

    day = (1797292800 * 10**9, 1797379200 * 10**9)  # 2026-12-15 00:00 .. 2026-12-16 00:00 UTC
    refunds = [a for a in midgard_actions(f"address={REFUND_SENDER_B}") if a["type"] == "refund"
               and day[0] <= int(a["date"]) < day[1]]
    rows = []
    for a in refunds:
        md = (a.get("metadata") or {}).get("refund", {})
        rows.append([utc_ns(a["date"]), a["in"][0]["txID"], a["in"][0]["coins"][0]["amount"],
                     ";".join(f"{o['address']}:{o['coins'][0]['amount']}:{o['txID']}" for o in a["out"]),
                     md.get("memo", ""), md.get("reason", "")])
    print(f"\nrefunded swaps sent from {REFUND_SENDER_B} on 15 December: {len(rows)}")
    for r in rows:
        print(f"  {r[0]}  in {zec(r[2])} -> {r[3][:100]}")
    if rows:
        print(f"  memo: {rows[0][4]}")
        print(f"  refund reason: {rows[0][5][:120]}")
    write_csv("refunded_swaps.csv", ["time_utc", "inbound_txid", "inbound_zat", "refund(address:amount:txid)",
                                     "memo", "reason"], rows)
    summary["refunded_swaps"] = rows
    write_json("actor_accounts.json", summary)


if __name__ == "__main__":
    main()
