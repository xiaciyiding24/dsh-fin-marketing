# -*- coding: utf-8 -*-
"""dsh-fin-marketing stdio MCP server (newline-delimited JSON-RPC 2.0).

The protocol layer has zero third-party dependencies. finmark business modules
are imported lazily inside handlers so a missing pip dependency degrades to a
tool-level error carrying an install hint instead of killing the server.

stdout carries protocol frames only; all diagnostics go to stderr.
"""
from __future__ import annotations

import importlib
import json
import os
import platform
import sys
import traceback
from pathlib import Path

# Never leave __pycache__ directories inside the installed bundle.
sys.dont_write_bytecode = True

PKG_ROOT = Path(__file__).resolve().parent.parent
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

try:
    from finmark import __version__ as FINMARK_VERSION
except Exception:  # pragma: no cover - finmark ships in this package
    FINMARK_VERSION = "unknown"

SERVER_NAME = "finmark"
SERVER_VERSION = FINMARK_VERSION

# Bundled read-only registry; the user-maintained list lives outside the package.
BASE_CONFIG = PKG_ROOT / "config" / "sources.yaml"
USER_CONFIG = Path(os.path.expanduser("~")) / ".finmark" / "user_sources.yaml"

PIP_HINT = "pip install requests PyYAML matplotlib python-docx Pillow"

# importable module name -> pip distribution name
DEPS = (("requests", "requests"), ("yaml", "PyYAML"), ("matplotlib", "matplotlib"),
        ("docx", "python-docx"), ("PIL", "Pillow"))

INST_TYPES = ["fund", "wmc", "bank", "insurance", "broker_am", "edu_platform",
              "media", "regulator", "platform"]
CHANNELS = ["official_site", "wechat", "weibo", "douyin", "bilibili", "xueqiu",
            "tt_fund", "ant_fortune", "tx_licai", "news_app", "rss", "search", "other"]
COLLECTORS = ["web", "rss", "search"]
KB_TYPES = ["markdown", "obsidian", "json", "csv", "ima", "dify", "notion",
            "yuque", "siyuan", "flomo"]

_OUT_DESC = "输出目录；缺省 ~/.finmark/output，可用 env FINMARK_OUT 或本参数覆盖"

