"""
代码审查与质量报告工作流 — 状态定义
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


# ========== 全局状态 ==========
class GlobalState(BaseModel):
    """全局状态"""
    pr_url: str = Field(default="", description="PR链接或代码仓库URL")
    code_content: str = Field(default="", description="拉取的代码内容")
    file_list: List[str] = Field(default=[], description="文件列表")
    diff_content: str = Field(default="", description="PR diff 内容")
    style_issues: List[Dict[str, Any]] = Field(default=[], description="代码规范问题列表")
    security_issues: List[Dict[str, Any]] = Field(default=[], description="安全漏洞列表")
    perf_issues: List[Dict[str, Any]] = Field(default=[], description="性能瓶颈列表")
    coverage_issues: List[Dict[str, Any]] = Field(default=[], description="测试覆盖问题列表")
    score: float = Field(default=0.0, description="综合评分")
    quality_level: str = Field(default="", description="质量等级")
    dimension_scores: Dict[str, float] = Field(default={}, description="各维度评分")
    verdict: str = Field(default="", description="审查结论")
    summary: str = Field(default="", description="审查摘要")
    top_issues: List[str] = Field(default=[], description="Top 问题列表")
    report_url: str = Field(default="", description="最终审查报告URL")
    block_report_url: str = Field(default="", description="阻断报告URL")


# ========== 图出入参 ==========
class GraphInput(BaseModel):
    """工作流输入"""
    pr_url: str = Field(..., description="PR链接或代码仓库URL，例如 https://github.com/user/repo/pull/42")


class GraphOutput(BaseModel):
    """工作流输出"""
    verdict: str = Field(..., description="审查结论：APPROVE / APPROVE_WITH_CHANGES / REJECT")
    score: float = Field(default=0.0, description="综合评分（0-100），阻断路径为0")
    quality_level: str = Field(default="", description="质量等级：A / B / C / D")
    report_url: str = Field(default="", description="审查报告PDF URL（正常路径）")
    block_report_url: str = Field(default="", description="阻断报告URL（阻断路径）")
    summary: str = Field(default="", description="审查摘要")
    top_issues: List[str] = Field(default=[], description="Top 问题列表")


# ========== 节点出入参 ==========

class FetchCodeInput(BaseModel):
    """拉取代码节点输入"""
    pr_url: str = Field(..., description="PR链接或代码仓库URL")


class FetchCodeOutput(BaseModel):
    """拉取代码节点输出"""
    code_content: str = Field(..., description="拉取的代码内容")
    file_list: List[str] = Field(default=[], description="文件列表")
    diff_content: str = Field(default="", description="PR diff 内容")


class CodeStyleInput(BaseModel):
    """代码规范检查节点输入"""
    code_content: str = Field(..., description="拉取的代码内容")


class CodeStyleOutput(BaseModel):
    """代码规范检查节点输出"""
    style_issues: List[Dict[str, Any]] = Field(default=[], description="代码规范问题列表")


class SecurityScanInput(BaseModel):
    """安全漏洞扫描节点输入"""
    code_content: str = Field(..., description="拉取的代码内容")


class SecurityScanOutput(BaseModel):
    """安全漏洞扫描节点输出"""
    security_issues: List[Dict[str, Any]] = Field(default=[], description="安全漏洞列表")


class PerformanceAnalysisInput(BaseModel):
    """性能瓶颈分析节点输入"""
    code_content: str = Field(..., description="拉取的代码内容")


class PerformanceAnalysisOutput(BaseModel):
    """性能瓶颈分析节点输出"""
    perf_issues: List[Dict[str, Any]] = Field(default=[], description="性能瓶颈列表")


class TestCoverageInput(BaseModel):
    """测试覆盖率评估节点输入"""
    code_content: str = Field(..., description="拉取的代码内容")
    file_list: List[str] = Field(default=[], description="文件列表")


class TestCoverageOutput(BaseModel):
    """测试覆盖率评估节点输出"""
    coverage_issues: List[Dict[str, Any]] = Field(default=[], description="测试覆盖问题列表")


class SeverityCheckInput(BaseModel):
    """严重漏洞检查条件节点输入"""
    security_issues: List[Dict[str, Any]] = Field(default=[], description="安全漏洞列表")


class BlockReportGenInput(BaseModel):
    """阻断报告生成节点输入"""
    security_issues: List[Dict[str, Any]] = Field(..., description="安全漏洞列表（含 critical 漏洞）")


class BlockReportGenOutput(BaseModel):
    """阻断报告生成节点输出"""
    block_report_url: str = Field(..., description="阻断报告PDF URL")


class ComprehensiveScoringInput(BaseModel):
    """综合评分节点输入"""
    style_issues: List[Dict[str, Any]] = Field(default=[], description="代码规范问题列表")
    security_issues: List[Dict[str, Any]] = Field(default=[], description="安全漏洞列表")
    perf_issues: List[Dict[str, Any]] = Field(default=[], description="性能瓶颈列表")
    coverage_issues: List[Dict[str, Any]] = Field(default=[], description="测试覆盖问题列表")


class ComprehensiveScoringOutput(BaseModel):
    """综合评分节点输出"""
    score: float = Field(..., description="综合评分（0-100）")
    quality_level: str = Field(..., description="质量等级：A(>=90) / B(70-89) / C(50-69) / D(<50)")
    dimension_scores: Dict[str, float] = Field(default={}, description="各维度评分")
    verdict: str = Field(..., description="审查结论：APPROVE / APPROVE_WITH_CHANGES / REJECT")
    summary: str = Field(..., description="审查摘要")
    top_issues: List[str] = Field(default=[], description="Top 问题列表")


class ReportGenInput(BaseModel):
    """最终报告生成节点输入"""
    score: float = Field(..., description="综合评分")
    quality_level: str = Field(..., description="质量等级")
    dimension_scores: Dict[str, float] = Field(default={}, description="各维度评分")
    verdict: str = Field(..., description="审查结论")
    summary: str = Field(..., description="审查摘要")
    top_issues: List[str] = Field(default=[], description="Top 问题列表")
    style_issues: List[Dict[str, Any]] = Field(default=[], description="代码规范问题列表")
    security_issues: List[Dict[str, Any]] = Field(default=[], description="安全漏洞列表")
    perf_issues: List[Dict[str, Any]] = Field(default=[], description="性能瓶颈列表")
    coverage_issues: List[Dict[str, Any]] = Field(default=[], description="测试覆盖问题列表")


class ReportGenOutput(BaseModel):
    """最终报告生成节点输出"""
    report_url: str = Field(..., description="审查报告PDF URL")