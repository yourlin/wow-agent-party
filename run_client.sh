#!/bin/bash
# Launch the benilla client over the workshop tunnel with the spectator account.
# Secrets (BENILLA_TUNNEL_*, WOW_USER, WOW_PASS) come from .env — see .env.example.
ROOT="$(cd "$(dirname "$0")" && pwd)"
set -a; . "$ROOT/.env"; set +a
: "${BENILLA_TUNNEL_KEY:?set in .env}" "${WOW_USER:?set in .env}" "${WOW_PASS:?set in .env}"
cd "$ROOT/benilla"
WOW_DATA="$ROOT/wow_data/wow_data_121/Data" \
BENILLA_HOME="$HOME/benilla-home" \
exec rustup run 1.98.1 cargo run --profile play -p benilla
