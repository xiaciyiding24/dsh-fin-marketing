---
name: fin-marketing
description: Use dsh-fin-marketing in DSH for 金融营销素材、金融机构营销物料采集归档、竞品营销分析、投教内容调研、素材分析报告交付、知识库同步. Collects marketing collateral from 95 built-in Chinese financial institutions (funds, wealth managers, banks, insurers, broker AM, investor-education platforms, media, regulators), auto-classifies and dedups into a local archive, builds illustrated Word reports and zip deliverables, and syncs knowledge bases via 15 mcp__finmark__* tools. Start with mcp__finmark__check_environment.
---

# fin-marketing 金融营销素材收集整理（DSH）

## 0. 环境自检（先做这一步）

调用 `mcp__finmark__check_environment`。返回 `ok:true` 即可开工；`ok:false` 时按 `hint` 安装依赖：

```bash
pip install requests PyYAML matplotlib python-docx Pillow
```

`capabilities` 字段给出各能力就绪度：collect/sources 需 requests+PyYAML，report/run_all 另需 matplotlib+python-docx+Pillow；analyze、export_package、kb_* 只用标准库。Python 不在 PATH 时，在启动 DSH 前设环境变量 `FINMARK_PYTHON` 指向 python.exe 绝对路径。

## 能力概览

- **来源覆盖**：内置 95 家机构（20 公募基金 + 15 理财子 + 15 银行 + 10 保险 + 10 第三方投教平台 + 5 券商资管 + 10 财经媒体 + 6 监管/协会投教 + 4 平台渠道）；用户名单 `~/.finmark/user_sources.yaml` 支持增删启停、同名覆盖内置，内置名单只读
- **三维分类**：素材类型（产品营销/品牌营销/投教宣传/活动运营）× 投放形式（图文/海报/视频/直播/H5/长图/音频/文档）× 渠道（官网/公众号/微博/抖音/雪球/天天基金等 13 类）
- **采集工程化**：UA 轮换、按域 2s 配速、重试退避、错误分类（timeout/blocked/http_4xx/http_5xx/parse）、单源失败隔离、URL 指纹+内容哈希双重去重、断点状态 state.json
- **交付物**：`素材明细.csv`（Excel 可读）+ 图文并茂 Word 分析报告（趋势/来源/形式/类型结构/重点发现/明细/合规说明）+ zip 交付包
- **知识库维护**：一键同步到 Obsidian/markdown/json/csv（本地）与 ima/dify/notion/语雀/思源/flomo（联网）共 10 类目标；Obsidian 双链（[[机构-x]]/[[类型-x]]/[[形式-x]]/[[渠道-x]]/MOC 总索引）+ relations.json 结构化导出；幂等写入，单目标失败隔离

## 1. 一键全流程

`mcp__finmark__run_all`：采集 → 分析（analysis.json）→ Word 报告 → zip 交付包，返回 collect 摘要与 analysis_path / report_path / zip。视来源数量可能耗时数分钟，先用试运行确认网络与解析：

- 试运行：`mcp__finmark__collect`，参数 `{"limit_sources": 5}`
- 只采公募与理财子：`mcp__finmark__collect`，参数 `{"types": ["fund", "wmc"]}`（银行/保险/投教同理 bank/insurance/edu_platform）
- 指定机构：`{"names": ["易方达", "招银理财"]}`

## 2. 分步执行

1. `mcp__finmark__collect` — 采集归档；返回 found/new/dup/错误清单（截断 20 条）
2. `mcp__finmark__analyze` — 统计分布/增长率/洞察，完整结果写 `analysis.json`，只返回摘要+路径
3. `mcp__finmark__report` — 图文 Word 报告（7 张图表在 `charts/`）；存储为空时会提示先 collect
4. `mcp__finmark__export_package` — CSV 明细 + zip 交付包（已生成的报告自动纳入）

常用参数：`workers`（并行 1-16，默认 4）、`min_interval`（单域间隔秒，默认 2.0）、`max_rows`（报告明细行数）、`out`（输出目录）。

## 数据目录

默认 `~/.finmark/output`（优先级：参数 `out` > 环境变量 `FINMARK_OUT` > 默认），插件包目录绝不写入：

```
~/.finmark/output/
├── index.db                    # SQLite 素材索引（可检索）
├── state.json                  # 断点状态与上次运行统计
├── kb_state.json               # 知识库目标登记与幂等映射
├── materials/<机构类型>/<机构>/<YYYY-MM>/*.json   # 素材元数据归档
├── charts/*.png                # 报告图表
├── analysis.json               # 分析结果
├── 金融营销素材分析报告.docx     # 图文并茂 Word 报告
└── 金融营销素材交付包.zip        # 素材+CSV+报告 交付包
```

