# ai-ops-toolkit

Small, practical pieces for plugging a **local** LLM (Ollama) into ops
work. Not a framework. Not a "platform". Not autonomous. Just four things
I use while on-call.

The philosophy:

> The LLM is a junior SRE with read access and no hands. It drafts.
> You approve. You run the commands.

## What's inside

| File | Purpose |
|---|---|
| `prompts/incident-triage.md`  | System prompt — first-pass incident read from raw logs + alerts |
| `prompts/runbook-drafter.md`  | System prompt — turn a verbal service description into a runbook skeleton |
| `scripts/loganalyze.sh`       | Bash — pipe `journalctl` tail of a unit into Ollama, print triage |
| `scripts/sre-weekly.py`       | Python — grab a week of Prometheus queries, have Ollama write a report |
| `examples/ollama-setup.md`    | Minimal Ollama install + model notes |

## Why local, not ChatGPT/Claude

- **Logs stay on the box.** No contract with the vendor about what
  counts as "confidential". No accidental PII egress.
- **No per-request latency over the internet.** On a 4060 Ti I get
  triage drafts in 2-3 seconds; on CPU, 30.
- **Works offline.** A colo box with no outbound HTTPS still runs this.

The tradeoff is quality. `llama3.1:8b` is not GPT-4. It drafts fast and
often right; it sometimes misreads. That's why the human approves every
command.

## Typical use

```bash
# Something broke; let me see the last 500 lines interpreted
LLM_MODEL=llama3.1:8b ./scripts/loganalyze.sh nginx

# Friday: generate the week's report
PROM_URL=http://localhost:9090 ./scripts/sre-weekly.py > report-$(date +%F).md
```

## What this toolkit is NOT

- Not agentic. Nothing here writes to disk beyond stdout or runs
  shell commands on your behalf.
- Not secret sauce. The prompts are plain text; the scripts are under 200 lines.
- Not pretending to be a SIEM. A real security pipeline needs more than
  an LLM reading a log tail.

## License

MIT
