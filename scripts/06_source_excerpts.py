#!/usr/bin/env python3
"""Print the MAYAChain source lines quoted in REPORT.md Appendix C.

The vulnerable code is quoted from commit c8639d89 on branch mainnet, the
parent of the fix commit 3e272e957 (MR !930). The fixed observer filter is
quoted from 3e272e957 for comparison.
"""

import hashlib
import os
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CACHE_DIR, EVIDENCE_DIR, GITLAB, USER_AGENT, header  # noqa: E402

PROJECT = "mayachain/mayanode"
BEFORE = "c8639d89c4bc27e93d1bd5b4408ed5fd8e8df825"  # mainnet, before the fix
AFTER = "3e272e957ce656133bf38946affdfa8ec2ff84d0"   # mainnet, !930 merged (v1.135.5)

CLIENT = "bifrost/pkg/chainclients/zcash/client.go"
SIGNER = "bifrost/pkg/chainclients/zcash/signer.go"
SLASHER = "x/mayachain/manager_slasher_current.go"

# (label, commit, file, first line, last line) - must match REPORT.md Appendix C.
EXCERPTS = [
    ("C.1 observer drops a shielded tx without a vault output", BEFORE, CLIENT, 1286, 1317),
    ("C.2 inputs ordered oldest first", BEFORE, SIGNER, 185, 193),
    ("C.2 selection stops once the amount is covered", BEFORE, SIGNER, 247, 251),
    ("C.3 no observed outbound means a new vault", BEFORE, SLASHER, 1579, 1583),
    ("C.3 a different vault is chosen", BEFORE, SLASHER, 635, 642),
    ("C.3 the old item is marked as sent", BEFORE, SLASHER, 721, 725),
    ("C.4 the fix: a vault-funded shielded tx is kept", AFTER, CLIENT, 1342, 1353),
]


def raw_file(commit, path):
    key = f"gitlab-raw|{PROJECT}|{commit}|{path}"
    cache = os.path.join(CACHE_DIR, hashlib.sha256(key.encode()).hexdigest()[:32] + ".txt")
    if os.path.exists(cache) and os.environ.get("AUDIT_NO_CACHE") != "1":
        with open(cache) as f:
            return f.read()
    url = (f"{GITLAB}/projects/{urllib.parse.quote(PROJECT, safe='')}/repository/files/"
           f"{urllib.parse.quote(path, safe='')}/raw?ref={commit}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=90) as r:
        text = r.read().decode()
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(cache, "w") as f:
        f.write(text)
    return text


def main():
    header("06  MAYAChain source excerpts")
    files = {(c, p): raw_file(c, p).split("\n") for _, c, p, _, _ in EXCERPTS}
    out = []
    for label, commit, path, a, b in EXCERPTS:
        link = f"https://gitlab.com/{PROJECT}/-/blob/{commit}/{path}#L{a}-{b}"
        out.append(f"--- {label}: {path}:{a}-{b} @ {commit[:9]}\n    {link}")
        for n in range(a, b + 1):
            out.append(f"{n:5d}  {files[(commit, path)][n - 1]}")
        out.append("")
    text = "\n".join(out)
    print(text)
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    with open(os.path.join(EVIDENCE_DIR, "source_excerpts.txt"), "w") as f:
        f.write(text + "\n")
    print("  wrote evidence/source_excerpts.txt")


if __name__ == "__main__":
    main()
