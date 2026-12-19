<p align="center"><img src="assets/banner.svg" alt="Parcel SLA Guard" width="100%"></p>

# Parcel SLA Guard

**Find overdue, stuck and at-risk courier parcels from a CSV export — before customers ask "koi amar parcel?"**

[![License: MIT](https://img.shields.io/badge/License-MIT-gold.svg)](LICENSE)
[![CI](https://github.com/abusamet/parcel-sla-guard/actions/workflows/ci.yml/badge.svg)](https://github.com/abusamet/parcel-sla-guard/actions/workflows/ci.yml)
![Version](https://img.shields.io/badge/version-0.1.0-navy.svg)
![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)
![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)

## Why This Exists

Bangladesh F-commerce sellers split parcels across several couriers — a metro specialist for Dhaka, a national network for district and upazila orders. That means three panels, three status vocabularies, and no single view of which parcels are quietly ageing in a hub. A late parcel is not just a late delivery: it is COD cash locked up, a customer messaging your page, and a refusal risk that grows every day.

Parcel SLA Guard takes the CSV you already export, normalises English/Bangla status wording, and classifies every parcel against **the delivery promise you made** — fully offline, no courier API keys, no account.

## Key Features

- **SLA classification** — `delivered_on_time`, `delivered_late`, `on_track`, `at_risk`, `overdue`, `stuck` (no update for 48h by default), `returning`, `return_overdue`, `on_hold`, `lost`, `damaged`.
- **Your promise, your thresholds** — zone defaults (inside Dhaka 2d, suburban 3d, outside Dhaka 5d, remote 7d) are starting points you override; they are not courier claims.
- **Per-courier scoreboard** — total, overdue, stuck, on-time rate, average delivery days, and COD taka at risk, so volume-split decisions use your own data.
- **Ready-to-send drafts** — one escalation message per courier plus calm customer updates, in English and Bangla.
- **Automation-friendly** — JSON output and `--strict` exit code 2 when anything is overdue/stuck, for cron or CI sweeps.
- **Zero dependencies** — Python 3.9+ standard library only.

## Architecture

<p align="center"><img src="assets/architecture.svg" alt="Architecture" width="100%"></p>

CSV export → status/date/zone normalisation → SLA classification → text/JSON report with escalation drafts. Nothing leaves your machine.

## Quick Start

```bash
git clone https://github.com/abusamet/parcel-sla-guard.git
cd parcel-sla-guard
PYTHONPATH=src python3 -m parcel_sla_guard examples/parcels.csv --as-of 2026-12-19
```

Output (verified against the bundled fictional example):

```text
Parcel SLA report — 2026-12-19
Total parcels: 5
  delivered_on_time: 1
  on_track: 2
  overdue: 1
  return_overdue: 1
COD at risk (overdue): Tk 5,500
Needs attention:
  [overdue] DEMO-002 · Pathao · 5d — 3 day(s) past the 2-day promise; no status update for 96 hours
  [return_overdue] DEMO-004 · Steadfast · 9d — return in transit 9 days (limit 7)
```

Bangla report and JSON:

```bash
PYTHONPATH=src python3 -m parcel_sla_guard examples/parcels.csv --as-of 2026-12-19 --lang bn
PYTHONPATH=src python3 -m parcel_sla_guard examples/parcels.csv --as-of 2026-12-19 --format json --strict
```

Library use:

```python
from parcel_sla_guard import analyze_csv, render_report
report = analyze_csv("parcels.csv", as_of="2026-12-19")
print(render_report(report, lang="bn"))
print(report["by_courier"])
```

### CSV format

Required: a parcel id column (`parcel_id` / `tracking_id` / `consignment_id` / `invoice` / `order_id`) and a dispatch date (`dispatched_at` / `dispatch_date` / `booked_at`). Optional: `courier`, `zone`, `status`, `last_update_at`, `delivered_at`, `promised_days`, `cod_amount`. Dates as `YYYY-MM-DD` (also `DD/MM/YYYY`).

## Agentic Prompts & Automation

- [`prompts/system_agent.md`](prompts/system_agent.md) — system prompt for an operations agent that turns the JSON report into escalations and customer updates without inventing courier facts.
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) — the daily morning sweep: export, merge, run with `--strict`, send drafts, review courier scoreboards weekly.

## Honest Limitations

- It reads exports; it does not call courier APIs or track parcels live.
- Zone day defaults are configurable starting points, not any courier's official promise — set them to what you tell customers.
- Age is counted in calendar days; public-holiday calendars are not modelled yet.
- Unknown status wording is flagged, never guessed.

## Roadmap

- Holiday-aware business-day ageing (Bangladesh calendar)
- Per-zone promise profiles saved as a config file
- Weekly courier comparison report (Markdown/HTML)
- Optional MCP server wrapper for agent workflows

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). New courier status wording is especially welcome — include a fictionalised CSV row and a test.

## License

MIT — Copyright (c) 2026 Abu Samet Ibna Haque. See [LICENSE](LICENSE).