## 3. 机构名单维护

- `mcp__finmark__sources_list` — 全部机构及启用状态（builtin/user/override/disabled）
- `mcp__finmark__sources_add` — `{"name": "某银行", "type": "bank", "url": "https://www.example.com/licai/", "keywords": ["理财", "投教"]}`；同名覆盖内置
- `mcp__finmark__sources_set_enabled` — `{"name": "某机构", "enabled": false}` 停用（不删任何数据）/ true 重新启用
- `mcp__finmark__sources_remove` — 用户机构删除条目；内置机构等效停用

机构类型：`fund 公募基金 / wmc 理财子 / bank 银行 / insurance 保险公司 / broker_am 券商资管 / edu_platform 第三方投教平台 / media 财经媒体 / regulator 监管协会 / platform 平台渠道`。

收集器：`collector: web` 通用网页链接扫描（同域+关键词过滤+锚文本日期抽取）；`rss` 适用于提供 RSS/Atom 的媒体；`search` 搜索引擎发现（bing/baidu），易触发风控，慎用。微信公众号/抖音等需登录或 JS 渲染的渠道不在内置采集范围。

## 4. 知识库同步

1. `mcp__finmark__kb_add_target` 登记目标，例如 `{"name": "我的vault", "type": "obsidian", "path": "D:/ObsidianVault/金融素材"}`；联网目标 `{"name": "ima笔记", "type": "ima", "options": {"notebook_id": "xxx"}}`
2. `mcp__finmark__kb_list_targets` / `mcp__finmark__kb_status` 查看目标与上次同步
3. `mcp__finmark__kb_push`（可 `target` 单推、`max_cards` 限量，默认 300）

目标类型与凭证（联网凭证须在启动 DSH 前设为系统环境变量，插件已透传给 Python 进程）：

| 类型 | 说明 | 所需凭证/选项 |
| --- | --- | --- |
| markdown / obsidian | 本地目录树：素材卡/机构/MOC/relations.json | `path` 目录 |
| json / csv | 单文件 bundle 导出 / 关联关系表 | `path` 目录 |
| ima | 腾讯 ima 个人笔记（可挂知识库） | `IMA_OPENAPI_CLIENTID`/`IMA_OPENAPI_APIKEY`；options: notebook_id、kb_id、max_docs |
| dify | Dify 数据集 create/update-by-text | `DIFY_API_KEY`；options: dataset_id |
| notion | Notion database 页面 | `NOTION_TOKEN`；options: database_id |
| yuque | 语雀知识库文档 | `YUQUE_TOKEN`；options: repo=用户名/知识库 |
| siyuan | 思源笔记（本地 API） | options: notebook、endpoint；可选 SIYUAN_TOKEN |
| flomo | flomo webhook（只推总索引防刷屏） | `FLOMO_WEBHOOK` 或 options: webhook |

关联关系约定（Obsidian 双链，其它库退化为文字交叉引用）：每篇素材卡带 `[[机构-x]]`、`[[类型-x]]`、`[[形式-x]]`、`[[渠道-x]]` 链接并返回 `[[MOC-总索引]]`；机构档案含结构概览与素材清单；relations.json 提供结构化导出。

幂等口径：本地目录型整覆写；ima 无更新接口，内容变更时追加「🔄 更新」段；dify/语雀/思源按内容哈希原地更新，未变跳过；单目标失败不影响其它目标。

## 关键口径

- **去重**：URL 归一化（去 utm/spm/from 等跟踪参数）取指纹 + 标题摘要内容哈希，双保险；重复不计入统计
- **分类**：关键词打分，标题权重 2、摘要权重 1；命中 6 位基金代码计产品营销强信号（+5）；同分优先级 产品>投教>活动>品牌
- **日期**：锚文本/正文中的 `2026-09-01`、`2026年9月1日` 等格式自动抽取为 publish_date，缺失归档到 unknown
- **环比**：近 30 天 vs 前 30 天按 publish_date 统计

## 合规红线

素材著作权归原发布机构所有，交付物仅供内部研究与竞品分析；采集遵循 robots 协议与 2s/域配速（不要把 min_interval 调得过激），禁止绕过登录墙、禁止并发轰炸、禁止对外二次分发原始素材包。
