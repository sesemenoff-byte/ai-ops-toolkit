# Ollama — minimal setup for this toolkit

These scripts assume a local Ollama at `http://127.0.0.1:11434` with a
chat-capable model pulled. Nothing exotic — the point is keeping
triage/runbook drafts on-box, not calling external APIs with your logs.

## Install

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

On a GPU box it'll use CUDA/ROCm automatically; on CPU it's still usable
for small models.

## Pull a model

```bash
# Good baseline on a 16GB+ GPU or 32GB RAM CPU
ollama pull llama3.1:8b

# Smaller/faster (laptop-friendly)
ollama pull llama3.2:3b

# Better reasoning if you have the VRAM (64GB+ RAM or 24GB VRAM)
ollama pull qwen2.5:14b
```

## Verify

```bash
curl -s http://127.0.0.1:11434/api/tags | jq '.models[].name'
```

## Systemd unit (if you installed from the .tar.gz manually)

The install script sets this up for you, but if not:

```ini
[Unit]
Description=Ollama local LLM server
After=network-online.target

[Service]
ExecStart=/usr/local/bin/ollama serve
User=ollama
Group=ollama
Restart=on-failure
Environment="OLLAMA_HOST=127.0.0.1:11434"

[Install]
WantedBy=multi-user.target
```

## Pitfalls

- **Don't expose the port publicly.** Ollama has no auth. Firewall to
  localhost or tunnel over WireGuard.
- **Models are big.** `llama3.1:8b` is ~5 GB pulled, unpacks to more.
  Check `df -h` before pulling three.
- **CPU inference is slow.** A 500-line log tail on CPU can take 30-60s.
  Plan batch jobs (like `sre-weekly.py`) accordingly; avoid chaining many
  synchronous model calls from ops scripts.
