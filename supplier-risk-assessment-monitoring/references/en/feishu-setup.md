# Feishu Setup

[中文](../feishu-setup.md)

Feishu is optional and sync is disabled by default. Read the original [Chinese setup guide](../feishu-setup.md) for its exact configuration keys, field mappings and step-by-step interface labels; this English overview does not invent alternate schema names.

Prepare a user-controlled shared Base with suppliers, checks and events tables; retain stable IDs and required monitoring columns and distinguish manual workflow status/notes from synchronized fields. Configure target instance/table IDs and field mappings locally. Store app secrets/tokens in environment variables or system credential storage, never in committed skill files, examples or archives. Assign only the read/create/update permissions needed for authorized tables.

Run `scripts/check_feishu_config.py` to validate mappings offline before read-only connection tests. Validate the actual machine's connection, preview and remote comparison before requesting target-scoped write permission and enabling sync. New target instances require fresh scope authorization. Missing credentials/access must not block truthful local evidence/report work or be described as a successful sync.

Use the monthly guide's current incremental tools rather than treating the narrow initial upload as bulk sync. Do not delete remote records or overwrite manual fields. No cross-machine lock or automatic two-way master-data merge is provided. Existing online/no-change validations do not establish arbitrary target capacity. Keep one designated executor and protect business exports. No actual credentials or destination IDs are included here.
