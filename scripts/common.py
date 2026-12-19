"""Shared helpers for the read-only ZEC evidence scripts.

Every script in this directory only performs HTTP GET queries against
public, read-only APIs. Nothing is signed, broadcast or submitted.

Responses are cached under ../cache so that a re-run does not hit the APIs
again. Set AUDIT_NO_CACHE=1 to force fresh queries. Blockchair's free API
rate-limits bursts, so uncached Blockchair requests are spaced out.
"""

import base64
import csv
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CACHE_DIR = os.path.join(ROOT, "cache")
EVIDENCE_DIR = os.path.join(ROOT, "evidence")
USER_AGENT = "maya-incident-audit/1.0 (read-only research)"

MAYANODE = "https://mayanode.mayachain.info"
MIDGARD = "https://midgard.mayachain.info/v2"
TENDERMINT = "https://tendermint.mayachain.info"
BLOCKCHAIR = "https://api.blockchair.com/zcash/dashboards"
GITLAB = "https://gitlab.com/api/v4"
COINGECKO = "https://api.coingecko.com/api/v3"

# MAYAChain Asgard vaults and their transparent ZEC addresses.
VAULTS = {
    "rgju0n3tcm": {
        "pubkey": "mayapub1addwnpepqtlu5fw4kfy263rvhlxe8gjfqtgymjd0avtscrekcdfyarh8qrgju0n3tcm",
        "ZEC": "t1Xb8hmoasL5wqQwnQKotWRhkwn22YWANXi",
    },
    "shjsm28zt8": {
        "pubkey": "mayapub1addwnpepqg23aru50fek4rkyxzh6dnxesw2fl4jjl3vuz3r6ytqffrv79shjsm28zt8",
        "ZEC": "t1WYfvm1oWGbUDtP1nE1QxJ4RioF47Fbjxe",
    },
    "gw7sks62ev": {
        "pubkey": "mayapub1addwnpepqwfr3pv4lta4p9vk8v9348tqzlxxt0fvdfm3lupgfp8wl7n6zgw7sks62ev",
        "ZEC": "t1Wk5v6TGRrCoRh2jf3K37eZbFn55asyabp",
    },
}
ZEC_VAULTS = {v["ZEC"]: k for k, v in VAULTS.items()}

# The two vault payouts that bifrost never observed (MAYAChain !933).
UNOBSERVED = {
    "c38ffc5d6f774ebc8fd4bc60877f723ee1b3b67df625dabfeaa2226c0095571a": "DF7347CEB9F6A97F01E2DEA7BB2916F2AA3355D17869B7BD9E801A411CE31F57",
    "3979701d74c56feaf3cbe9676f34dc7d9eb0459a387ceacb7070d501f5de5076": "4629CE5EC9F31463EB98B8B9BA17B3B922C8D23BA8EBD67E7AE90D6F66096873",
}
# Related, observed vault payouts (order matters: it is the cached request).
RELATED_PAYOUTS = [
    "b9b2d4bac63507468420d0da13b057d7b19f538572e5fb3e68d2362432ba9814",
    "cb19ea2620f2a308bd38bd079faf325aad34017b5e6c40f9a9253a705e2746ec",
    "e6151b83dfea98fb494c6ac5cb9e1db0cbe4194838cfe164153ac60b4fc9345f",
    "5ef47775b2802669e988189bf0523dbf919c166d54c09a971325a3654636a715",
    "40e355c08b4d81feac1f126526254ed692ad4ac139bb293174be1f29d32f31f9",
    "16019beb8596d67a2cb3eef1bb6e204070f3f62f8111c7e5286ca17f273ca74f",
    "845f8d9f9fe5b32a9daa689d21f4cf1cdd8b713e1298bc8628237e23cbdeb6cb",
    "1368fcb782705cdc4a14ac842d782aa781ba9438dbb5e49a6a149c21e370194a",
    "c9d6cef8c4d46c80b1eb51d4fd9b1da9cef5d54a796d87b7aab1211e8bb720a0",
]

# Accounts and addresses used around the incident.
ACCOUNT_A = "maya15hmpgfya06fv7mftt0l7dfp7qqs46jrx4n29aj"   # trade account, large withdrawals
FUNDER_A = "t1Y9R2c7hf8m7PKcQ82rPXGjEKCuJPYSLkz"            # funds ACCOUNT_A
DEST_A = "zs1j0fx5zz8dsujfqenv7savx8t7h96lz3y6hszfc92mxwy2ta36hldqshaydjh533jjecvuwpdv0q"
ACCOUNT_B = "maya10y9d07kxqcl3ylcqjgph68p3r4l2clpkl7tpk7"   # trade account, small refunds
FUNDER_B = "t1K5tsZv1pkcy13DdJbTyC5crJhcmPjMZGj"            # funds ACCOUNT_B
REFUND_SENDER_B = "t1RDCnMNpvVMfngtFkEYq38LxD9c7cQHGch"     # sends the refunded swaps
DEST_B = "zs1ym398xgsa73kmayxnkvu2z3yatqr66dw32j0rjq7xp0qxdjw3syn9yt9ta7ntsskj5ftv5vl99m"

