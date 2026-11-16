# Monthly Workflow

[中文](../monthly-workflow.md)

Load/call the skill explicitly; opening an Agent alone does not guarantee a trigger. Import revised supplier Excel, run status, start due work (or start --force for a manual round), resume active work, research/record batches and view alerts. Generate one complete Word summary/embedded Excel only after completion.

Preview: `python3 scripts/preview_feishu_sync.py --state local-state --output exports/飞书同步预览.json`. Compare: `python3 scripts/compare_feishu_sync.py --preview exports/飞书同步预览.json --output exports/飞书差异对比.json`. The latter requires credentials/read permissions. Wholly blank remote rows are ignored, not deleted; populated rows missing unique IDs stop the process. Preview files contain business data.

`python3 scripts/sync_feishu.py --preview exports/飞书同步预览.json` performs offline validation by default. Add `--check-online` for read-only remote differences (cannot combine with --execute). Actual writes require target-scoped explicit authorization, sync_enabled=true, create/update permissions and `--execute`. Recheck remote fields before each mutation; stop if changed externally, preserve manual fields, retain remote-only records and verify each write. Logs remain local. On partial failure reread/recompare; do not blindly append again.

The historical initial uploader is not the general sync path. Thousand-record no-change, timeout/rerun and concurrency simulations are not thousand-supplier online performance tests. Each mutation currently rereads the table, and a race window remains; use one executor and avoid simultaneous manual edits.

`python3 scripts/pull_feishu_suppliers.py --output exports/飞书供应商待核对.xlsx` is a read-only export, refuses overwrite and validates key/basic fields. Review differences and explicitly choose remote data before monitor import. Later import validates credit codes/countries, updates by ID and does not implicitly delete. This is not automatic two-way merging or shared-task recovery. Configure each new machine's target/mappings/credentials separately; never ship secrets or use synchronized SQLite as a distributed lock.
