"""
最终审查报告生成节点 — 生成包含完整分析结果的 PDF 报告
"""
import json
import logging
from typing import List, Dict, Any
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context
from coze_coding_dev_sdk import DocumentGenerationClient
from graphs.state import ReportGenInput, ReportGenOutput

logger = logging.getLogger(__name__)


def report_gen_node(
    state: ReportGenInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> ReportGenOutput:
    """
    title: 生成审查报告
    desc: 综合所有分析结果，生成完整的 PDF 审查报告
    integrations: Document Generation
    """
    now = __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # === 统计 ===
    style_count = len(state.style_issues)
    security_count = len(state.security_issues)
    perf_count = len(state.perf_issues)
    coverage_count = len(state.coverage_issues)
    total_issues = style_count + security_count + perf_count + coverage_count

    # 严重程度统计
    severity_map: Dict[str, int] = {"critical": 0, "high": 0, "medium": 0, "low": 0, "warning": 0, "info": 0}
    for issue_list in [state.style_issues, state.security_issues, state.perf_issues, state.coverage_issues]:
        for issue in issue_list:
            if isinstance(issue, dict):
                sev = issue.get("severity", "").lower()
                if sev in severity_map:
                    severity_map[sev] += 1
                elif sev == "error":
                    severity_map["high"] += 1

    critical_count = severity_map.get("critical", 0)
    high_count = severity_map.get("high", 0)
    medium_count = severity_map.get("medium", 0)
    low_count = severity_map.get("low", 0) + severity_map.get("warning", 0) + severity_map.get("info", 0)

    # 渲染进度条
    def render_bar(score: float, width: int = 20) -> str:
        filled = int(score / 100 * width)
        return "█" * filled + "░" * (width - filled)

    # === 构建 Markdown 报告 ===
    md_lines = []

    # 标题
    md_lines.extend([
        "# 🔍 代码审查报告",
        "",
        f"**生成时间**: {now}",
        "",
        "---",
        "",
        "## 📊 综合评分",
        "",
        f"| 维度 | 评分 |",
        f"|------|------|",
    ])
    if state.dimension_scores:
        for dim, dim_score in state.dimension_scores.items():
            md_lines.append(f"| {dim} | {dim_score}/100 {render_bar(dim_score)} |")
    md_lines.extend([
        "",
        f"**综合评分**: {state.score}/100",
        "",
        f"**质量等级**: {state.quality_level}",
        "",
        f"**审查结论**: {state.verdict}",
        "",
        f"**摘要**: {state.summary}",
        "",
        "---",
        "",
        "## 一、概览",
        "",
        f"| 指标 | 数值 |",
        f"|------|------|",
        f"| 发现的问题总数 | {total_issues} |",
        f"| 🔴 Critical | {critical_count} |",
        f"| 🟡 High | {high_count} |",
        f"| 🟢 Medium/Low | {medium_count + low_count} |",
        "",
    ])

    # Top Issues
    if state.top_issues:
        md_lines.extend([
            "### Top 问题",
            "",
        ])
        for issue in state.top_issues:
            md_lines.append(f"- {issue}")
        md_lines.append("")

    md_lines.append("---")

    # 二、安全漏洞
    if state.security_issues:
        md_lines.extend([
            "",
            "## 二、安全漏洞",
            "",
        ])
        # critical first
        sorted_security = sorted(
            state.security_issues,
            key=lambda x: {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}.get(
                x.get("severity", "").lower() if isinstance(x, dict) else "info", 5
            ),
        )
        for issue in sorted_security:
            if not isinstance(issue, dict):
                continue
            sev = issue.get("severity", "").lower()
            level_icon = {"critical": "🔴", "high": "🟡", "medium": "🟢", "low": "ℹ️"}.get(sev, "ℹ️")
            md_lines.extend([
                f"### {level_icon} [{sev.upper()}] {issue.get('type', '未知')}",
                "",
                f"- **文件**: `{issue.get('file', 'N/A')}`",
                f"- **行号**: {issue.get('line', 'N/A')}",
            ])
            if issue.get("cwe_id"):
                md_lines.append(f"- **CWE**: {issue.get('cwe_id')}")
            md_lines.extend([
                f"- **描述**: {issue.get('description', 'N/A')}",
                "",
                f"**修改建议**:",
                f"",
                f"{issue.get('suggestion', 'N/A')}",
                "",
                "---",
                "",
            ])

    # 三、代码规范
    if state.style_issues:
        md_lines.extend([
            "",
            "## 三、代码规范问题",
            "",
        ])
        for issue in state.style_issues:
            if not isinstance(issue, dict):
                continue
            sev = issue.get("severity", "").lower()
            level_icon = {"error": "🔴", "warning": "🟡", "info": "ℹ️"}.get(sev, "🟡")
            md_lines.append(
                f"{level_icon} **{issue.get('file', 'N/A')}**:{issue.get('line', 'N/A')} "
                f"— {issue.get('description', 'N/A')}"
            )
            md_lines.append(f"  > 💡 {issue.get('suggestion', '')}")
            md_lines.append("")
        md_lines.append("---")

    # 四、性能问题
    if state.perf_issues:
        md_lines.extend([
            "",
            "## 四、性能瓶颈",
            "",
        ])
        for issue in state.perf_issues:
            if not isinstance(issue, dict):
                continue
            sev = issue.get("severity", "").lower()
            level_icon = {"high": "🟡", "medium": "🟢", "low": "ℹ️"}.get(sev, "🟡")
            complexity = issue.get("complexity", "")
            complexity_str = f" | 复杂度: {complexity}" if complexity else ""
            md_lines.append(
                f"{level_icon} **{issue.get('file', 'N/A')}**:{issue.get('line', 'N/A')} "
                f"— {issue.get('type', 'N/A')}{complexity_str}"
            )
            md_lines.append(f"  > {issue.get('description', 'N/A')}")
            md_lines.append(f"  > 💡 {issue.get('suggestion', '')}")
            md_lines.append("")
        md_lines.append("---")

    # 五、测试覆盖
    if state.coverage_issues:
        md_lines.extend([
            "",
            "## 五、测试覆盖",
            "",
        ])
        # 提取 overall 统计数据
        overall_data = {}
        normal_issues = []
        for issue in state.coverage_issues:
            if isinstance(issue, dict) and issue.get("type") == "overall":
                overall_data = issue
            else:
                normal_issues.append(issue)

        if overall_data:
            ov_coverage = overall_data.get("overall_coverage", 0)
            if isinstance(ov_coverage, (int, float)):
                md_lines.append(f"**整体覆盖率**: {ov_coverage * 100:.0f}%")
            md_lines.append(f"**测试文件**: {overall_data.get('test_files', 'N/A')}")
            md_lines.append(f"**源文件**: {overall_data.get('source_files', 'N/A')}")
            untested = overall_data.get("untested_modules", [])
            if untested:
                md_lines.append(f"**无测试模块**: {', '.join(untested)}")
            md_lines.append("")

        for issue in normal_issues:
            if not isinstance(issue, dict):
                continue
            sev = issue.get("severity", "").lower()
            level_icon = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(sev, "🟡")
            md_lines.append(
                f"{level_icon} **{issue.get('file', 'N/A')}**:{issue.get('line_range', 'N/A')} "
                f"— {issue.get('type', 'N/A')}"
            )
            md_lines.append(f"  > {issue.get('description', 'N/A')}")
            md_lines.append(f"  > 💡 {issue.get('suggestion', '')}")
            md_lines.append("")
        md_lines.append("---")

    # 六、各维度评分
    md_lines.extend([
        "",
        "## 六、各维度评分",
        "",
    ])
    if state.dimension_scores:
        for dim, dim_score in state.dimension_scores.items():
            bar = render_bar(dim_score)
            md_lines.append(f"| {dim} | {bar} {dim_score:.0f}/100 |")
        md_lines.append("")

    # 结论
    md_lines.extend([
        "---",
        "",
        "## 结论",
        "",
        f"**综合评分**: {state.score}/100 — {state.quality_level}",
        "",
        f"**审查结论**: {state.verdict}",
        "",
        f"**摘要**: {state.summary}",
        "",
    ])

    if state.top_issues:
        md_lines.extend([
            "**重点关注**:",
            "",
        ])
        for issue in state.top_issues:
            md_lines.append(f"- {issue}")
        md_lines.append("")

    markdown_content = "\n".join(md_lines)

    # 生成 PDF
    try:
        doc_client = DocumentGenerationClient()
        url = doc_client.create_pdf_from_markdown(markdown_content, "code_review_report")
        logger.info(f"Review report generated: {url}")
    except Exception as e:
        logger.error(f"Failed to generate review report PDF: {e}")
        url = f"REPORT_GENERATION_FAILED: {e}"

    return ReportGenOutput(report_url=url)