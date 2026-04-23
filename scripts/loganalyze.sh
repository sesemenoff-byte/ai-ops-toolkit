#!/usr/bin/env bash
# loganalyze.sh — pipe the tail of a journalctl unit into a local LLM
# (via Ollama) and print a triage summary.
#
# Usage:
#   loganalyze.sh <systemd-unit>                 # last 500 lines
#   loganalyze.sh <systemd-unit> <line_count>
#
# Requires: ollama running locally, a model pulled (default llama3.1:8b)
# Override the model with LLM_MODEL=<model>.
#
# Sends ONLY the log tail — no host identifiers beyond unit name.

set -euo pipefail

UNIT="${1:?usage: loganalyze.sh <systemd-unit> [line_count]}"
LINES="${2:-500}"
MODEL="${LLM_MODEL:-llama3.1:8b}"
OLLAMA_HOST="${OLLAMA_HOST:-http://127.0.0.1:11434}"

if ! command -v ollama >/dev/null; then
  echo "ollama CLI not installed" >&2
  exit 2
fi

LOGS="$(journalctl -u "$UNIT" -n "$LINES" --no-pager --output=short 2>&1 || true)"
if [[ -z "$LOGS" ]]; then
  echo "no logs for unit: $UNIT" >&2
  exit 1
fi

SYSTEM_PROMPT='You are an SRE triage assistant. Read the journalctl output
below and return EXACTLY this Markdown, nothing else:

1. **Verdict** — healthy / degraded / broken / not-enough-data
2. **Top 3 error patterns** — line count + one-line summary each
3. **First 3 commands** to investigate, full bash, safest first
4. **What to ask the owner** — up to 3 bullets

Never invent log lines. Never suggest destructive commands in the first three.'

PAYLOAD=$(jq -n \
  --arg model "$MODEL" \
  --arg system "$SYSTEM_PROMPT" \
  --arg user "Unit: $UNIT\n\nLogs (last $LINES lines):\n\n$LOGS" \
  '{model: $model, stream: false,
    messages: [{role:"system",content:$system},{role:"user",content:$user}]}')

RESP=$(curl -fsS "$OLLAMA_HOST/api/chat" \
  -H 'Content-Type: application/json' \
  --data-binary "$PAYLOAD")

echo "$RESP" | jq -r '.message.content'
