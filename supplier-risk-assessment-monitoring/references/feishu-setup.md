[English](en/feishu-setup.md)

# 飞书共享存储配置指南

当前阶段：三个中文数据表已创建，用户选择暂不上传，只准备接入。自动同步尚未实现。配置不会改变打开Agent才执行监控的规则。

## 当前接入准备

目标表地址与表ID见 `feishu-field-mapping.json`。该文件不含凭据，`sync_enabled=false`；实例地址仅适用于当前用户，迁移给其他用户时替换目标配置。

Mac/Linux 在 skill 目录运行：

```sh
python3 scripts/check_feishu_config.py
```

Windows 在 skill 目录运行：

```powershell
py -3 scripts/check_feishu_config.py
```

此命令仅检查本地字段映射、表ID及环境变量是否存在，不联网、不显示凭据、不读取供应商数据、不上传。认证计划使用 `FEISHU_APP_ID` 和 `FEISHU_APP_SECRET` 环境变量；凭据由用户在本机配置，不写入本文件或聊天。

后续接入顺序：配置应用身份与目标表访问范围；只读验证三个表的字段类型和权限；本地生成待同步差异；用户确定上传范围后才启用写入。离线校验通过不能称为连接成功。

已提供只读验证工具 `scripts/verify_feishu_connection.py`：获取应用身份令牌，读取多维表格元数据、数据表列表及字段列表（支持分页），不读取记录、不上传文件、不写入表格。需要先在当前终端环境配置凭据，再运行 `python3 scripts/verify_feishu_connection.py`（Windows 使用 `py -3`）。输出只包含访问状态和字段类型，不输出令牌或 Secret。当前仍未提供数据同步客户端。

官方接口参考：[认证](https://open.feishu.cn/document/server-docs/authentication-management/access-token/tenant_access_token_internal)、[列出数据表](https://open.feishu.cn/document/server-docs/docs/bitable-v1/app-table/list)、[列出字段](https://open.feishu.cn/document/server-docs/docs/bitable-v1/app-table-field/list)。

## 先建立共享表

## 离线同步预览

## 只读远端差异对比

已在当前用户终端验证成功：1家供应商、1条检查历史、3条事件待新增，未上传。结构读取权限已验证；记录搜索需要应用身份 `base:record:retrieve`，`base:record:read` 不能替代该搜索权限。

```sh
python3 scripts/compare_feishu_sync.py --preview exports/飞书同步预览.json --output exports/飞书差异对比.json
```

在配置凭据的同一个终端执行。工具仅发送认证凭据和查询参数给飞书，不发送本地供应商数据；远端记录读入本机后比较。对比报告包含业务字段，保留在本地。完全空白的远端记录计数后忽略；部分填写但缺少唯一编号、重复编号时停止，避免错误合并。远端独有记录不删除。

迁移包包含已清空目标地址和表ID的字段映射。换电脑使用同一目标表时，单独复制本地配置；分发给其他用户时填写其自己的表地址与表ID。凭据每台电脑单独配置，不进入迁移包。在线差异只代表读取时点，实际写入前需重新核对。

### 生成离线预览

在 skill 目录运行（Windows 将 `python3` 替换为 `py -3`）：

```sh
python3 scripts/preview_feishu_sync.py --state local-state --output exports/飞书同步预览.json
```

工具以只读事务读取本地 SQLite，输出中文字段候选数据，不需要应用凭据，不联网。预览文件包含真实业务数据，仅存本地，不应加入可公开分发的 skill 包。

唯一键：供应商编号；检查编号为任务编号与供应商编号组合；事件编号包含供应商编号、事件唯一标识及版本。保留完整检查结果和事件证据，不将待核实事件变成已核实；覆盖情况保守为部分或信息不足。发布日期不从事件日期推断，处理状态和处理备注不纳入更新字段。

当前是全量候选预览，不是远端差异。后续远端对比需要另行开通记录读取权限；实际写入还需要写入权限及上传范围授权。`sync_enabled=false` 继续保持。

### 旧版手动导入参考

1. 在飞书新建多维表格，命名为供应商风险评估与监控。
2. 从本地monitor.py的export输出导入suppliers.csv、checks.csv和events.csv，形成供应商主数据、检查历史、风险事件三个数据表。
3. 供应商编号、注册号、国家代码、任务ID、事件键和版本字段设为文本或按实际格式设置；不要把注册号转为数字。当前CSV字段使用内部英文名称，可在飞书增加中文字段说明，后续自动同步需明确字段映射。
4. 主数据按supplier_id标识；检查记录按task_id和supplier_id组合标识；事件按supplier_id、event_key和version组合标识。再次导入应按键更新或明确只追加新版本，不直接重复全量追加。
5. 配置查看视图：启用供应商、未读预警、待核实事件和监控历史。当前events的data字段是完整JSON，需查看友好字段时可手动展开或等待同步程序的字段映射实现。
6. 将多维表格共享给实际采购使用人员。暂只指定一台电脑执行；共享表尚不是程序自动拉取的主数据源。

现阶段上传Excel或CSV属于手动共享，不代表skill已自动同步。完整Word报告可单独作为文件共享，其表格内容保留在嵌入Excel中。

## 后续准备自动连接

1. 在[飞书开放平台](https://open.feishu.cn/app)创建企业自建应用，例如供应商风险监控。企业租户可能需要管理员审核和发布。
2. 在应用中准备凭证App ID及App Secret。Secret保存在本机环境变量或系统凭据管理器，不发到聊天中，不写入共享表或skill包。
3. 根据计划调用的多维表格读取和写入接口申请相应权限，以官方接口页所列权限为准。除了API权限，还应确认应用对目标表的数据访问范围。
4. 记录目标多维表格链接、app_token及三个数据表的table_id。多维表格app_token不同于自建应用App ID；文档位于知识库时不能仅凭链接片段假定已取得app_token。
5. 后续先进行只读连通验证，核对字段及分页；再验证新建和更新的幂等性。未实现共享租约前维持单执行电脑，不宣称已具备跨电脑任务锁。

App ID、表链接和table_id可用于接续配置；无需在聊天提供Secret。应用认证以本地调用为主，不需要云端定时服务。实际接入仍需开发并验证拉取、增量写入、失败恢复和冲突处理。

## 接续时所需信息

- 多维表格链接及三个表名。
- 是否可以创建、发布自建应用，是否需要管理员审批。
- 是否已有可用的Agent飞书连接，或者采用自建应用API方式。
- 目标表字段名和使用电脑上的本地凭据配置状态。

## 官方参考

资料核查日期：2026-10-04。后台界面、权限名称及配额以实际租户与官方接口说明为准。

- [飞书官方多维表格后端接入说明](https://www.feishu.cn/content/article/7647009791969103084)：应用身份认证与多维表格标识接入示例。
- [飞书官方自建应用操作示例](https://www.feishu.cn/content/7272345292303958044)：应用权限、发布及管理员审核流程参考。示例中的凭证明文配置方式不用于本项目。
