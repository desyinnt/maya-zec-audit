#!/usr/bin/env python3
"""How MAYAChain scheduled, rescheduled and paid the two ZEC outbounds again.

For each of the two inbounds whose payout went unobserved: the request
(Midgard and /tx/details), the vault it was first assigned to, the
reassignment SigningTransactionPeriod (300 blocks) later, and the second,
observed payment.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (MAYANODE, MIDGARD, UNOBSERVED, block_time, fetch, header,  # noqa: E402
                    tendermint_events, vault_of, write_json, zec)


def scheduled_events(inhash, heights):
    found = []
    for h in heights:
        for typ, a in tendermint_events(h):
            if typ == "scheduled_outbound" and a.get("in_hash", "").upper() == inhash:
                found.append({"height": h, "time_utc": block_time(h), "vault": vault_of(a.get("vault_pub_key")),
                              "to": a.get("to_address"), "amount": a.get("coin_amount"), "memo": a.get("memo")})
    return found


def main():
    header("03  The two ZEC outbounds that were paid twice")
    out = {}
    for unobserved, inhash in UNOBSERVED.items():
        act = fetch(f"{MIDGARD}/actions?txid={inhash}")["actions"][0]
        det = fetch(f"{MAYANODE}/mayachain/tx/details/{inhash}")
        cons = int(det["consensus_height"])
        obh = int(det["outbound_height"])
        heights = sorted({cons, obh} | set(range(obh + 300, obh + 306)))
        sched = scheduled_events(inhash, heights)
        memo = (det.get("tx") or {}).get("tx", {}).get("memo", "")
        observed = [(o["id"], o.get("from_address"), o["coins"][0]["amount"]) for o in det.get("out_txs") or []]
        out[inhash] = {"type": act["type"], "request_time_utc": block_time(cons), "consensus_height": cons,
                       "outbound_height": obh, "inbound_memo": memo,
                       "inbound": [(i["address"], i["coins"]) for i in act["in"]],
                       "scheduled": sched, "unobserved_first_payment": unobserved,
                       "observed_payment": observed, "planned_actions": len(det.get("actions") or []),
                       "observed_at_height": act["out"][0].get("height") if act["out"] else None}
        print(f"\ninbound {inhash}")
        print(f"  {act['type']} requested {out[inhash]['request_time_utc']} UTC (MAYA {cons}); memo: {memo[:90]}")
        print(f"  from {act['in'][0]['address']}  {act['in'][0]['coins']}")
        for s in sched:
            print(f"  scheduled_outbound at MAYA {s['height']} ({s['time_utc']} UTC) -> vault …{s['vault']} "
                  f"{zec(s['amount'])} ZEC to {s['to'][:20]}…")
        print(f"  first payment (never observed): {unobserved}")
        for oid, frm, amt in observed:
            print(f"  observed payment: {oid} from {frm}  {zec(amt)} ZEC "
                  f"(observed at MAYA {out[inhash]['observed_at_height']})")
        print(f"  planned actions: {out[inhash]['planned_actions']}; MAYAChain records one payment, two were made")
    write_json("double_paid_outbounds.json", out)


if __name__ == "__main__":
    main()
