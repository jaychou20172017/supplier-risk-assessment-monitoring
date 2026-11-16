# Supplier Risk Assessment and Monitoring — user guide
[中文](README.md) | [Repository](../README.en.md)

Copy the complete skill directory. On a new computer run `python3 scripts/check_runtime.py`; it is offline and checks dependencies, not Feishu/network access. Use Python 3.10+ with openpyxl, Pillow and python-docx in a separate environment. The normal report path needs no Node. Chinese previews need an available CJK font.

Load SKILL.md explicitly in an Agent with local files, commands and web access. English instructions are in SKILL.en.md and references/en/. On invocation check task status; resume incomplete work or start a due round. Manual execution uses `start --force`; frequency is 1/3/12 months. Batches are recorded with real evidence. Once complete, produce one Word summary for all suppliers with an embedded four-sheet Excel workbook and preview, not one report per supplier.

New deployments contain no suppliers/history. Import additions/revisions from the Chinese template; Feishu edits do not automatically flow back. Use [operations](references/en/operations.md), [research](references/en/research.md), [monthly workflow](references/en/monthly-workflow.md), [sharing](references/en/sharing.md), and [Feishu setup](references/en/feishu-setup.md).

Feishu read-only connection, preview, comparison, initial upload and no-change incremental execution have prior validation, but do not imply a thousand-supplier online performance test or a shared lock. Enable writes only for an explicitly authorized target with local credentials and sync enabled. Preserve manual notes/status, do not delete records, and keep local evidence if sync fails. Use one execution computer; others can view shared results.

This English documentation does not change report language, API fields, permissions or business behavior. Noncommercial/internal use is free under the accompanying license; external commercialization requires written authorization from Zhou Jie, 3504264104@qq.com.