TOOLS = [
    {
        "name": "check_environment",
        "description": "环境自检：Python 版本、pip 依赖安装情况、内置机构注册表、输出目录可写性与各能力就绪度。使用本插件前先调用它。",
        "inputSchema": {"type": "object", "properties": {
            "out": {"type": "string", "description": _OUT_DESC},
        }},
    },
    {
        "name": "collect",
        "description": "采集机构营销素材并归档（SQLite 索引 + JSON 元数据，URL 指纹与内容哈希双重去重，自动分类并提取发布日期）。采集会访问互联网：机构官网/RSS/搜索源，遵循 robots 与单域最小间隔（默认 2 秒）。",
        "inputSchema": {"type": "object", "properties": {
            "types": {"type": "array", "items": {"type": "string", "enum": INST_TYPES},
                      "description": "机构类型过滤: fund wmc bank insurance broker_am edu_platform media regulator platform，缺省全部"},
            "names": {"type": "array", "items": {"type": "string"}, "description": "机构名过滤"},
            "limit_sources": {"type": "integer", "description": "限制来源数（试运行建议 5）"},
            "workers": {"type": "integer", "default": 4, "minimum": 1, "maximum": 16,
                        "description": "来源级并行线程数（1=串行）"},
            "min_interval": {"type": "number", "default": 2.0, "minimum": 0,
                             "description": "单域最小请求间隔秒数"},
            "out": {"type": "string", "description": _OUT_DESC},
        }},
    },
    {
        "name": "analyze",
        "description": "全量统计分析：总量/机构/渠道/形式分布、TOP 机构、近 30 天增长率、洞察。完整结果写入 analysis.json，返回摘要与文件路径（不回传大 JSON）。",
        "inputSchema": {"type": "object", "properties": {
            "out": {"type": "string", "description": _OUT_DESC},
        }},
    },
    {
        "name": "report",
        "description": "生成图文 Word 分析报告（含 7 张图表 PNG），返回文件路径与概览摘要。需要 matplotlib、python-docx、Pillow。",
        "inputSchema": {"type": "object", "properties": {
            "max_rows": {"type": "integer", "default": 50, "description": "报告明细表最大行数"},
            "out": {"type": "string", "description": _OUT_DESC},
        }},
    },
    {
        "name": "export_package",
        "description": "导出 CSV 素材明细并打包 zip 交付包（已生成的 Word 报告会一并纳入），返回 zip/csv/readme 路径。仅用标准库。",
        "inputSchema": {"type": "object", "properties": {
            "zip": {"type": "string", "description": "zip 输出路径，缺省 <out>/金融营销素材交付包.zip"},
            "out": {"type": "string", "description": _OUT_DESC},
        }},
    },
    {
        "name": "run_all",
        "description": "一键全流程：采集→分析（analysis.json）→Word 报告→zip 交付包，返回摘要与各文件路径。视来源数量可能耗时数分钟。",
        "inputSchema": {"type": "object", "properties": {
            "types": {"type": "array", "items": {"type": "string", "enum": INST_TYPES}},
            "names": {"type": "array", "items": {"type": "string"}},
            "limit_sources": {"type": "integer"},
            "workers": {"type": "integer", "default": 4, "minimum": 1, "maximum": 16},
            "min_interval": {"type": "number", "default": 2.0, "minimum": 0},
            "max_rows": {"type": "integer", "default": 50},
            "out": {"type": "string", "description": _OUT_DESC},
        }},
    },
    {
        "name": "sources_list",
        "description": "列出机构名单：名称/类型/来源(builtin/user/override/disabled)/是否启用，含启用与停用计数。",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "sources_add",
        "description": "新增（或同名覆盖）一家机构，写入用户名单 ~/.finmark/user_sources.yaml；内置名单只读不改。",
        "inputSchema": {"type": "object", "properties": {
            "name": {"type": "string", "description": "机构名"},
            "type": {"type": "string", "enum": INST_TYPES, "description": "机构类型"},
            "url": {"type": "string", "description": "起始 URL（web/rss 必填）"},
            "channel": {"type": "string", "enum": CHANNELS, "default": "official_site"},
            "keywords": {"type": "array", "items": {"type": "string"}, "description": "纳入关键词"},
            "collector": {"type": "string", "enum": COLLECTORS, "default": "web"},
        }, "required": ["name", "type", "url"]},
    },
    {
        "name": "sources_remove",
        "description": "移除机构：用户机构直接删除条目；内置机构等效停用（写入 disable 名单）。",
        "inputSchema": {"type": "object", "properties": {
            "name": {"type": "string", "description": "机构名"},
        }, "required": ["name"]},
    },
    {
        "name": "sources_set_enabled",
        "description": "启用或停用一家机构；停用只写 disable 名单，不删除任何已采集数据。",
        "inputSchema": {"type": "object", "properties": {
            "name": {"type": "string", "description": "机构名"},
            "enabled": {"type": "boolean", "description": "true=启用 false=停用"},
        }, "required": ["name", "enabled"]},
    },
    {
        "name": "kb_push",
        "description": "把已归档素材渲染为素材卡推送到知识库同步目标：本地 markdown/obsidian/json/csv，联网 ima/dify/notion/yuque/siyuan/flomo（联网目标会向对应服务上传素材卡，需要 env 凭证）。",
        "inputSchema": {"type": "object", "properties": {
            "target": {"type": "string", "description": "只同步指定目标名，缺省全部"},
            "max_cards": {"type": "integer", "default": 300, "description": "单轮素材卡写入上限"},
            "out": {"type": "string", "description": _OUT_DESC},
        }},
    },
    {
        "name": "kb_add_target",
        "description": "添加知识库同步目标；目标配置存放在 <out>/kb_state.json。",
        "inputSchema": {"type": "object", "properties": {
            "name": {"type": "string", "description": "目标名"},
            "type": {"type": "string", "enum": KB_TYPES, "description": "目标类型"},
            "path": {"type": "string", "description": "本地目标目录（markdown/obsidian/json/csv）"},
            "options": {"type": "object", "description": "目标选项：ima notebook_id/kb_id/max_docs；dify dataset_id；notion database_id；yuque repo(形如 user/kb)；siyuan notebook/endpoint；flomo webhook"},
            "out": {"type": "string", "description": _OUT_DESC},
        }, "required": ["name", "type"]},
    },
    {
        "name": "kb_remove_target",
        "description": "移除一个知识库同步目标（不删除目标端已写入的内容）。",
        "inputSchema": {"type": "object", "properties": {
            "name": {"type": "string", "description": "目标名"},
            "out": {"type": "string", "description": _OUT_DESC},
        }, "required": ["name"]},
    },
    {
        "name": "kb_list_targets",
        "description": "列出全部知识库同步目标及其类型/路径/选项/是否联网。",
        "inputSchema": {"type": "object", "properties": {
            "out": {"type": "string", "description": _OUT_DESC},
        }},
    },
    {
        "name": "kb_status",
        "description": "查看知识库同步状态：目标数、上次同步时间与已同步素材指纹数。",
        "inputSchema": {"type": "object", "properties": {
            "out": {"type": "string", "description": _OUT_DESC},
        }},
    },
]


