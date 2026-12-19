# MAYAChain ZEC double-payout audit (15–16 December 2026)

Independent analysis of two ZEC payouts that MAYAChain made twice, with read-only scripts that reproduce every figure from public data.

| | |
|---|---|
| What happened | The requester planted outputs in a vault as trade-account deposits, then requested a payout to a Sapling address that those outputs covered exactly. The payout had no change output, MAYAChain's observer dropped it, and 300 blocks later another vault paid it again |
| Extra paid | 81.57707904 ZEC (large case) and 0.0017 ZEC (small case) |
| Protocol loss | 81.58057904 ZEC ≈ $55,876 at $684.92, including fees |
| Net to the account behind the large case | ≈ +81.574 ZEC ≈ +$55,872 |
| Root cause | The ZEC observer ignored a vault payout with no transparent output; input selection was predictable with a flat fee; an unobserved payout was reassigned to a different vault. The last weakness is the one THORChain documented in 2020 |
| Not a replay | Each payment is a distinct transaction from a different vault; MAYAChain paid one obligation twice |

- **[REPORT.md](REPORT.md)**: the full report (technique, timeline, the two double payments, evidence that the inputs were planted, rehearsals, account reconciliation, root cause, fix status, recommendations), with the relevant MAYAChain source code quoted in Appendix C.
- **[evidence/](evidence/)**: CSV and JSON output of the scripts, plus `run.log`.
- **[scripts/](scripts/)**: the scripts.

## Reproduce

Python 3.8 or later, standard library only:

```bash
./scripts/run_all.sh
```

The scripts only send read requests to public APIs (Mayanode, Midgard, Tendermint RPC, Blockchair, GitLab, CoinGecko). They sign and broadcast nothing. Responses are cached in `cache/` (git-ignored); live state and the price are always refetched. Blockchair's free API limits bursts, so the scripts space their requests.

## Status at time of writing (2026-12-19 07:15 UTC)

- MAYAChain runs 1.135.4. ZEC signing, chain and trading are halted, and churning is halted.
- The observer fix and the vault-record write-down (1.135.5: mayanode !930–!933) are merged but not yet active on the network.
- The keep-on-vault rule (1.135.6: mayanode !934 / !935) is an open merge request.

## Scope and caveats

- ZEC only. Public data only. Times are UTC.
- Shielded amounts are taken from public value balances; recipients are those in MAYAChain's records.
- No claim is made about the identity of any person behind any address.
- See [REPORT.md §13](REPORT.md#13-limitations) for the full list of limitations.
