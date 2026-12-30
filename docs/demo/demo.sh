#!/usr/bin/env bash
# The commands shown in quickstart.gif. Everything here really runs.
# Run it from the repo root after `pip install .`
set -u
root=$(cd "$(dirname "$0")/../.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp "$root/examples/agent-email-pre-approval.json" "$work/email.json"
cd "$work" || exit 1

type_out() {
  printf '\033[1;32m$\033[0m '
  for ((i = 0; i < ${#1}; i++)); do printf '%s' "${1:i:1}"; sleep "${TYPE_DELAY:-0.03}"; done
  printf '\n'
}
run() { type_out "$1"; eval "$1"; sleep "${2:-1.2}"; printf '\n'; }
note() { printf '\033[2m# %s\033[0m\n' "$1"; sleep 0.8; }

note "An agent sent an email after someone approved it. Check the record."
run "aaar validate email.json"
run "aaar review email.json"

note "Add it to the log and keep the latest hash somewhere else."
run 'head=$(aaar append audit.jsonl email.json); echo $head'
run 'aaar verify audit.jsonl --head $head' 1.8

note "Now someone quietly changes the approver in the log."
run "sed -i.bak 's/\"approver_id\": *\"[^\"]*\"/\"approver_id\":\"person:someone-else\"/' audit.jsonl"
run 'aaar verify audit.jsonl --head $head' 4
