#!/usr/bin/env python3
"""Public record around the ZEC incident in the MAYAChain and THORChain repositories."""

import os
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import GITLAB, fetch, header, write_csv  # noqa: E402

ITEMS = [
    ("thorchain/thornode", "issues", 631),
    ("thorchain/thornode", "issues", 860),
    ("thorchain/thornode", "issues", 3365),
    ("thorchain/thornode", "merge_requests", 5156),
    ("mayachain/mayanode", "merge_requests", 818),
    ("mayachain/mayanode", "issues", 274),
    ("mayachain/mayanode", "merge_requests", 903),
    ("mayachain/mayanode", "issues", 351),
    ("mayachain/mayanode", "merge_requests", 923),
    ("mayachain/mayanode", "merge_requests", 925),
    ("mayachain/mayanode", "merge_requests", 927),
    ("mayachain/mayanode", "merge_requests", 928),
    ("mayachain/mayanode", "merge_requests", 929),
    ("mayachain/mayanode", "merge_requests", 930),
    ("mayachain/mayanode", "merge_requests", 931),
    ("mayachain/mayanode", "merge_requests", 932),
    ("mayachain/mayanode", "merge_requests", 933),
    ("mayachain/mayanode", "merge_requests", 934),
]


def main():
    header("05  Public issue / merge request timeline")
    rows = []
    for project, kind, iid in ITEMS:
        p = urllib.parse.quote(project, safe="")
        d = fetch(f"{GITLAB}/projects/{p}/{kind}/{iid}")
        ref = ("#" if kind == "issues" else "!") + str(iid)
        rows.append([d["created_at"][:16].replace("T", " "), project, ref, d["author"]["username"], d["state"],
                     (d.get("merged_at") or d.get("closed_at") or "")[:16].replace("T", " "), d["title"], d["web_url"]])
    rows.sort()
    for r in rows:
        print(f"  {r[0]}  {r[1]:20s} {r[2]:6s} {r[4]:7s} {r[5]:16s} {r[3]:16s} {r[6][:72]}")
    write_csv("repo_timeline.csv",
              ["created_utc", "project", "ref", "author", "state", "merged_or_closed_utc", "title", "url"], rows)


if __name__ == "__main__":
    main()
