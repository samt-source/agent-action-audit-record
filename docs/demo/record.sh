#!/usr/bin/env bash
# Rebuilds quickstart.gif from demo.sh.
# Needs asciinema (pip install "asciinema<3") and agg (github.com/asciinema/agg).
set -eu
cd "$(dirname "$0")"
cast=$(mktemp)
trap 'rm -f "$cast"' EXIT
asciinema rec --overwrite --quiet --cols 92 --rows 26 -c ./demo.sh "$cast"
agg --theme github-dark --font-size 16 --idle-time-limit 4 --last-frame-duration 4 "$cast" quickstart.gif