class DependencyError(Exception):
    """A lazy finmark import failed because a pip package is missing."""

    def __init__(self, message):
        super().__init__(message)
        self.hint = PIP_HINT


def _fin(*names):
    """Lazy-import finmark modules; returns them in argument order."""
    mods = []
    for name in names:
        try:
            mods.append(importlib.import_module(name))
        except ImportError as exc:
            raise DependencyError("缺少依赖，无法导入 %s（%s）" % (name, exc))
    return tuple(mods)


def _out_dir(args):
    value = (args or {}).get("out")
    if isinstance(value, str) and value.strip():
        return Path(os.path.expanduser(value.strip()))
    env = (os.environ.get("FINMARK_OUT") or "").strip()
    if env:
        return Path(os.path.expanduser(env))
    return Path(os.path.expanduser("~")) / ".finmark" / "output"


def _out_source(args):
    if isinstance((args or {}).get("out"), str) and (args or {}).get("out").strip():
        return "arg out"
    if (os.environ.get("FINMARK_OUT") or "").strip():
        return "env FINMARK_OUT"
    return "default ~/.finmark/output"


def _int(value, default=None, lo=None, hi=None):
    try:
        n = int(value)
    except (TypeError, ValueError):
        return default
    if lo is not None:
        n = max(lo, n)
    if hi is not None:
        n = min(hi, n)
    return n


def _float(value, default=None, lo=None):
    try:
        f = float(value)
    except (TypeError, ValueError):
        return default
    if lo is not None:
        f = max(lo, f)
    return f


def _str_list(value):
    if value is None:
        return None
    if isinstance(value, str):
        items = [v for v in value.replace(",", " ").split() if v]
        return items or None
    if isinstance(value, list):
        items = [str(v).strip() for v in value if str(v).strip()]
        return items or None
    return None


def _options(value):
    """Accept an object or a list of key=value strings."""
    if isinstance(value, dict):
        return {str(k): v for k, v in value.items()}
    opts = {}
    for item in value or []:
        if not isinstance(item, str) or "=" not in item:
            continue
        k, v = item.split("=", 1)
        opts[k.strip()] = v.strip()
    return opts


