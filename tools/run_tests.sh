#!/usr/bin/env bash
# run_tests.sh — run every span tool suite and sum assertions (WS-0).
# The green bar = every present suite passes. Suites not yet built are skipped
# (the other workstreams create test_span_tool.py / test_span_changes.py).
#
# Each suite is the hand-rolled ok()-counter harness ending in the exact line
#   ALL <N> ASSERTIONS PASSED
# from which this script extracts and sums N. No pytest, stdlib python only.
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
SUITES=(test_span_lib.py test_span_tool.py test_span_cost_v2.py test_span_changes.py test_span_hooks.py)

total=0
fail=0
for t in "${SUITES[@]}"; do
  f="$HERE/$t"
  if [ ! -f "$f" ]; then
    echo "skip: $t (not present)"
    continue
  fi
  echo "=== $t ==="
  if out="$(python3 "$f" 2>&1)"; then
    line="$(printf '%s\n' "$out" | tail -1)"
    echo "$line"
    n="$(printf '%s\n' "$out" | sed -n 's/^ALL \([0-9][0-9]*\) ASSERTIONS PASSED$/\1/p' | tail -1)"
    if [ -n "$n" ]; then
      total=$((total + n))
    else
      echo "WARN: $t passed but printed no assertion count"
    fi
  else
    printf '%s\n' "$out"
    echo "FAIL: $t"
    fail=1
  fi
done

echo "----"
if [ "$fail" -ne 0 ]; then
  echo "SUITE RED"
  exit 1
fi
echo "SUITE GREEN — $total assertions across all present suites"
