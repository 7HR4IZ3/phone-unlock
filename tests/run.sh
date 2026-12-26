#!/usr/bin/env bash
# Runs the four test sets together (about a minute). They use fake Bluetooth and lock
# screen commands from bin/, their own ports and temporary folders, so the real service
# and lock screen aren't touched. Needs Firefox, and "npm ci" in ../src first.
cd "$(dirname "$0")" || exit 1
sets=(page shortcut local usb)
for t in "${sets[@]}"; do timeout 90 node "$t.mjs" > "out-$t.txt" 2>&1 & done
wait
bad=0
for t in "${sets[@]}"; do
  echo "$t: $(grep -c ^PASS "out-$t.txt") passed, $(tail -1 "out-$t.txt")"
  grep ^FAIL "out-$t.txt"
  [ "$(tail -1 "out-$t.txt")" = 'ALL PASSED' ] || bad=1
done
exit $bad