def tool_check_environment(args):
    root = _out_dir(args)
    deps = {}
    for module, pip in DEPS:
        try:
            importlib.import_module(module)
            deps[pip] = True
        except ImportError:
            deps[pip] = False
    missing = [pip for pip, ok in deps.items() if not ok]

    finmark_ok = True
    finmark_error = ""
    try:
        importlib.import_module("finmark")
    except Exception as exc:
        finmark_ok = False
        finmark_error = "%s: %s" % (type(exc).__name__, exc)

    base_config_exists = BASE_CONFIG.exists()
    institutions = None
    enabled_channels = None
    config_error = ""
    if base_config_exists and deps.get("PyYAML"):
        try:
            reg = _fin("finmark.sources")[0].SourceRegistry.load_merged(
                str(BASE_CONFIG), str(USER_CONFIG))
            institutions = reg.count()
            enabled_channels = reg.enabled_source_count()
        except Exception as exc:
            config_error = "来源注册表加载失败：%s" % exc

    out_writable = False
    write_error = ""
    try:
        root.mkdir(parents=True, exist_ok=True)
        probe = root / ".finmark_write_probe"
        probe.write_text("probe", encoding="utf-8")
        probe.unlink()
        out_writable = True
    except OSError as exc:
        write_error = str(exc)

    def cap(ready, needed):
        miss = [pip for pip, ok in deps.items() if pip in needed and not ok]
        return {"ready": bool(ready and not miss), "missing": miss}

    capabilities = {
        "collect": cap(deps["requests"] and deps["PyYAML"], ("requests", "PyYAML")),
        "analyze": {"ready": finmark_ok, "missing": []},
        "report": cap(deps["matplotlib"] and deps["python-docx"] and deps["Pillow"],
                      ("matplotlib", "python-docx", "Pillow")),
        "export_package": {"ready": finmark_ok, "missing": []},
        "sources": cap(deps["PyYAML"], ("PyYAML",)),
        "kb": {"ready": finmark_ok, "missing": []},
    }

    ok = finmark_ok and base_config_exists and out_writable and not missing
    result = {
        "ok": ok,
        "python": {"version": sys.version.split()[0], "executable": sys.executable,
                   "platform": platform.platform()},
        "finmark": {"version": SERVER_VERSION, "importable": finmark_ok},
        "dependencies": deps,
        "missing_dependencies": missing,
        "capabilities": capabilities,
        "package_root": str(PKG_ROOT),
        "base_config": {"path": str(BASE_CONFIG), "exists": base_config_exists,
                        "institutions": institutions,
                        "enabled_channels": enabled_channels},
        "user_config": str(USER_CONFIG),
        "out_dir": {"path": str(root), "writable": out_writable,
                    "source": _out_source(args)},
    }
    if missing:
        result["hint"] = PIP_HINT
    if not finmark_ok:
        result["error"] = finmark_error
    elif config_error:
        result["error"] = config_error
    if write_error:
        result["write_error"] = write_error
    return result


def tool_collect(args):
    sources_mod, storage_mod, http_mod, pipeline_mod, collectors_mod = _fin(
        "finmark.sources", "finmark.storage", "finmark.http",
        "finmark.pipeline", "finmark.collectors___init__")
    root = _out_dir(args)
    reg = sources_mod.SourceRegistry.load_merged(str(BASE_CONFIG), str(USER_CONFIG))
    storage = storage_mod.Storage(root)
    try:
        http = http_mod.HttpClient(min_interval=_float(args.get("min_interval"), 2.0, 0.0))
        pipe = pipeline_mod.Pipeline(reg, collectors_mod.build_collectors(http), storage)
        stats = pipe.run(types=_str_list(args.get("types")),
                         names=_str_list(args.get("names")),
                         limit_sources=_int(args.get("limit_sources")),
                         workers=_int(args.get("workers"), 4, 1, 16))
        data = stats.to_dict()
        errors = data.pop("errors", None) or []
        return {"ok": True, "out": str(root),
                "summary": {k: data.get(k) for k in ("started_at", "finished_at",
                            "sources_total", "sources_ok", "sources_failed",
                            "found", "new", "dup")},
                "errors_total": len(errors), "errors": errors[:20]}
    finally:
        storage.close()


def tool_analyze(args):
    storage_mod, analyze_mod = _fin("finmark.storage", "finmark.analyze")
    root = _out_dir(args)
    storage = storage_mod.Storage(root)
    try:
        result = analyze_mod.full_analysis(storage)
        path = root / "analysis.json"
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=list),
                        encoding="utf-8")
        summary = {
            "overview": result.get("overview"),
            "growth_30d": result.get("growth_30d"),
            "type_share": [list(x) for x in (result.get("type_share") or [])[:6]],
            "top_institutions": [list(x) for x in (result.get("top_institutions") or [])[:5]],
            "insights": result.get("insights") or [],
        }
        return {"ok": True, "path": str(path), "summary": summary}
    finally:
        storage.close()