_last_blockchair = [0.0]


def _cache_path(key):
    return os.path.join(CACHE_DIR, hashlib.sha256(key.encode()).hexdigest()[:32] + ".json")


def fetch(url, retries=5, timeout=90, cache=True):
    """GET and return parsed JSON, with caching and retries."""
    path = _cache_path(url)
    use_cache = cache and os.environ.get("AUDIT_NO_CACHE") != "1"
    if use_cache and os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    last = None
    for attempt in range(retries):
        if url.startswith(BLOCKCHAIR):
            wait = 4 - (time.time() - _last_blockchair[0])
            if wait > 0:
                time.sleep(wait)
            _last_blockchair[0] = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                parsed = json.loads(r.read().decode())
            if url.startswith(BLOCKCHAIR) and (parsed.get("context") or {}).get("code") != 200:
                raise RuntimeError(f"Blockchair: {(parsed.get('context') or {}).get('error')}")
            os.makedirs(CACHE_DIR, exist_ok=True)
            with open(path, "w") as f:
                json.dump(parsed, f)
            return parsed
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 401, 403, 404):
                raise
        except Exception as e:  # network hiccup, rate limit, bad JSON
            last = e
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"failed after {retries} attempts: {url}: {last}")


def blockchair_txs(hashes):
    """Blockchair transaction dashboards for a list of hashes (10 per request)."""
    out = {}
    for i in range(0, len(hashes), 10):
        chunk = hashes[i:i + 10]
        url = f"{BLOCKCHAIR}/transaction/{chunk[0]}" if len(chunk) == 1 else \
            f"{BLOCKCHAIR}/transactions/{','.join(chunk)}"
        out.update(fetch(url)["data"])
    return out


def op_return_text(script_hex):
    """Decode an OP_RETURN script to text (best effort)."""
    try:
        b = bytes.fromhex(script_hex or "")
    except ValueError:
        return ""
    if not b or b[0] != 0x6A:
        return ""
    b = b[1:]
    if not b:
        return ""
    n = b[0]
    if n < 0x4C:
        data = b[1:1 + n]
    elif n == 0x4C:
        data = b[2:2 + b[1]]
    elif n == 0x4D:
        data = b[3:3 + int.from_bytes(b[1:3], "little")]
    else:
        data = b[1:]
    return data.decode("utf8", "replace")


def decode_attr(s):
    """Tendermint event attributes may be plain or base64-encoded."""
    if s is None:
        return ""
    try:
        b = base64.b64decode(s, validate=True).decode("utf8")
        if b.isprintable():
            return b
    except Exception:
        pass
    return s


def tendermint_events(height):
    r = fetch(f"{TENDERMINT}/block_results?height={height}")["result"]
    raw = []
    for k in ("begin_block_events", "end_block_events", "finalize_block_events"):
        raw += r.get(k) or []
    for t in r.get("txs_results") or []:
        raw += t.get("events") or []
    return [(e["type"], {decode_attr(a.get("key")): decode_attr(a.get("value")) for a in e.get("attributes", [])}) for e in raw]


def block_time(height):
    return fetch(f"{TENDERMINT}/block?height={height}")["result"]["block"]["header"]["time"][:19].replace("T", " ")


def midgard_actions(params, max_pages=40):
    acts, token = [], None
    for _ in range(max_pages):
        url = f"{MIDGARD}/actions?{params}&limit=50" + (f"&nextPageToken={token}" if token else "")
        d = fetch(url)
        batch = d.get("actions", [])
        acts.extend(batch)
        token = d.get("meta", {}).get("nextPageToken")
        if not batch or not token:
            break
    uniq = {}
    for a in acts:
        uniq[(a["in"][0]["txID"] if a["in"] else a["date"], a["type"], a["height"], json.dumps(a["in"]))] = a
    return sorted(uniq.values(), key=lambda a: int(a["date"]))


def utc_ns(ns):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(int(ns) / 1e9))


def zec(zat):
    return f"{int(zat) / 1e8:.8f}"


def vault_of(pub):
    for k, v in VAULTS.items():
        if v["pubkey"] == pub:
            return k
    return pub[-10:] if pub else ""


def write_csv(name, header, rows):
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    with open(os.path.join(EVIDENCE_DIR, name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  wrote evidence/{name} ({len(rows)} rows)")


def write_json(name, obj):
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    with open(os.path.join(EVIDENCE_DIR, name), "w") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
    print(f"  wrote evidence/{name}")


def header(title):
    print("=" * 78)
    print(title)
    print("=" * 78)
    sys.stdout.flush()
