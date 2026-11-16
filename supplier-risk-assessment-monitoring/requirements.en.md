# Requirements baseline — English edition
[中文](requirements.md)

For sourcing users, import domestic/overseas supplier identities from Excel and monitor public entity-level risk on one uniform schedule (monthly by default; quarterly/annual optional). Planned scope is about 1,000 suppliers. Stable supplier IDs and registration identities prevent same-name confusion; aliases support matching. Check due work only when the skill is loaded/called; no automatic boot task/cloud service is implied.

The Agent performs real public research across news, litigation, environmental, financial, sanctions and ESG categories; local scripts manage imports, frozen task batches, evidence, versions and unread alerts. Record source/date/identity basis, verification and coverage independently. No public finding is not a no-risk guarantee. No ownership look-through or automatic legal/trade decision is implemented.

Preserve valid identifiers, reject duplicate/invalid imports, resume active tasks and save each batch. A task is not complete merely because suppliers were queued. Periods use Asia/Shanghai and actual completion dates; a manual round also updates due scheduling. Event updates retain history, changed content re-alerts and unchanged content does not.

Each completed round produces one Word summary with the complete Excel workbook embedded and a readable preview. Workbook includes summary, supplier results, events and coverage; body highlights up to five priority events, retaining all detail in Excel. Dates/counts come from actual state, and outputs require visual/embedded-object verification.

Feishu sharing covers suppliers/checks/events, target-specific field mappings and explicitly authorized incremental creation/update, retaining manual workflow fields and no deletion. Sync is off by default; credentials remain local. Support local work when remote capability is unavailable and never report failed sync as complete. Only one designated computer executes; SQLite is not a distributed lock, and Feishu is not automatic two-way task/master-data recovery.

Portable files must contain blank templates and rules/tools only, not real suppliers, history, credentials or machine-specific dependency paths. Client discovery/network/report capabilities must be tested separately; no blanket cross-Agent compatibility claim. Detailed commands/schema and limitations are in references/en/operations.md and the original requirements.