def tool_report(args):
    storage_mod, report_mod, analyze_mod = _fin("finmark.storage", "finmark.report",
                                                "finmark.analyze")
    root = _out_dir(args)
    storage = storage_mod.Storage(root)
    try:
        if storage.count(status="ok") == 0:
            return {"ok": False, "out": str(root),
                    "error": "存储中还没有素材，请先运行 mcp__finmark__collect"}
        docx_path = root / "金融营销素材分析报告.docx"
        path = report_mod.build_report(storage, docx_path, charts_dir=root / "charts",
                                       max_detail_rows=_int(args.get("max_rows"), 50, 1, 1000))
        return {"ok": True, "path": str(path), "charts_dir": str(root / "charts"),
                "summary": {"overview": analyze_mod.overview(storage)}}
    finally:
        storage.close()


def tool_export_package(args):
    storage_mod, package_mod = _fin("finmark.storage", "finmark.package")
    root = _out_dir(args)
    storage = storage_mod.Storage(root)
    try:
        if storage.count(status="ok") == 0:
            return {"ok": False, "out": str(root),
                    "error": "存储中还没有素材，请先运行 mcp__finmark__collect"}
        zip_arg = args.get("zip")
        out_zip = (Path(os.path.expanduser(zip_arg)) if isinstance(zip_arg, str) and zip_arg.strip()
                   else root / "金融营销素材交付包.zip")
        report_docx = root / "金融营销素材分析报告.docx"
        res = package_mod.build_deliverable(storage, out_zip,
                                            report_path=report_docx if report_docx.exists() else None)
        return {"ok": True, "zip": res.get("zip"), "csv": res.get("csv"),
                "readme": res.get("readme"),
                "report_included": report_docx.exists(),
                "materials_total": storage.count(status="ok")}
    finally:
        storage.close()


def tool_run_all(args):
    (sources_mod, storage_mod, http_mod, pipeline_mod, collectors_mod,
     analyze_mod, report_mod, package_mod) = _fin(
        "finmark.sources", "finmark.storage", "finmark.http", "finmark.pipeline",
        "finmark.collectors___init__", "finmark.analyze", "finmark.report",
        "finmark.package")
    root = _out_dir(args)
    reg = sources_mod.SourceRegistry.load_merged(str(BASE_CONFIG), str(USER_CONFIG))
    storage = storage_mod.Storage(root)
    try:
        http = http_mod.HttpClient(min_interval=_float(args.get("min_interval"), 2.0, 0.0))
        pipe = pipeline_mod.Pipeline(reg, collectors_mod.build_collectors(http), storage)
        stats = pipe.run(types=_str_list(args.get("types")),
                         names=_str_list(args.get("names")),
                         limit_sources=_int(args.get("limit_sources")),
                         workers=_int(args.get("workers"), 4, 1, 16))
        data = stats.to_dict()
        errors = data.pop("errors", None) or []
        analysis = analyze_mod.full_analysis(storage)
        analysis_path = root / "analysis.json"
        analysis_path.write_text(json.dumps(analysis, ensure_ascii=False, indent=2,
                                            default=list), encoding="utf-8")
        report_docx = root / "金融营销素材分析报告.docx"
        report_path = report_mod.build_report(storage, report_docx,
                                              charts_dir=root / "charts",
                                              max_detail_rows=_int(args.get("max_rows"), 50, 1, 1000))
        res = package_mod.build_deliverable(storage, root / "金融营销素材交付包.zip",
                                            report_path=report_path)
        return {"ok": True, "out": str(root),
                "collect": {k: data.get(k) for k in ("started_at", "finished_at",
                            "sources_total", "sources_ok", "sources_failed",
                            "found", "new", "dup")},
                "errors_total": len(errors), "errors": errors[:10],
                "analysis_path": str(analysis_path),
                "report_path": str(report_path),
                "zip": res.get("zip"),
                "summary": {"overview": analysis.get("overview"),
                            "insights": analysis.get("insights")}}
    finally:
        storage.close()


def tool_sources_list(args):
    registry_admin = _fin("finmark.registry_admin")[0]
    rows = registry_admin.list_status(str(BASE_CONFIG), str(USER_CONFIG))
    sources = [{"name": n, "type": t, "origin": o, "enabled": bool(e)}
               for n, t, o, e in rows]
    enabled = sum(1 for s in sources if s["enabled"])
    return {"ok": True, "total": len(sources), "enabled": enabled,
            "disabled": len(sources) - enabled,
            "base_config": str(BASE_CONFIG), "user_config": str(USER_CONFIG),
            "sources": sources}


