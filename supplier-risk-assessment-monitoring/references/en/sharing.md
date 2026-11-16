# Sharing

[中文](../sharing.md)

Share suppliers/checks/events CSVs linked by supplier_id. checks carry task_id/time/identity and six-category coverage; events retain evidence, versions and unread status. Repeated CSV imports are not automatically deduplicating updates.

Feishu tools preview, compare and incrementally synchronize with explicit target IDs/field mappings. Credentials belong in environment/system storage, not the skill. The authorized execution computer may create/update monitoring fields while preserving manual notes/status and deleting nothing. Remote reads are paginated, keys compared and writes verified; matching records are skipped on rerun.

There is no atomic lock between remote read/write, cross-table transaction or cross-computer lease. Feishu is shared output, while working suppliers/tasks reside in the designated computer's Excel/SQLite. Remote manual changes do not automatically merge locally and monitoring fields may be restored from local values. Stop the old machine and securely migrate confirmed local state before switching execution machines; shared tables alone cannot recover incomplete tasks.

Copy the full skill directory, not real state. Existing packager uses a whitelist and blank-template validation; inspect its inclusion list before creating a new bilingual distribution, since old ZIP files do not automatically receive new documents/licenses. Native loading/tool capabilities vary by Agent. Without file/command/web tools, a chat client may interpret uploaded results but cannot execute monitoring. No global settings are changed.
