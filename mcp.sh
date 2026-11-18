#!/bin/bash
# usage: mcp.sh <agent#1-5> <tool> [json-args]      (tokens come from .env)
set -a; . "$(dirname "$0")/.env"; set +a
n=$1; tool=$2; args=${3:-'{}'}
tok_var="WOW_MCP_TOKEN_$n"
curl -sS -m 60 "${WOW_MCP_URL:-https://wow.agentnumber47.com/wowapi}" \
  -H "Authorization: Bearer ${!tok_var}" -H "X-Client-Id: linyesh-agent-$n" \
  -H 'content-type: application/json' \
  -d "{\"jsonrpc\":\"2.0\",\"id\":$RANDOM,\"method\":\"tools/call\",\"params\":{\"name\":\"$tool\",\"arguments\":$args}}"
echo