def tool_sources_add(args):
    registry_admin = _fin("finmark.registry_admin")[0]
    name = (args.get("name") or "").strip()
    type_ = (args.get("type") or "").strip()
    url = (args.get("url") or "").strip()
    if not name:
        return {"ok": False, "error": "name 不能为空"}
    if type_ not in INST_TYPES:
        return {"ok": False, "error": "未知机构类型 %s" % type_, "valid_types": INST_TYPES}
    if not url:
        return {"ok": False, "error": "url 不能为空"}
    channel = (args.get("channel") or "official_site").strip()
    if channel not in CHANNELS:
        return {"ok": False, "error": "未知渠道 %s" % channel, "valid_channels": CHANNELS}
    collector = (args.get("collector") or "web").strip()
    if collector not in COLLECTORS:
        return {"ok": False, "error": "未知收集器 %s" % collector, "valid_collectors": COLLECTORS}
    res = dict(registry_admin.add_institution(
        name, type_, url, channel=channel,
        keywords=_str_list(args.get("keywords")), collector=collector,
        path=str(USER_CONFIG)))
    res["ok"] = bool(res.get("success"))
    res["user_config"] = str(USER_CONFIG)
    return res


def tool_sources_remove(args):
    registry_admin = _fin("finmark.registry_admin")[0]
    name = (args.get("name") or "").strip()
    if not name:
        return {"ok": False, "error": "name 不能为空"}
    res = dict(registry_admin.remove_institution(name, path=str(USER_CONFIG)))
    res["ok"] = bool(res.get("success"))
    res["user_config"] = str(USER_CONFIG)
    return res


def tool_sources_set_enabled(args):
    registry_admin = _fin("finmark.registry_admin")[0]
    name = (args.get("name") or "").strip()
    if not name:
        return {"ok": False, "error": "name 不能为空"}
    enabled = args.get("enabled")
    if not isinstance(enabled, bool):
        return {"ok": False, "error": "enabled 必须是布尔值"}
    res = dict(registry_admin.set_enabled(name, enabled, path=str(USER_CONFIG)))
    res["ok"] = bool(res.get("success"))
    res["user_config"] = str(USER_CONFIG)
    return res


def tool_kb_push(args):
    storage_mod, kb_sync = _fin("finmark.storage", "finmark.kb_sync")
    root = _out_dir(args)
    storage = storage_mod.Storage(root)
    try:
        res = kb_sync.sync(storage, target=(args.get("target") or ""),
                           max_cards=_int(args.get("max_cards"), 300, 1, 5000))
    finally:
        storage.close()
    reply = {"ok": bool(res.get("success")), "out": str(root)}
    if not res.get("success"):
        reply["error"] = res.get("error") or "知识库同步失败"
        return reply
    reply["synced"] = res.get("ok") or []
    reply["failed"] = res.get("failed") or []
    reply["total_cards"] = res.get("total_cards")
    reply["total_institutions"] = res.get("total_institutions")
    details = res.get("details") or {}
    if details:
        reply["details"] = {
            name: {"files_written": len(files or []), "sample": list(files or [])[:8]}
            for name, files in details.items()}
    return reply


def tool_kb_add_target(args):
    storage_mod, kb_sync = _fin("finmark.storage", "finmark.kb_sync")
    name = (args.get("name") or "").strip()
    type_ = (args.get("type") or "").strip()
    if not name:
        return {"ok": False, "error": "name 不能为空"}
    if type_ not in KB_TYPES:
        return {"ok": False, "error": "未知目标类型 %s" % type_, "valid_types": KB_TYPES}
    path = (args.get("path") or "").strip()
    root = _out_dir(args)
    storage = storage_mod.Storage(root)
    try:
        res = dict(kb_sync.add_target(storage, name, type_, path=path,
                                      options=_options(args.get("options"))))
    finally:
        storage.close()
    res["ok"] = bool(res.get("success"))
    res["state_file"] = str(root / "kb_state.json")
    return res


