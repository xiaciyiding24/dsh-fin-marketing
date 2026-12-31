# dsh-fin-marketing

**Project links / 项目入口**: [Star this repository / 点 Star](https://github.com/xiaciyiding24/dsh-fin-marketing/stargazers) · [Download source ZIP / 下载源码 ZIP](https://github.com/xiaciyiding24/dsh-fin-marketing/archive/refs/heads/main.zip)

> This is a source archive, not a prebuilt plugin package. Use the DSH marketplace installation instructions below. / 此链接为源码归档，不是预构建插件包；安装请按下文 DSH 插件市场说明操作。


> 金融营销素材流水线：采集 → 归档 → 分析 → 交付，DeepSeek Harness（dsh-market）专用打包版。
> Finance marketing materials pipeline for DeepSeek Harness (dsh-market): collect → archive → analyze → deliver.

![金融营销素材流水线](docs/preview.svg)

## 中文

**dsh-fin-marketing** 把 finmark 金融营销素材工具链打包为 DSH 插件：15 个 `mcp__finmark__*` 工具 + 随包使用指南技能（skill/fin-marketing），随安装卡一并启用。

### 功能

- **素材采集** `collect` / `run_all`：95 家内置机构（20 公募基金、15 理财子、15 银行、10 保险、10 投教平台、5 券商资管、10 财经媒体、6 监管协会、4 平台渠道），官网/RSS/搜索三类收集器；URL 指纹+内容哈希双重去重，类型×形式×渠道三维自动分类，锚文本日期抽取
- **统计分析** `analyze`：分布、TOP 机构、近 30 天增长率、洞察 → `analysis.json` + 摘要
- **图文报告** `report`：Word 分析报告 + 7 张图表
- **交付打包** `export_package`：CSV 明细 + zip 交付包（自动纳入已生成报告）
- **名单维护** `sources_list` / `sources_add` / `sources_remove` / `sources_set_enabled`：内置名单只读，用户名单写 `~/.finmark/user_sources.yaml`
- **知识库同步** `kb_push` / `kb_add_target` / `kb_remove_target` / `kb_list_targets` / `kb_status`：本地 Markdown/Obsidian/JSON/CSV，联网 ima/dify/notion/yuque/siyuan/flomo
- **环境自检** `check_environment`：依赖与能力就绪度一次看清

### 依赖

需要本机 **Python 3.9+**。缺依赖的工具会返回可读提示（不中断服务）：

```bash
pip install requests PyYAML matplotlib python-docx Pillow
```

- 采集与名单维护：`requests` + `PyYAML`；报告：`matplotlib` + `python-docx` + `Pillow`；分析/导出/知识库：仅标准库
- Python 不在 PATH 时：启动 DSH 前设 `FINMARK_PYTHON` 为 python.exe 绝对路径，再重新加载插件
- 联网知识库凭证（可选，启动 DSH 前设在系统环境）：`IMA_OPENAPI_CLIENTID` / `IMA_OPENAPI_APIKEY`、`DIFY_API_KEY`、`NOTION_TOKEN`、`YUQUE_TOKEN`、`SIYUAN_TOKEN`、`FLOMO_WEBHOOK`

### 网络与数据

- 采集会访问公开互联网：机构官网、RSS 源与可选搜索引擎；遵循 robots 与单域最小间隔（默认 2 秒，`min_interval` 可调）
- 所有数据写入 `~/.finmark/`（可用 `FINMARK_OUT` 或工具参数 `out` 覆盖），绝不写入插件包目录
- 联网知识库目标会把渲染后的素材卡上传到对应服务（凭证来自环境变量）
- 停用插件即移除工具与指南，不删除已采集数据；素材仅供内部研究与竞品分析

### 使用

1. dsh-market 安装本插件（或 `plugin_manager` 安装本包）
2. 会话中先调用 `mcp__finmark__check_environment`
3. 试运行：`mcp__finmark__collect`，参数 `{"limit_sources": 5}`
4. 全流程：`mcp__finmark__run_all`（可能耗时数分钟）

## English

**dsh-fin-marketing** packages the finmark finance-marketing materials toolchain as a DSH plugin: 15 `mcp__finmark__*` tools plus a bundled usage-guide skill, enabled together by the marketplace install card.

### Features

- **Collection** `collect` / `run_all`: 95 built-in institutions (mutual funds, wealth-management subsidiaries, banks, insurers, investor-education platforms, broker asset managers, financial media, regulators, distribution platforms) via official-site / RSS / search collectors; dual deduplication (URL fingerprint + content hash), classification by type × form × channel, publish-date extraction
- **Analysis** `analyze`: distributions, top institutions, 30-day growth, insights → `analysis.json` + summary
- **Report** `report`: illustrated Word analysis report with 7 charts
- **Delivery** `export_package`: CSV detail sheet + zip deliverable (includes the generated report when present)
- **Registry maintenance** `sources_list` / `sources_add` / `sources_remove` / `sources_set_enabled`: the built-in registry is read-only; user edits go to `~/.finmark/user_sources.yaml`
- **Knowledge-base sync** `kb_push` / `kb_add_target` / `kb_remove_target` / `kb_list_targets` / `kb_status`: local Markdown/Obsidian/JSON/CSV; network targets ima/dify/notion/yuque/siyuan/flomo
- **Self-check** `check_environment`: dependency and capability readiness in one call

### Dependencies

Local **Python 3.9+** is required. Tools whose dependencies are missing return a readable hint instead of crashing:

```bash
pip install requests PyYAML matplotlib python-docx Pillow
```

- Collection & registry: `requests` + `PyYAML`; report: `matplotlib` + `python-docx` + `Pillow`; analyze/export/knowledge-base: standard library only
- If Python is not on PATH: set `FINMARK_PYTHON` to the absolute path of python.exe before starting DSH, then reload the plugin
- Optional network-KB credentials (set in the system environment before starting DSH): `IMA_OPENAPI_CLIENTID` / `IMA_OPENAPI_APIKEY`, `DIFY_API_KEY`, `NOTION_TOKEN`, `YUQUE_TOKEN`, `SIYUAN_TOKEN`, `FLOMO_WEBHOOK`

### Network & data

- Collection visits the public internet (institution websites, RSS feeds, optional search engines), honoring robots and a per-domain minimum interval (2 s by default, adjustable via `min_interval`)
- All data is stored under `~/.finmark/` (override with `FINMARK_OUT` or the `out` parameter); the plugin package directory is never written
- Network knowledge-base targets upload rendered material cards to the configured service using credentials from environment variables
- Disabling the plugin removes its tools and guide without deleting collected data; materials are for internal research and competitive analysis only

### Usage

1. Install this plugin from dsh-market (or install this package via `plugin_manager`)
2. Call `mcp__finmark__check_environment` first
3. Trial run: `mcp__finmark__collect` with `{"limit_sources": 5}`
4. Full pipeline: `mcp__finmark__run_all` (may take several minutes)

## License

MIT
