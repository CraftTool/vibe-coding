"""
测试覆盖率评估 Agent 节点
"""
import os
import json
import re
import logging
from typing import List, Optional, Dict, Any
from jinja2 import Template
from langchain_core.runnables import RunnableConfig
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context
from coze_coding_dev_sdk import LLMClient
from graphs.state import TestCoverageInput, TestCoverageOutput

logger = logging.getLogger(__name__)


def test_coverage_node(
    state: TestCoverageInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> TestCoverageOutput:
    """
    title: 测试覆盖率评估
    desc: 使用大语言模型评估代码的测试覆盖情况
    integrations: 大语言模型
    """
    ctx = runtime.context if hasattr(runtime, "context") else None

    # 读取配置文件
    cfg_file = os.path.join(os.getenv("COZE_WORKSPACE_PATH", ""), config["metadata"]["llm_cfg"])
    with open(cfg_file, "r") as fd:
        _cfg = json.load(fd)

    llm_config_dict = _cfg.get("config", {})
    sp = _cfg.get("sp", "")
    up_template_str = _cfg.get("up", "")

    # 渲染用户提示词
    up_tpl = Template(up_template_str)
    file_list_str = json.dumps(state.file_list, ensure_ascii=False, indent=2)
    user_prompt = up_tpl.render(code_content=state.code_content, file_list=file_list_str)

    # 调用 LLM
    client = LLMClient(ctx=ctx)
    messages = [
        SystemMessage(content=sp),
        HumanMessage(content=user_prompt),
    ]

    resp = client.invoke(
        messages=messages,
        model=llm_config_dict.get("model", "doubao-seed-2-0-lite-260215"),
        temperature=llm_config_dict.get("temperature", 0.1),
        top_p=llm_config_dict.get("top_p", 0.1),
        max_completion_tokens=llm_config_dict.get("max_completion_tokens", 4096),
        thinking=llm_config_dict.get("thinking", "disabled"),
    )

    # 解析响应内容
    content = resp.content
    if isinstance(content, list):
        text_parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                text_parts.append(item.get("text", ""))
            elif isinstance(item, str):
                text_parts.append(item)
        content = " ".join(text_parts)
    elif not isinstance(content, str):
        content = str(content)

    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*", "", content)
        content = re.sub(r"\s*```$", "", content)
    content = content.strip()

    coverage_issues = []
    try:
        parsed = json.loads(content)
        if isinstance(parsed, dict):
            # 提取 coverage_issues
            issues = parsed.get("coverage_issues", [])
            if isinstance(issues, list):
                coverage_issues = issues
            # 保留 overall_coverage 等信息在 issues 中
            if "overall_coverage" in parsed:
                coverage_issues.append({
                    "type": "overall",
                    "overall_coverage": parsed.get("overall_coverage", 0),
                    "test_files": parsed.get("test_files", 0),
                    "source_files": parsed.get("source_files", 0),
                    "untested_modules": parsed.get("untested_modules", []),
                })
        elif isinstance(parsed, list):
            coverage_issues = parsed
    except json.JSONDecodeError:
        logger.error(f"Failed to parse LLM response as JSON: {content[:200]}")
        json_match = re.search(r"\{[\s\S]*\}", content)
        if json_match:
            try:
                parsed = json.loads(json_match.group())
                if isinstance(parsed, dict):
                    issues = parsed.get("coverage_issues", [])
                    if isinstance(issues, list):
                        coverage_issues = issues
                    if "overall_coverage" in parsed:
                        coverage_issues.append({
                            "type": "overall",
                            "overall_coverage": parsed.get("overall_coverage", 0),
                            "test_files": parsed.get("test_files", 0),
                            "source_files": parsed.get("source_files", 0),
                            "untested_modules": parsed.get("untested_modules", []),
                        })
            except json.JSONDecodeError:
                pass

    if not isinstance(coverage_issues, list):
        coverage_issues = []

    return TestCoverageOutput(coverage_issues=coverage_issues)