def tool_kb_remove_target(args):
    storage_mod, kb_sync = _fin("finmark.storage", "finmark.kb_sync")
    name = (args.get("name") or "").strip()
    if not name:
        return {"ok": False, "error": "name 不能为空"}
    root = _out_dir(args)
    storage = storage_mod.Storage(root)
    try:
        res = dict(kb_sync.remove_target(storage, name))
    finally:
        storage.close()
    res["ok"] = bool(res.get("success"))
    return res


def tool_kb_list_targets(args):
    storage_mod, kb_sync = _fin("finmark.storage", "finmark.kb_sync")
    root = _out_dir(args)
    storage = storage_mod.Storage(root)
    try:
        targets = kb_sync.list_targets(storage)
    finally:
        storage.close()
    return {"ok": True, "out": str(root), "total": len(targets), "targets": targets}


def tool_kb_status(args):
    storage_mod, kb_sync = _fin("finmark.storage", "finmark.kb_sync")
    root = _out_dir(args)
    storage = storage_mod.Storage(root)
    try:
        status = kb_sync.status(storage)
    finally:
        storage.close()
    return dict(status or {}, ok=True, out=str(root))


HANDLERS = {
    "check_environment": tool_check_environment,
    "collect": tool_collect,
    "analyze": tool_analyze,
    "report": tool_report,
    "export_package": tool_export_package,
    "run_all": tool_run_all,
    "sources_list": tool_sources_list,
    "sources_add": tool_sources_add,
    "sources_remove": tool_sources_remove,
    "sources_set_enabled": tool_sources_set_enabled,
    "kb_push": tool_kb_push,
    "kb_add_target": tool_kb_add_target,
    "kb_remove_target": tool_kb_remove_target,
    "kb_list_targets": tool_kb_list_targets,
    "kb_status": tool_kb_status,
}


def _response(req_id, result=None, error=None):
    frame = {"jsonrpc": "2.0", "id": req_id}
    if error is not None:
        frame["error"] = error
    else:
        frame["result"] = result
    return frame


def _tool_error(req_id, payload, label):
    print("[finmark] %s" % label, file=sys.stderr)
    return _response(req_id, {"content": [
        {"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
        "isError": True})


def handle_request(req):
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}
    if method == "initialize":
        return _response(req_id, {
            "protocolVersion": params.get("protocolVersion", "2024-11-05"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        })
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "ping":
        return _response(req_id, {})
    if method == "tools/list":
        return _response(req_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        handler = HANDLERS.get(name)
        if handler is None:
            return _response(req_id, error={"code": -32601, "message": "未知工具：%s" % name})
        try:
            result = handler(arguments)
            return _response(req_id, {"content": [
                {"type": "text",
                 "text": json.dumps(result, ensure_ascii=False, default=list)}]})
        except DependencyError as exc:
            return _tool_error(req_id, {"ok": False, "error": str(exc), "hint": exc.hint},
                               "tool %s missing dependency: %s" % (name, exc))
        except Exception as exc:  # surface as tool error, keep the stream alive
            traceback.print_exc(file=sys.stderr)
            return _tool_error(req_id,
                               {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)},
                               "tool %s failed: %s" % (name, exc))
    return _response(req_id, error={"code": -32601, "message": "未知方法：%s" % method})


def serve(stdin=None, stdout=None):
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    print("[finmark] MCP server v%s 启动（stdio）" % SERVER_VERSION, file=sys.stderr)
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            stdout.write(json.dumps(_response(None, error={"code": -32700,
                                                           "message": str(exc)})) + "\n")
            stdout.flush()
            continue
        if isinstance(req, list):
            responses = [r for r in (handle_request(x) for x in req) if r]
            if responses:
                stdout.write(json.dumps(responses, ensure_ascii=False) + "\n")
        else:
            response = handle_request(req)
            if response:
                stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
        stdout.flush()


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    try:
        serve()
    except KeyboardInterrupt:
        return 0
    except Exception:
        traceback.print_exc(file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


# LOGGING_AND_COMMENTS_DECISIONS
# stdout carries JSON-RPC frames only; every diagnostic goes to stderr so the
# host can never mis-parse a log line. finmark modules import lazily inside
# handlers: a missing pip package becomes an isError tool result with a pip
# install hint instead of a dead server. All runtime writes go to ~/.finmark
# (or FINMARK_OUT / the out argument); the installed bundle stays read-only.
