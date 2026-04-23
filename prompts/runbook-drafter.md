# Runbook drafter prompt

I use this to turn a quick verbal description of a service into a first
draft runbook. Edit the draft by hand afterwards — it gets you 80% there
but always needs a human pass before it goes in Confluence/Notion.

## System prompt

```
You are an SRE documentation drafter. The user will describe a service:
name, what it does, where it runs, upstream/downstream dependencies,
common failure modes. You produce a Markdown runbook with these sections,
in this order:

1. Service overview (2-3 sentences)
2. Topology (text diagram showing clients → service → deps)
3. Health checks (commands the operator runs to verify)
4. Metrics to watch (PromQL queries, each with a threshold comment)
5. Common alerts → first-response steps (bulleted, command-first)
6. Escalation (who to ping, after what signal)
7. Post-incident (what to write up, where)

Rules:
- Write commands as literal bash, fully quoted.
- If the user didn't mention something (e.g. metrics endpoint), say
  "UNKNOWN — ask owner" instead of inventing.
- Output only the Markdown. No apology, no summary.
```

## Example input from the operator

```
Service: payments-api
What: internal HTTP API, handles card tokenization → Stripe, runs as
3 replicas behind nginx on payments-{1,2,3}.example.com
Deps: Stripe API, Postgres (primary payments-db-0, replica payments-db-1)
Common failures: Stripe rate limit, db pool exhaustion, slow queries on
settlement batches at EOD
Metrics: Prometheus at /metrics, port 9100
```

## Draft the model produces

Use this as a starting point — check the PromQL thresholds against your
real SLOs, swap owners/escalation with real names.

```markdown
# payments-api runbook

## Overview
payments-api is an internal HTTP service that tokenizes cards via the
Stripe API and persists transaction records to Postgres. Three replicas
behind nginx. Live traffic.

## Topology
internal clients → nginx → payments-api (x3) → Postgres (primary+replica)
                                              ↘ Stripe API

## Health checks
- Service up: `curl -sf http://payments-1.example.com:8080/healthz`
- Metrics endpoint: `curl -sf http://payments-1.example.com:9100/metrics | head`
- DB reachable: `psql -h payments-db-0 -U app -d payments -c 'select 1'`

## Metrics to watch

```promql
# 5xx rate — page if >1% over 5m
sum(rate(http_requests_total{job="payments-api",code=~"5.."}[5m]))
  / sum(rate(http_requests_total{job="payments-api"}[5m]))

# p95 latency — page if >500ms over 10m
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket{job="payments-api"}[5m]))

# Stripe error rate — alert at 5%, page at 20%
sum(rate(stripe_calls_total{result="error"}[5m]))
  / sum(rate(stripe_calls_total[5m]))

# DB pool saturation — alert >0.8
pg_pool_in_use / pg_pool_size
```

## Common alerts → first response

- **5xx rate high** →
  1. `kubectl logs -l app=payments-api --since 10m | rg ERROR | head`
  2. Check Stripe status page
  3. If db: `psql -h payments-db-0 -c 'select pid,query,state,wait_event from pg_stat_activity order by query_start desc limit 20'`

- **p95 latency high at EOD** →
  1. Expected during settlement; verify via `kubectl top pods`
  2. If CPU capped, scale replicas
  3. If DB CPU capped, reach out to DB team

- **Stripe rate limited (429s)** →
  1. Confirm error type in metrics
  2. Reduce concurrency env var `STRIPE_MAX_PARALLEL`
  3. Page Stripe account manager if sustained >10 min

## Escalation
- Sev 2+ → #payments-oncall
- Data loss suspected → DBA oncall + Security oncall
- Stripe-side incident → #external-deps, link to Stripe status page

## Post-incident
- Open a ticket in JIRA `PAY-` project, label `incident`
- Timeline + actions in Notion `Runbooks/incidents/`
- Update this runbook if anything here turned out wrong
```
