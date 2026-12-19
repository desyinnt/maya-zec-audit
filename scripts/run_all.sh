#!/usr/bin/env bash
# Run every evidence script. Read-only: only public HTTP queries are made.
# Output goes to ../evidence and a log to ../evidence/run.log.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p ../evidence
{
  for s in 01_maya_status.py 02_unobserved_payouts.py 03_double_paid_outbounds.py \
           04_actor_accounts.py 05_repo_timeline.py 06_source_excerpts.py; do
    python3 "$s"
    echo
  done
} 2>&1 | tee ../evidence/run.log
