# MAYAChain ZEC: planted inputs made two vault payouts invisible, and both were paid again (15–16 December 2026)

| | |
|---|---|
| Type | Independent incident analysis and audit, from public data only |
| Networks | MAYAChain mainnet and Zcash mainnet |
| Code reviewed | `gitlab.com/mayachain/mayanode`, branch `mainnet`: `c8639d89` (before the fix) and `3e272e957` (fix !930, v1.135.5) |
| Network version at time of writing | 1.135.4 (fixes in 1.135.5 / 1.135.6 not yet active) |
| Data snapshot | 2026-12-19 07:15 UTC |
| Times | **UTC** throughout (Vietnam time = UTC+7) |

Every figure and code excerpt here can be reproduced with the read-only scripts in [`scripts/`](scripts/). Their output is in [`evidence/`](evidence/). See [Appendix B](#appendix-b-reproducing-the-evidence).

---

## Contents

1. [Summary](#1-summary)
2. [How MAYAChain pays a ZEC outbound](#2-how-mayachain-pays-a-zec-outbound)
3. [The technique](#3-the-technique)
4. [Timeline](#4-timeline)
5. [The two double payments](#5-the-two-double-payments)
6. [Evidence that the inputs were planted](#6-evidence-that-the-inputs-were-planted)
7. [Rehearsals and failed attempts](#7-rehearsals-and-failed-attempts)
8. [Accounts, net result and who bore the loss](#8-accounts-net-result-and-who-bore-the-loss)
9. [Root cause](#9-root-cause)
10. [Not a replay](#10-not-a-replay)
11. [Fix status](#11-fix-status)
12. [Recommendations](#12-recommendations)
13. [Limitations](#13-limitations)
- [Appendix A: Address and transaction index](#appendix-a-address-and-transaction-index)
- [Appendix B: Reproducing the evidence](#appendix-b-reproducing-the-evidence)
- [Appendix C: Source code excerpts](#appendix-c-source-code-excerpts)

---

## 1. Summary

Two ZEC payouts from MAYAChain's Asgard vaults to Sapling addresses were never seen by MAYAChain's observer. MAYAChain treated them as unsigned, reassigned them to another vault 300 blocks later, and paid them a second time.

| | Large case | Small case |
|---|---|---|
| Request | Trade-account withdrawal `DF7347CE…`, 81.57707904 ZEC to `zs1j0fx5…` | Refund of swap `4629CE5E…`, 0.0017 ZEC to a Sapling receiver (`zs1ym398…`) |
| First payment (never observed) | `c38ffc5d…`, 2026-12-16 01:06:39, vault `…gw7sks62ev` | `3979701d…`, 2026-12-15 21:27:15, vault `…shjsm28zt8` |
| Second payment (observed) | `B9B2D4BA…`, 01:35:17, vault `…shjsm28zt8` | `40E355C0…`, 21:53:01, vault `…gw7sks62ev` |
| Paid extra | **81.57707904 ZEC** | 0.00170000 ZEC |

**This was not an accident.** In both cases the unobserved payout spent only outputs that the requester had sent to that vault minutes earlier as trade-account deposits (memo `TRADE+:<account>`). Their total equalled the payout plus the 0.0009 ZEC fee **to the zatoshi**, so the payout needed no change output. A vault payout to a Sapling address with no transparent output is exactly what MAYAChain's ZEC observer dropped (Appendix [C.1](#c1-the-observer-drops-a-shielded-transaction-without-a-vault-output)).

| | |
|---|---|
| Protocol loss | **81.58057904 ZEC ≈ $55,876** (two extra payments plus two 0.0009 ZEC fees), equal to the amount by which MAYAChain's vault records exceed the chain |
| Net to the account behind the large case | **≈ +81.574 ZEC ≈ +$55,872**, before about 0.02 ZEC of deposit fees |
| Who absorbed it | No slash took place, because the first payments were never observed. The vault records were left overstated, which tripped the ZEC solvency halt. MAYAChain states the loss comes out of unowned surplus |

USD at the snapshot price in `evidence/maya_status.json`: ZEC $684.92 (CoinGecko; MAYAChain's pool quotes $682.53).

The weakness that turned an unobserved payout into a second payment, reassigning an outbound to a different vault while the first vault's copy is still valid, is the same one behind MAYAChain's DASH incident of 18 December. THORChain documented it publicly in 2020.

---

## 2. How MAYAChain pays a ZEC outbound

MAYAChain's ZEC vaults hold transparent (`t1…`) funds. A payout to a Sapling address moves value from transparent inputs into the Sapling pool. If the inputs exceed the amount plus fee, the remainder returns to the vault as a transparent change output.

Four pieces of code decide what happened (quoted in [Appendix C](#appendix-c-source-code-excerpts)):

1. **The observer only keeps a shielded transaction that pays a vault** ([C.1](#c1-the-observer-drops-a-shielded-transaction-without-a-vault-output)). `ignoreShieldedTx` looked for a transparent output to an Asgard address. A normal payout has one, its change, and was kept. A payout with no change was dropped as `"shielded tx without asgard vout"`. MAYAChain never learned that it had been made.
2. **Inputs are chosen oldest first, and selection stops as soon as the amount is covered** ([C.2](#c2-inputs-are-chosen-oldest-first-and-selection-stops-once-the-amount-is-covered)). If the next inputs in line sum exactly to the payout plus fee, there is no change.
3. **An unobserved outbound is reassigned to a different vault after 300 blocks** ([C.3](#c3-no-observed-outbound-means-a-new-vault-and-a-different-one)). The first vault's transaction is already mined; nothing undoes it.
4. **Both payouts paid a fee of exactly 90,000 zatoshi**, whatever their input count; `/inbound_addresses` reports a ZEC `gas_rate` of 90000 at the time of writing. A requester could therefore compute the exact sum needed.

---

## 3. The technique

As reconstructed from the evidence in sections 5–7:

1. Open a MAYAChain trade account and fund it from a transparent address with a batch of outputs of chosen sizes, sent to one vault within a few seconds (`TRADE+:<account>` memos).
2. Arrange for those outputs to be the next ones the vault will select.
3. Request a payout to a Sapling address (a trade withdrawal, or a swap with an unreachable price limit so that it is refunded) whose amount plus the 90,000 zatoshi fee equals the planted outputs' total.
4. The vault spends exactly the planted outputs, with no change. The observer drops the transaction.
5. 300 blocks later MAYAChain reassigns the payout to another vault, which pays it again. That payment has change and is observed, so MAYAChain records one payment.

The trade account is debited once. The recipient receives twice.

---

## 4. Timeline

| Time (UTC) | Event |
|---|---|
| **14 Dec** 05:23 | Account A (`maya15hmpgfya0…`) first used, funded from `t1Y9R2c7…` |
| 14 Dec 05:34, 08:45 | Two small withdrawals to `zs1j0fx5…`, paid normally with change |
| 14 Dec 13:53 – 17:50 | Four withdrawals back to `t1Y9R2c7…` of almost exactly the sum of deposits made in equal-sized batches (16 × 10.17, 16 × 10.17, 2 × 81.37 and 3 × 27.12 ZEC). See [section 7](#7-rehearsals-and-failed-attempts) |
| **15 Dec** 20:07 – 20:34 | Account B (`maya10y9d07kxq…`) funded from `t1K5tsZv…` with 47 deposits of 0.0001625 ZEC |
| 20:21:36 | Swap from `t1RDCn…` with price limit `1e13` is refunded: 0.00169952 ZEC to Sapling, paid with change (normal) |
| 20:33:23 – 20:33:58 | 16 of account B's 0.0001625 ZEC deposits land on vault `…shjsm28zt8` (ZEC blocks 3680565–3680568) |
| 20:33:29 | Second refunded swap; paid at 21:02 by vault `…gw7sks62ev`, with change (normal) |
| 21:23:17 | Third refunded swap (`4629CE5E…`). Refund of 0.0017 ZEC scheduled to vault `…shjsm28zt8` |
| **21:27:15** | **`3979701d…`: the vault spends exactly the 16 planted outputs (0.0026 ZEC) into Sapling, with no change. Not observed** |
| 21:51:51 | MAYA 19730622: refund reassigned to vault `…gw7sks62ev` |
| 21:53:01 | `40E355C0…`: the refund is paid again, with change, and observed |
| 22:26 – 22:30 | Account A deposits dust (0.0001 ZEC each) and 2 × 40.75 ZEC; withdraws 81.50 ZEC at 22:30:50; paid at 22:39 with change (normal) |
| 22:44:50 | Account B deposits 21 × 0.00377 ZEC; fourth refunded swap; paid at 23:15 with change (normal) |
| 23:35:21 – 23:35:34 | **27 deposits from `t1Y9R2c7…` to vault `…gw7sks62ev`: 25 × 0.0001 ZEC and 2 × 40.78773952 ZEC** (ZEC blocks 3680998–3681000) |
| 23:41:32 | Account A withdraws 81.57777748 ZEC; paid at 23:48:56 by `…gw7sks62ev`, 17 inputs, with change (normal) |
| **16 Dec** 00:58:04 | Account A withdraws 81.57737808 ZEC (`DF7347CE…`). Payout of 81.57707904 ZEC scheduled to vault `…gw7sks62ev` |
| **01:06:39** | **`c38ffc5d…`: the vault spends exactly the 27 planted outputs (81.57797904 ZEC) into Sapling, with no change. Not observed** |
| 01:33:31 | MAYA 19732945: payout reassigned to vault `…shjsm28zt8` |
| 01:35:17 | `B9B2D4BA…`: 81.57707904 ZEC paid again, with change, and observed |

Sources: `evidence/unobserved_payouts.json`, `evidence/unobserved_payout_inputs.csv`, `evidence/double_paid_outbounds.json`, `evidence/account_A_withdrawals.csv`, `evidence/refunded_swaps.csv`.

---

## 5. The two double payments

| | Large case | Small case |
|---|---|---|
| Inbound | `DF7347CEB9F6A97F01E2DEA7BB2916F2AA3355D17869B7BD9E801A411CE31F57` | `4629CE5EC9F31463EB98B8B9BA17B3B922C8D23BA8EBD67E7AE90D6F66096873` |
| Type and memo | Trade withdrawal, `trade-:zs1j0fx5…` | Swap `SWAP:MAYA.CACAO:maya10y9d07kxq…/u12urm4…:1e13`, refunded because "emit asset … less than price limit 10000000000000" |
| Scheduled | MAYA 19732574 → vault `…gw7sks62ev` | MAYA 19730322 → vault `…shjsm28zt8` |
| First payment | `c38ffc5d6f774ebc8fd4bc60877f723ee1b3b67df625dabfeaa2226c0095571a`, ZEC block 3681237 | `3979701d74c56feaf3cbe9676f34dc7d9eb0459a387ceacb7070d501f5de5076`, ZEC block 3680703 |
| Its shape | 27 inputs (25 × 10,000 + 2 × 4,078,773,952 zat) = 8,157,797,904; no transparent output; 8,157,707,904 into Sapling; fee 90,000 | 16 inputs × 16,250 zat = 260,000; no transparent output; 170,000 into Sapling; fee 90,000 |
| Reassigned | MAYA 19732945 (01:33:31) → vault `…shjsm28zt8` | MAYA 19730622 (21:51:51) → vault `…gw7sks62ev` |
| Second payment | `B9B2D4BAC63507468420D0DA13B057D7B19F538572E5FB3E68D2362432BA9814`, 1 input, change to the vault | `40E355C08B4D81FEAC1F126526254ED692AD4AC139BB293174BE1F29D32F31F9`, 1 input, change to the vault |
| MAYAChain's record | One planned action, one observed payment | One planned action, one observed payment |

Every other related payout in `evidence/unobserved_payouts.json`, nine in all, has a transparent change output and was observed. Only the two payouts with no change went unobserved.

**On-chain confirmation of the loss.** MAYAChain's record for vault `…gw7sks62ev` is 1,178.26301446 ZEC; the address holds 1,096.68503542 ZEC. The difference, 81.57797904 ZEC, is exactly `c38ffc5d`'s inputs (`evidence/maya_status.json`). For `…shjsm28zt8` the chain currently holds 0.0526 ZEC *more* than the record, which is consistent with deposits arriving after ZEC observation stopped at ZEC height 3,681,330; its 0.0026 ZEC gap is therefore not directly visible.

---

## 6. Evidence that the inputs were planted

From `evidence/unobserved_payout_inputs.csv`, which lists every input of the two payouts and the transaction that created it:

| | `c38ffc5d…` (large) | `3979701d…` (small) |
|---|---|---|
| Inputs | 27 | 16 |
| Created by | 27 transactions, all from `t1Y9R2c7hf8m7PKcQ82rPXGjEKCuJPYSLkz` | 16 transactions, all from `t1K5tsZv1pkcy13DdJbTyC5crJhcmPjMZGj` |
| When | 23:35:21 – 23:35:34, ZEC blocks 3680998–3681000; about 1 h 31 min before the payout | 20:33:23 – 20:33:58, ZEC blocks 3680565–3680568; about 54 min before the payout |
| Memo on every one | `TRADE+:maya15hmpgfya06fv7mftt0l7dfp7qqs46jrx4n29aj` (account A) | `TRADE+:maya10y9d07kxqcl3ylcqjgph68p3r4l2clpkl7tpk7` (account B) |
| Sum vs. payout + fee | 8,157,797,904 = 8,157,707,904 + 90,000 | 260,000 = 170,000 + 90,000 |
| Who received the payout | Account A's own withdrawal address `zs1j0fx5…` | The refund address named in account B's swap memo |

Each payout spent nothing but the outputs its own requester had planted, the requester was the recipient, and the amounts were tuned to leave no change. The vault's previous payout in the large case (`CB19EA26…`, 23:48:56) had just consumed 17 of the vault's inputs; its own change output (ZEC block 3681040) is newer than the planted outputs, so under the oldest-first rule the planted outputs came first. We did not reconstruct the vault's complete set of unspent outputs at 00:58.

---

## 7. Rehearsals and failed attempts

The same accounts tried the pattern several times. Only two attempts produced a payout with no change.

**Account A, 14 December.** Deposits in equal-sized batches, each followed by a withdrawal to the transparent funding address of almost exactly the batch total:

| Batch deposited | Withdrawn to `t1Y9R2c7…` |
|---|---|
| 16 × 10.17193816 ZEC | 162.75181056 ZEC (13:53) |
| 16 × 10.17175750 ZEC | 162.74902000 ZEC (14:31) |
| 3 × 27.12370472 ZEC | 81.37401416 ZEC (17:00) |
| 2 × 81.36851416 ZEC | 162.73992832 ZEC (17:50) |

A transparent destination always produces an observable output, so these could not cause a loss. They are consistent with testing the input-selection pattern safely; this is an inference.

**15 December, attempts with change (observed normally):** refunds at 20:21 and 20:33, account A's 81.50 ZEC withdrawal at 22:30, account B's refund at 22:44 (after planting 21 × 0.00377 ZEC), and account A's 81.58 ZEC withdrawal at 23:41. In each, the vault used other inputs as well and returned change.

**Successful attempts:** the 21:23 refund (small case) and the 00:58 withdrawal (large case).

---

## 8. Accounts, net result and who bore the loss

**Account A** (`maya15hmpgfya06fv7mftt0l7dfp7qqs46jrx4n29aj`), from `evidence/actor_accounts.json`:

| | ZEC |
|---|---|
| Deposited (177 deposits, all from `t1Y9R2c7…`) | 814.37114206 |
| Withdrawn (9 withdrawals) | 814.36946618 |
| Left in the trade account (matches MAYAChain's record) | 0.00167588 |
| Paid out for the 9 withdrawals (after 0.00264342 outbound fees) | 814.36682276 |
| **Extra, unrecorded payment `c38ffc5d…`** | **81.57707904** |
| **Net** (received + left − deposited) | **+81.57443562 ≈ +$55,872** |

The net is before the on-chain fees of the deposit transactions themselves (0.0001 ZEC each in the transactions examined; about 0.02 ZEC for 177 deposits).

**Account B** (`maya10y9d07kxqcl3ylcqjgph68p3r4l2clpkl7tpk7`): 0.0868075 ZEC deposited in small outputs and never withdrawn, so it remains claimable. Its four refunded swaps put in 0.06570428 ZEC and got back 0.06621952 ZEC including the extra payment: **+0.0005 ZEC**. This case functioned as a test.

**MAYAChain.** Two extra payments of 81.57877904 ZEC plus two fees of 0.0009 ZEC: **81.58057904 ZEC ≈ $55,876**, matching MR !933's "record above chain" figures. No slash took place, because the unobserved payments never produced an observation to fail matching. Instead the vault records stayed above the chain, so every solvency report re-armed `SOLVENCYHALTZECCHAIN`. MAYAChain's MR !933 states that the ZEC still on chain covers the pool and trade accounts and that the loss comes out of unowned surplus.

**Are A and B the same operator?** No shared address or account links them on chain. They used the same technique within the same four hours, with interleaved timing. That is suggestive, not proof.

`t1RDCn…`, which sent account B's refunded swaps, has dozens of earlier MAYAChain swaps to many different recipients carrying affiliate fees, which suggests a wallet or swap service rather than an individual. The identity behind any address is not established.

---

## 9. Root cause

Three conditions combined:

1. **The observer could not see a vault payout with no transparent output** ([C.1](#c1-the-observer-drops-a-shielded-transaction-without-a-vault-output)). The filter, written for inbound shielded deposits, required a transparent output to a vault.
2. **Input selection was predictable and exact sums were reachable** ([C.2](#c2-inputs-are-chosen-oldest-first-and-selection-stops-once-the-amount-is-covered)). Anyone could add outputs to a vault through ordinary deposits, the order was deterministic, and the fee was flat. A requester could make the selected inputs sum exactly to the payout plus fee.
3. **An unobserved payout was reassigned to a different vault** ([C.3](#c3-no-observed-outbound-means-a-new-vault-and-a-different-one)). This is the same amplifier as in MAYAChain's DASH incident of 18 December, and in THORChain issues #631 (2020), #860 (2021) and #3365 (2026). Any failure to observe a mined payout within about 25 minutes becomes a second payment.

Condition 1 alone would have left an outbound stuck. Condition 3 turned it into a loss.

---

## 10. Not a replay

This incident has been referred to as a "ZEC replay". No transaction was replayed. Each payment is a distinct transaction spending distinct inputs, signed by a different vault. The duplicate comes from MAYAChain paying the same obligation twice.

MAYAChain has had genuine Zcash network-upgrade issues, which are a separate matter: signing under the wrong consensus branch ID after NU7 left outbounds stuck (!903, November 2026; Zcash's branch-ID replay protection made the network reject them); a June 2026 chain split left four outbounds only on an abandoned fork (!818); and #351 notes that signers could disagree on the branch near NU8. None of these is involved here.

---

## 11. Fix status

| Change | What it does | State |
|---|---|---|
| !930 (mainnet) / !931 (develop), v1.135.5 | The observer keeps a shielded transaction whose first transparent input is a vault, recovering recipient, amount and memo with the vault's outgoing viewing key ([C.4](#c4-the-fix-a-shielded-transaction-funded-by-a-vault-is-kept)). The signer refuses a vault payout with no transparent output. A missed vault spend is logged at Error with a counter | Merged 2026-12-17 |
| !932 / !933, v1.135.5 | One-off migration writing the two vault records down to their on-chain balances (`…gw7sks62ev` 117,826,301,446 → 109,668,503,542; `…shjsm28zt8` 89,776,299,216 → 89,776,039,216) | Merged 2026-12-18; runs when armed after upgrade |
| !925 / !927, v1.135.5 | Admin switch to stop all Sapling outputs before NU8, when ZIP 219 makes transparent-to-Sapling transfers invalid | Merged |
| !934 / !935, v1.135.6 | Keep an unsigned outbound on its own vault instead of reassigning it; part A of its migration repeats the ZEC write-down | Open |

At the time of writing the network runs 1.135.4, ZEC signing, chain and trading are halted, and churning is halted (`evidence/maya_status.json`).

MR !930's rollout note asks operators to audit every Asgard ZEC spend with no transparent output since 2026-12-16 before unhalting. The two payouts in this report fall on 15 and 16 December.

---

## 12. Recommendations

1. Do not unhalt ZEC before 1.135.5 is active and the write-down has run. Audit **all** vault ZEC spends with no transparent output since the vaults were created, not only since 16 December; the small case was on 15 December.
2. Keep the signer's refusal of no-change payouts even after the observer fix and after Sapling outputs are disabled, as defence in depth against any other path to an unobservable payout.
3. Remove the requester's control over input selection: do not let a payout's inputs sum exactly to amount plus fee, for example by always reserving a change output, or randomising the order among eligible inputs.
4. Treat inbound dust and batches of equal-sized deposits to one vault as a signal.
5. Ship the keep-on-vault rule (1.135.6) for every chain. An observer gap on any chain is otherwise a double payment.
6. Review the trade-account flows of `maya15hmpgfya0…` and the custodial relationships of the funding addresses with the platforms involved.

---

## 13. Limitations

- Read-only analysis of public APIs: Mayanode, Midgard, Tendermint RPC, Blockchair (Zcash), GitLab, CoinGecko. No transaction was created or broadcast. No exploit was run, and nothing was tested against any network.
- Shielded amounts and recipients are private on Zcash. The Sapling amounts used here are the transactions' public value balances, and the recipients are those named in MAYAChain's own records.
- The vault's complete set of unspent outputs at each payout was not reconstructed; the ordering argument in section 6 rests on the selection code and on the payouts that preceded each attempt.
- Intent and identity are not established. This report makes no claim about who controls any address, or whether accounts A and B share an operator.
- Blockchair's free API rate-limits bursts. Its responses used here are cached in the scripts' cache and were fetched on 2026-12-19.
- Fix descriptions are quoted from the merge requests; only the observer change was read in code.
- USD values move with prices; amounts in ZEC are exact.

---

## Appendix A: Address and transaction index

**MAYAChain Asgard vaults**

| Vault | Public key | ZEC address |
|---|---|---|
| `…rgju0n3tcm` | `mayapub1addwnpepqtlu5fw4kfy263rvhlxe8gjfqtgymjd0avtscrekcdfyarh8qrgju0n3tcm` | `t1Xb8hmoasL5wqQwnQKotWRhkwn22YWANXi` |
| `…shjsm28zt8` | `mayapub1addwnpepqg23aru50fek4rkyxzh6dnxesw2fl4jjl3vuz3r6ytqffrv79shjsm28zt8` | `t1WYfvm1oWGbUDtP1nE1QxJ4RioF47Fbjxe` |
| `…gw7sks62ev` | `mayapub1addwnpepqwfr3pv4lta4p9vk8v9348tqzlxxt0fvdfm3lupgfp8wl7n6zgw7sks62ev` | `t1Wk5v6TGRrCoRh2jf3K37eZbFn55asyabp` |

**Large case (account A)**

| Role | Value |
|---|---|
| Trade account | `maya15hmpgfya06fv7mftt0l7dfp7qqs46jrx4n29aj` |
| Funding address | `t1Y9R2c7hf8m7PKcQ82rPXGjEKCuJPYSLkz` |
| Withdrawal address | `zs1j0fx5zz8dsujfqenv7savx8t7h96lz3y6hszfc92mxwy2ta36hldqshaydjh533jjecvuwpdv0q` |
| Withdrawal | `DF7347CEB9F6A97F01E2DEA7BB2916F2AA3355D17869B7BD9E801A411CE31F57` |
| Unobserved payment | `c38ffc5d6f774ebc8fd4bc60877f723ee1b3b67df625dabfeaa2226c0095571a` |
| Second payment | `B9B2D4BAC63507468420D0DA13B057D7B19F538572E5FB3E68D2362432BA9814` |
| Planted inputs (27) | `evidence/unobserved_payout_inputs.csv` |
| All withdrawals | `evidence/account_A_withdrawals.csv` |

**Small case (account B)**

| Role | Value |
|---|---|
| Trade account | `maya10y9d07kxqcl3ylcqjgph68p3r4l2clpkl7tpk7` |
| Funding address | `t1K5tsZv1pkcy13DdJbTyC5crJhcmPjMZGj` |
| Sender of the refunded swaps | `t1RDCnMNpvVMfngtFkEYq38LxD9c7cQHGch` |
| Refund address (memo) | `u12urm4keq3d8ssh0cux3sxhgasvn3rmxdrh86xlrhzjstdkr78ehafxrg9d8lgdd68hugjktdlhdhsvqkrus8cr20wcktuxj08gn2sy9p`, paid to its Sapling receiver `zs1ym398xgsa73kmayxnkvu2z3yatqr66dw32j0rjq7xp0qxdjw3syn9yt9ta7ntsskj5ftv5vl99m` |
| Refunded swap | `4629CE5EC9F31463EB98B8B9BA17B3B922C8D23BA8EBD67E7AE90D6F66096873` |
| Unobserved payment | `3979701d74c56feaf3cbe9676f34dc7d9eb0459a387ceacb7070d501f5de5076` |
| Second payment | `40E355C08B4D81FEAC1F126526254ED692AD4AC139BB293174BE1F29D32F31F9` |
| All four refunded swaps | `evidence/refunded_swaps.csv` |

---

## Appendix B: Reproducing the evidence

Requirements: Python 3.8 or later, standard library only, and internet access.

```bash
./scripts/run_all.sh
```

| Script | Produces |
|---|---|
| `01_maya_status.py` | Version, ZEC halts, vault records vs. on-chain balances, ZEC price → `maya_status.json` |
| `02_unobserved_payouts.py` | The two unobserved payouts, the origin and memo of every input, and the shape of nine related observed payouts |
| `03_double_paid_outbounds.py` | The two requests, their scheduling and reassignment events, and the second payments |
| `04_actor_accounts.py` | Reconciliation of trade accounts A and B; the refunded swaps |
| `05_repo_timeline.py` | The public issue and merge request timeline |
| `06_source_excerpts.py` | The MAYAChain source lines quoted in Appendix C, fetched at the cited commits |

Responses are cached in `cache/`; set `AUDIT_NO_CACHE=1` to refetch. Live state (status, balances, price) is always refetched, so the price will differ from this report on a later run. Blockchair's free API limits bursts; the scripts space their requests, and a fresh run may still need to be repeated after a pause.

---

## Appendix C: Source code excerpts

Quoted from `gitlab.com/mayachain/mayanode`, branch `mainnet`. The vulnerable code is from commit [`c8639d89`](https://gitlab.com/mayachain/mayanode/-/tree/c8639d89c4bc27e93d1bd5b4408ed5fd8e8df825), the parent of the fix; the fix is from [`3e272e957`](https://gitlab.com/mayachain/mayanode/-/tree/3e272e957ce656133bf38946affdfa8ec2ff84d0). Indentation is reduced; the code is otherwise unchanged, and `// …` marks omitted lines. `scripts/06_source_excerpts.py` prints the same line ranges with line numbers (`evidence/source_excerpts.txt`).

### C.1 The observer drops a shielded transaction without a vault output

[`bifrost/pkg/chainclients/zcash/client.go:1286-1317`](https://gitlab.com/mayachain/mayanode/-/blob/c8639d89c4bc27e93d1bd5b4408ed5fd8e8df825/bifrost/pkg/chainclients/zcash/client.go#L1286-1317) @ `c8639d89`

```go
func (zc *Client) ignoreShieldedTx(tx *rpc.TxVerbose, height int64) (bool, string) {
	if len(tx.Vin) > 0 && tx.Vin[0].IsCoinBase() {
		return true, "coinbase transaction"
	}
	if tx.HasSprout() {
		return true, "ignore sprout tx"
	}
	// Allow shielded transactions when they match the "shielded -> transparent inbound" pattern
	hasInbound := false
	for idx, vout := range tx.Vout {
		amount, err := zec.ZecToUint(vout.Value)
		if err != nil {
			// …
			continue
		}
		if amount.IsZero() {
			continue
		}
		addrs := zc.getAddressesFromScriptPubKey(vout.ScriptPubKey)
		if len(addrs) == 1 && zc.isAsgardAddress(addrs[0]) {
			hasInbound = true
		}
	}
	if hasInbound {
		return false, ""
	}
	return true, "shielded tx without asgard vout"
}
```

The filter is written for inbound shielded deposits ("shielded -> transparent inbound"). It keeps a transaction only if a transparent output pays an Asgard address. A vault payout normally passes because of its change output. `c38ffc5d` and `3979701d` had no transparent output at all, so they were dropped and MAYAChain never saw them.

### C.2 Inputs are chosen oldest first, and selection stops once the amount is covered

[`bifrost/pkg/chainclients/zcash/signer.go:185-193`](https://gitlab.com/mayachain/mayanode/-/blob/c8639d89c4bc27e93d1bd5b4408ed5fd8e8df825/bifrost/pkg/chainclients/zcash/signer.go#L185-193), [`:247-251`](https://gitlab.com/mayachain/mayanode/-/blob/c8639d89c4bc27e93d1bd5b4408ed5fd8e8df825/bifrost/pkg/chainclients/zcash/signer.go#L247-251) @ `c8639d89`

```go
sort.Slice(eligible, func(i, j int) bool {
	if eligible[i].Height != eligible[j].Height {
		return eligible[i].Height < eligible[j].Height
	}
	if eligible[i].Txid != eligible[j].Txid {
		return eligible[i].Txid < eligible[j].Txid
	}
	return eligible[i].Vout < eligible[j].Vout
})
// …
	selected = append(selected, candidate)
	total = total.AddUint64(uint64(candidate.Value))
	if total.GTE(amount) && (!consolidate || int64(len(selected)) >= consolidationTarget) {
		break
	}
```

The order is fully deterministic: block height, then transaction id, then output index. Selection stops at the first input that brings the total to the target. With a flat fee, a requester who knows which outputs come next can choose a payout amount that the selected inputs cover exactly, leaving no change.

### C.3 No observed outbound means a new vault, and a different one

[`x/mayachain/manager_slasher_current.go:1579-1583`](https://gitlab.com/mayachain/mayanode/-/blob/c8639d89c4bc27e93d1bd5b4408ed5fd8e8df825/x/mayachain/manager_slasher_current.go#L1579-1583), [`:635-642`](https://gitlab.com/mayachain/mayanode/-/blob/c8639d89c4bc27e93d1bd5b4408ed5fd8e8df825/x/mayachain/manager_slasher_current.go#L635-642), [`:721-725`](https://gitlab.com/mayachain/mayanode/-/blob/c8639d89c4bc27e93d1bd5b4408ed5fd8e8df825/x/mayachain/manager_slasher_current.go#L721-725) @ `c8639d89`

```go
func (s *SlasherVCUR) needsNewVault(ctx cosmos.Context, mgr Manager, vault Vault, signingTransPeriod, startHeight int64, tx TxOutItem) bool {
	outhashes := mgr.Keeper().GetObservedLink(ctx, tx.InHash)
	if len(outhashes) == 0 {
		return true
	}
// …
rep := int(age / signingTransPeriod)
if vault.PubKey.Equals(available[rep%len(available)].PubKey) {
	// looks like the new vault is going to be the same as the
	// old vault, increment rep to ensure a differ asgard is
	// chosen (if there is more than one option)
	rep++
}
vault = available[rep%len(available)]
// …
// because the txout item has been rescheduled, thus mark the replaced tx out item as already send out, even it is not
// in this way bifrost will not send it out again cause node to be slashed.
// OUTHASH ONE-SHOT INVARIANT: this non-empty sentinel is what the gate above
// (tx.OutHash.IsEmpty) checks so the rescheduled item is not processed again.
txs.TxArray[i].OutHash = common.BlankTxID
```

Because the observer never reported `c38ffc5d` or `3979701d`, `GetObservedLink` was empty for both inbounds. After 300 blocks each payout was moved to a different vault (`…gw7sks62ev` → `…shjsm28zt8`, and `…shjsm28zt8` → `…gw7sks62ev`), which paid it again.

### C.4 The fix: a shielded transaction funded by a vault is kept

[`bifrost/pkg/chainclients/zcash/client.go:1342-1353`](https://gitlab.com/mayachain/mayanode/-/blob/3e272e957ce656133bf38946affdfa8ec2ff84d0/bifrost/pkg/chainclients/zcash/client.go#L1342-1353) @ `3e272e957`

```go
// A shielded tx that spends a vault input is an Asgard outbound (or
// consolidation) paying a shielded recipient with no transparent change.
// It must be observed: if bifrost drops it, MAYA never sees the outbound,
// treats it as unsigned, and reschedules it, which pays the recipient a
// second time. Resolve the sender from the first transparent input.
if len(tx.Vin) > 0 && tx.Vin[0].Txid != "" {
	sender, err := zc.getSender(tx)
	switch {
	case err == nil:
		if zc.isAsgardAddress(sender) {
			return false, "", nil
		}
```

The fix's own comment describes this incident's mechanism. It closes the observer gap. It does not change C.2 or C.3; the keep-on-vault rule in 1.135.6 addresses C.3.
