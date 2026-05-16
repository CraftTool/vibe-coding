"""
代码审查与质量报告 — 主图编排
"""
import logging
from typing import Any, Dict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, END
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context
from graphs.state import (
    GlobalState,
    GraphInput,
    GraphOutput,
    SeverityCheckInput,
)
from graphs.nodes.fetch_code_node import fetch_code_node
from graphs.nodes.code_style_node import code_style_node
from graphs.nodes.security_scan_node import security_scan_node
from graphs.nodes.performance_analysis_node import performance_analysis_node
from graphs.nodes.test_coverage_node import test_coverage_node
from graphs.nodes.block_report_gen_node import block_report_gen_node
from graphs.nodes.comprehensive_scoring_node import comprehensive_scoring_node
from graphs.nodes.report_gen_node import report_gen_node

logger = logging.getLogger(__name__)


# ========== 汇聚节点（用于 4 路并行汇聚） ==========

class MergeInput(BaseModel):
    """汇聚节点输入 — 仅用于触发，不读取具体字段"""
    style_issues: list = Field(default=[], description="代码规范问题")
    security_issues: list = Field(default=[], description="安全漏洞")
    perf_issues: list = Field(default=[], description="性能问题")
    coverage_issues: list = Field(default=[], description="测试覆盖问题")


class MergeOutput(BaseModel):
    """汇聚节点输出 — 空输出，仅用于汇聚"""
    dummy: str = Field(default="", description="占位字段")


def merge_node(
    state: MergeInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> MergeOutput:
    """
    title: 汇聚节点
    desc: 等待 4 路并行分析全部完成后，触发条件分支判断
    """
    # 此节点仅用于汇聚，不做任何业务逻辑
    return MergeOutput(dummy="merged")


# ========== 条件分支函数 ==========

def severity_check(state: SeverityCheckInput) -> str:
    """
    title: 严重漏洞检查
    desc: 检查安全扫描结果中是否存在 critical 级别漏洞，有则阻断PR
    """
    if not isinstance(state.security_issues, list):
        return "继续评分"

    critical_count = sum(
        1 for issue in state.security_issues
        if isinstance(issue, dict) and issue.get("severity") == "critical"
    )

    if critical_count > 0:
        return "阻断"
    return "继续评分"


# ========== 图构建 ==========

def build_graph() -> StateGraph:
    """构建代码审查工作流图"""

    builder = StateGraph(
        GlobalState,
        input_schema=GraphInput,
        output_schema=GraphOutput,
    )

    # === 添加节点 ===
    builder.add_node("fetch_code", fetch_code_node)

    # 4 路并行分析节点
    builder.add_node("code_style", code_style_node, metadata={"llm_cfg": "config/code_style_llm_cfg.json"})
    builder.add_node("security_scan", security_scan_node, metadata={"llm_cfg": "config/security_scan_llm_cfg.json"})
    builder.add_node("performance_analysis", performance_analysis_node, metadata={"llm_cfg": "config/performance_llm_cfg.json"})
    builder.add_node("test_coverage", test_coverage_node, metadata={"llm_cfg": "config/test_coverage_llm_cfg.json"})

    # 汇聚节点（4 路并行汇聚点）
    builder.add_node("merge", merge_node)

    # 阻断路径
    builder.add_node("block_report_gen", block_report_gen_node)

    # 正常评分路径
    builder.add_node("comprehensive_scoring", comprehensive_scoring_node, metadata={"llm_cfg": "config/scoring_llm_cfg.json"})
    builder.add_node("report_gen", report_gen_node)

    # === 设置入口 ===
    builder.set_entry_point("fetch_code")

    # === 边：fetch_code → 4 路并行 ===
    builder.add_edge("fetch_code", "code_style")
    builder.add_edge("fetch_code", "security_scan")
    builder.add_edge("fetch_code", "performance_analysis")
    builder.add_edge("fetch_code", "test_coverage")

    # === 4 路汇聚到 merge 节点 ===
    # 使用列表语法确保所有 4 路完成后才触发 merge
    builder.add_edge(["code_style", "security_scan", "performance_analysis", "test_coverage"], "merge")

    # === merge → 条件分支 ===
    builder.add_conditional_edges(
        source="merge",
        path=severity_check,
        path_map={
            "阻断": "block_report_gen",
            "继续评分": "comprehensive_scoring",
        },
    )

    # === 阻断路径 ===
    builder.add_edge("block_report_gen", END)

    # === 正常评分路径 ===
    builder.add_edge("comprehensive_scoring", "report_gen")
    builder.add_edge("report_gen", END)

    return builder


# ========== 编译图 ==========

graph = build_graph()
main_graph = graph.compile()


# ========== 便捷调用 ==========

def run_review(pr_url: str) -> dict:
    """
    运行代码审查
    Args:
        pr_url: PR 链接
    Returns:
        审查结果 dict
    """
    result = main_graph.invoke({"pr_url": pr_url})

    # 构造输出
    output = {
        "verdict": result.get("verdict", "REJECT"),
        "score": result.get("score", 0.0),
        "quality_level": result.get("quality_level", ""),
        "report_url": result.get("report_url", ""),
        "block_report_url": result.get("block_report_url", ""),
        "summary": result.get("summary", ""),
        "top_issues": result.get("top_issues", []),
    }
    return output