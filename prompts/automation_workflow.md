# Automation workflow — daily parcel SLA sweep

1. Export yesterday's parcels from each courier panel as CSV with columns:
   `parcel_id,courier,zone,dispatched_at,status,last_update_at,cod_amount`.
2. Merge the exports into one file (any spreadsheet or `cat`).
3. Run: `parcel-sla-guard parcels.csv --strict --format json > report.json`
4. Exit code 2 means overdue/stuck parcels exist: send the generated
   per-courier escalation draft, then customer updates for overdue parcels.
5. Schedule it every morning (cron / Task Scheduler / GitHub Actions) so
   stuck parcels surface before customers message "koi amar parcel?".
6. Weekly: compare `by_courier` on-time rate and average delivery days
   before deciding courier volume splits — measure, do not assume.
