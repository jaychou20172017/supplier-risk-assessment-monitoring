[English](en/operations.md)

# 本地运行说明

## 跨电脑环境检查

解压后先在skill目录运行 `python3 scripts/check_runtime.py`（Windows用 `py -3 scripts/check_runtime.py`）。该检查离线执行，不安装依赖、不读取供应商数据，不验证飞书或检索权限。各项ready只代表相应脚本依赖就绪。

使用Python 3.10或以上版本创建独立环境：Mac运行 `python3 -m venv .venv`，之后用 `.venv/bin/python`；Windows运行 `py -3 -m venv .venv`，之后用 `.venv\Scripts\python.exe`。用该解释器执行 `-m pip install openpyxl python-docx Pillow` 安装Excel读取和Word生成依赖，再执行check_runtime。

Excel报告生成现使用openpyxl和Pillow，无需Node或专用平台依赖。预览需要中文字体：自动检测Mac宋体、Windows宋体及Linux Noto CJK，也可用 --font-file 指定字体文件。旧mjs脚本保留供已有环境使用，不再作为默认路径。中文字体、Word渲染及内嵌Excel打开另行实测。

## 生成 Word 摘要

先从本轮任务导出正式报告输入，不手工拼接批次。该命令要求任务已完成，未检查供应商不会被静默遗漏。可用 `--task-id` 选择历史任务；省略时为最新任务。

```text
python scripts/monitor.py --state ./local-state report-input ./report
python scripts/build_report_workbook.py ./report/检查结果.json ./report
python scripts/build_word_report.py --folder ./report
```

自动生成的报告配置.json提供完成日期、当前配置频率对应的下次到期日期、任务ID及数量。Word默认读取这份配置和检查结果.json；导出历史任务时，下次到期是该任务完成日期按当前频率推算，并不替代最新任务状态。供应商名称来自任务创建时的快照。导出不重新查询网络，也不改变预警阅读状态。

报告脚本已改为接受指定路径，不固定供应商或检查日期。每次监控将全部供应商结果写入同一个JSON数组，生成一份汇总Word及一个嵌入Excel工作簿，无需按供应商拆分。Excel包含监控摘要、供应商结果、预警明细、检查覆盖四页；结果可带supplier_name显示名称，未提供时明确标注未提供名称。Word标题与事件数量从输入生成，不复用首轮结论。

```text
python scripts/build_report_workbook.py <本轮全部供应商结果JSON> <输出目录>
python scripts/build_word_report.py --folder <输出目录> --results <结果JSON文件名> --date YYYY-MM-DD --next-due YYYY-MM-DD
```

Word步骤要求结果JSON也位于输出目录，此外需前一步生成的监控摘要表格.xlsx及监控摘要.png。依赖为 openpyxl、Pillow（工作簿和预览生成）及 python-docx（Word生成）；安装/部署时根据实际运行环境配置，不复用开发电脑绝对依赖路径。Windows可用 `--font 宋体`，Mac默认Songti SC；渲染环境必须可用相应中文字体。日期从真实任务状态取得，不由模型推测。完成后使用可用的Word渲染工具检查全部页面；嵌入文件结构检查由脚本执行。

首轮已交付的Word保持原样。用户已验证嵌入对象能打开；其他平台仍需实际验证。

安装 Python 3.10+。Excel 读取依赖：`python -m pip install openpyxl`。Mac 可用 python3，Windows 可用 py；命令中的 python 替换为实际解释器。

每次命令都指定相同的 `--state` 本地目录，该目录保存 SQLite 数据库。可用绝对路径，包含空格时加引号。该目录属于运行数据，不纳入 skill 分发包。

```text
python scripts/monitor.py --state ./local-state import ./assets/供应商输入模板.xlsx
python scripts/monitor.py --state ./local-state status
python scripts/monitor.py --state ./local-state start
python scripts/monitor.py --state ./local-state next --limit 10
python scripts/monitor.py --state ./local-state record ./batch-results.json
python scripts/monitor.py --state ./local-state alerts
python scripts/monitor.py --state ./local-state export ./exports
```

周期以 Asia/Shanghai 日历日期计算；初次立即到期，完成后按完成日期加配置月份，月底截断到有效日期。修改频率立即按最近完成日期重新判断。错过多个月不补造历史检查，只启动一次最新任务。手动任务完成同样更新最近完成日期。正在执行的任务冻结供应商名单，新增供应商下一任务进入。

模板表头显示中文，导入同时兼容原英文表头。中文字段与内部字段依次对应：供应商编号 supplier_id、供应商名称 name、国家或地区代码 country、统一社会信用代码或境外注册号 registration_id、别名或英文名 aliases、采购品类 category、内部负责人 owner、是否关键供应商 critical、是否启用监控 enabled。

导入必须填写 supplier_id（内部稳定唯一标识）、name、country（ISO 两位国家代码）；CN 必须填写合法统一社会信用代码。其他国家注册号可空，但身份核实需使用补充信息。enabled 使用 yes/no；更新按 supplier_id，删除不会隐式发生，停用写 no。重复内部 ID 或相同国家注册标识报错，整个文件校验通过才导入。

`next` 返回当前任务 ID 与供应商，结果必须携带该 task_id，防止跨任务写入。record 的 JSON 是数组：

```json
[
  {
    "task_id": 1,
    "supplier_id": "SUP-0001",
    "identity_status": "confirmed",
    "identity_basis": "注册号及注册地址与官方登记匹配",
    "coverage": {
      "news": {"status": "checked", "sources": ["https://example.org/search"], "note": "查询词及日期"},
      "litigation": {"status": "unavailable", "sources": [], "note": "登记平台无法访问"},
      "environment": {"status": "no_public_data", "sources": [], "note": "缺少适用公开来源"},
      "financial": {"status": "no_public_data", "sources": [], "note": "未上市，无公开报表"},
      "sanctions": {"status": "unavailable", "sources": [], "note": "未完成检索"},
      "esg": {"status": "unavailable", "sources": [], "note": "未完成检索"}
    },
    "events": []
  }
]
```

这只是格式示例，不是真实检查结果。coverage 六类均必填，status 为 checked/unavailable/no_public_data。每项 note 必填，checked 必须有真实来源 URL。identity_status 为 confirmed/uncertain。

事件必填字段：`event_key`（稳定官方案件号/处罚号/名单记录号；缺失时以来源与事件身份构造稳定键）、`category`（六类之一）、`summary`、`level`（high/medium/low）、`verification`（confirmed/pending）、`event_date`（ISO 日期或 unknown）、`source`、`url`、`reason`、`recommendation`。同一供应商同一 event_key 保留事件历史；内容变化重新预警，完全相同不重复预警。程序校验结构，不替代 Agent 的事实核实。

被标记信息不足的检查也可以作为一次已尝试完成，下一月继续；Agent 汇报时必须展示覆盖不足，不能把任务完成视为完整覆盖。失败项可通过重新提交该供应商修订结果补充，事件保留历史。
