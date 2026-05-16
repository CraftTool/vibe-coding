"""
阻断报告生成节点 — 当存在 critical 漏洞时，生成阻断 PDF 报告
"""
import os
import json
import logging
from typing import List, Dict, Any
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context
from coze_coding_dev_sdk import DocumentGenerationClient
from graphs.state import BlockReportGenInput, BlockReportGenOutput

logger = logging.getLogger(__name__)


def block_report_gen_node(
    state: BlockReportGenInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> BlockReportGenOutput:
    """
    title: 阻断报告生成
    desc: 发现 critical 漏洞时，生成阻断报告 PDF
    integrations: Document Generation
    """
    critical_issues = [
        issue for issue in state.security_issues
        if isinstance(issue, dict) and issue.get("severity") == "critical"
    ]

    # 构建 Markdown 报告
    now = __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    md_lines = [
        "# 🔴 代码审查 — 阻断报告",
        "",
        f"**生成时间**: {now}",
        "",
        "---",
        "",
        "## ⛔ PR 已被阻断",
        "",
        f"检测到 **{len(critical_issues)}** 个 Critical 级别安全漏洞，PR 不允许合并。",
        "",
        "---",
        "",
        "## 🔴 Critical 漏洞详情",
        "",
    ]

    for idx, issue in enumerate(critical_issues, 1):
        md_lines.extend([
            f"### {idx}. {issue.get('type', '未知漏洞')}",
            "",
            f"- **文件**: `{issue.get('file', 'N/A')}`",
            f"- **行号**: {issue.get('line', 'N/A')}",
            f"- **CWE**: {issue.get('cwe_id', 'N/A')}",
            f"- **严重级别**: 🔴 CRITICAL",
            f"- **描述**: {issue.get('description', 'N/A')}",
            "",
            "**问题代码**:",
            f"```",
            f"{issue.get('code_snippet', 'N/A')}",
            f"```",
            "",
            "**修改建议**:",
            f"{issue.get('suggestion', 'N/A')}",
            "",
            "---",
            "",
        ])

    # 统计所有安全问题
    total_security = len(state.security_issues)
    md_lines.extend([
        "## 📊 安全概况",
        "",
        f"| 级别 | 数量 |",
        f"|------|------|",
    ])
    severity_counts: Dict[str, int] = {}
    for issue in state.security_issues:
        if isinstance(issue, dict):
            sev = issue.get("severity", "unknown")
            severity_counts[sev] = severity_counts.get(sev, 0) + 1
    for sev in ["critical", "high", "medium", "low"]:
        if sev in severity_counts:
            md_lines.append(f"| {sev.upper()} | {severity_counts[sev]} |")
    md_lines.extend([
        "",
        "---",
        "",
        "## ✅ 修复要求",
        "",
        f"1. **必须修复** 以上 {len(critical_issues)} 个 Critical 漏洞",
        "2. 修复后重新提交 PR 触发审查",
        "3. 确保所有 critical 和 high 级别问题均已解决",
        "",
    ])

    markdown_content = "\n".join(md_lines)

    # 生成 PDF
    try:
        doc_client = DocumentGenerationClient()
        url = doc_client.create_pdf_from_markdown(markdown_content, "block_report")
        logger.info(f"Block report generated: {url}")
    except Exception as e:
        logger.error(f"Failed to generate block report PDF: {e}")
        # fallback: 报告无法生成 PDF
        url = f"BLOCK_REPORT_GENERATION_FAILED: {e}"

    return BlockReportGenOutput(block_report_url=url)