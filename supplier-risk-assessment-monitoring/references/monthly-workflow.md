[English](en/monthly-workflow.md)

# 月度操作流程

在执行电脑加载/调用本skill时检查到期情况。打开Agent本身不保证触发：没有加载钩子的平台需显式调用。联网检查由Agent执行，本地脚本管理任务和证据。

以下命令在skill目录执行。Mac使用python3；Windows使用py -3。local-state为该电脑的运行目录，迁移包不包含此目录。

## 监控与报告

1. 更新中文供应商Excel后用 `python3 scripts/monitor.py --state local-state import assets/供应商输入模板.xlsx` 导入。保留供应商编号和注册号为文本。
2. 执行 `python3 scripts/monitor.py --state local-state status`；到期用start，手动检查用start --force。未完成任务继续处理。
3. Agent按运行说明取得批次，检索六类风险，记录来源、身份依据、覆盖限制和核实状态；每批用record保存。查看alerts处理预警。
4. 全部检查完成后通过report-input导出报告输入，按运行说明生成本轮唯一一份Word汇总及内嵌Excel。

## 飞书预览与核对

```sh
python3 scripts/preview_feishu_sync.py --state local-state --output exports/飞书同步预览.json
python3 scripts/compare_feishu_sync.py --preview exports/飞书同步预览.json --output exports/飞书差异对比.json
```

第二步需要在同一个终端配置飞书凭据及记录搜索权限。报告显示create/update/unchanged，完全空白远端行只忽略不删除；有内容但没有唯一编号时停止。输出文件含业务数据，不分发到公开迁移包。

upload_feishu_initial.py为首轮限定工具，常规使用sync_feishu.py。

## 通用同步试运行

在线只读检查（允许同步开关保持关闭，需要在当前终端配置凭据）：

```sh
python3 scripts/sync_feishu.py --preview exports/飞书同步预览.json --check-online
```

该模式只读取远端并输出差异数量，不写入记录或同步日志；不能同时使用 `--execute`。

```sh
python3 scripts/sync_feishu.py --preview exports/飞书同步预览.json
```

默认仅离线校验。实际执行还需明确范围授权、配置 `sync_enabled=true`、新增/更新API权限以及 `--execute`；发布包默认关闭。由使用者配置当前目标的读取、新增和更新权限，并明确授权范围后启用。工具写入前重新核对远端，对被他人修改的待更新字段停止写入；人工处理字段不覆盖，不删除远端独有记录。每条写入后读取核对，日志保存在local-state/feishu-sync.ndjson。异常时停止，下次运行先重新读取，已成功的记录跳过，不盲目重复新增。

已模拟验证1000条无变化记录无写入、超时后重跑及并发修改停止。这不是1000家在线性能测试。当前每条变更会重新读取全表，变更多时API开销高，需优化后再扩展在线规模。读取核对与写入间仍存在竞争窗口，没有共享锁或服务端条件更新；当前仅单执行电脑且同步期间避免人工编辑同一字段。

## 取回飞书供应商资料

在已配置凭据的终端执行只读导出：

```sh
python3 scripts/pull_feishu_suppliers.py --output exports/飞书供应商待核对.xlsx
```

输出中文表头、保留文本编号，将是/否转换为导入支持的yes/no。不修改飞书或本地SQLite，不覆盖已有输出文件。重复编号、有内容但缺编号、必填项缺失或启用选项不明确时停止。完整信用代码及国家合法性在后续monitor import中校验。

先核对该Excel与原名单的差异，确认采用远端资料后再执行 `python3 scripts/monitor.py --state local-state import exports/飞书供应商待核对.xlsx`。导入按编号更新，不隐式删除远端缺失的本地供应商。该工具不是自动双向合并，也不能恢复共享任务历史。

## 其他电脑

解压迁移包，单独填写飞书字段映射中的目标地址和表ID，配置本机凭据。先执行离线检查及只读验证。不要复制Secret进skill，也不要将SQLite放入同步盘当作跨电脑锁。使用一台电脑执行监控；其他电脑可查看飞书结果。

## 已授权实例的执行

执行模式先读取并核对全部三表，预检失败时不开始写入；通过后仍在每条变更前重新核对。预检不提供跨表事务或锁，执行中失败仍可能部分成功，应保留日志后重新比较，不盲目全量导入。

每轮监控完成并保存结果后，重新生成预览（不使用上轮旧预览），再执行：

```sh
python3 scripts/preview_feishu_sync.py --state local-state --output exports/飞书同步预览.json
python3 scripts/sync_feishu.py --preview exports/飞书同步预览.json --execute
```

用户确认的授权可覆盖目标三张表的供应商资料、检查记录和风险事件增量新增与更新，保留人工处理状态和备注，不删除。该命令由加载本skill的Agent调用，不是后台定时服务。凭据缺失时提示在执行终端配置；失败时停止并保留本地结果和日志。
