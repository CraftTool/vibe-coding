"""
综合评分 Agent 节点 — 根据 4 路分析结果给出综合评分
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
from graphs.state import ComprehensiveScoringInput, ComprehensiveScoringOutput

logger = logging.getLogger(__name__)


def comprehensive_scoring_node(
    state: ComprehensiveScoringInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> ComprehensiveScoringOutput:
    """
    title: 综合评分
    desc: 使用大语言模型综合 4 路分析结果，给出评分和审查结论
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
    user_prompt = up_tpl.render(
        style_issues=json.dumps(state.style_issues, ensure_ascii=False, indent=2),
        security_issues=json.dumps(state.security_issues, ensure_ascii=False, indent=2),
        perf_issues=json.dumps(state.perf_issues, ensure_ascii=False, indent=2),
        coverage_issues=json.dumps(state.coverage_issues, ensure_ascii=False, indent=2),
    )

    # 调用 LLM
    client = LLMClient(ctx=ctx)
    messages = [
        SystemMessage(content=sp),
        HumanMessage(content=user_prompt),
    ]

    resp = client.invoke(
        messages=messages,
        model=llm_config_dict.get("model", "doubao-seed-2-0-pro-260215"),
        temperature=llm_config_dict.get("temperature", 0.2),
        top_p=llm_config_dict.get("top_p", 0.1),
        max_completion_tokens=llm_config_dict.get("max_completion_tokens", 4096),
        thinking=llm_config_dict.get("thinking", "enabled"),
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

    # 解析 JSON
    score = 0.0
    quality_level = "D (<50)"
    dimension_scores = {}
    verdict = "REJECT"
    summary = "评分解析失败"
    top_issues = []

    try:
        parsed = json.loads(content)
        score = float(parsed.get("score", 0))
        quality_level = parsed.get("quality_level", "D (<50)")
        dimension_scores = parsed.get("dimension_scores", {})
        verdict = parsed.get("verdict", "REJECT")
        summary = parsed.get("summary", "无法生成摘要")
        top_issues = parsed.get("top_issues", [])
    except json.JSONDecodeError:
        logger.error(f"Failed to parse scoring LLM response as JSON: {content[:300]}")
        json_match = re.search(r"\{[\s\S]*\}", content)
        if json_match:
            try:
                parsed = json.loads(json_match.group())
                score = float(parsed.get("score", 0))
                quality_level = parsed.get("quality_level", "D (<50)")
                dimension_scores = parsed.get("dimension_scores", {})
                verdict = parsed.get("verdict", "REJECT")
                summary = parsed.get("summary", "无法生成摘要")
                top_issues = parsed.get("top_issues", [])
            except (json.JSONDecodeError, ValueError, TypeError) as e:
                logger.error(f"Fallback JSON parsing also failed: {e}")

    if not isinstance(top_issues, list):
        top_issues = []
    if not isinstance(dimension_scores, dict):
        dimension_scores = {}

    return ComprehensiveScoringOutput(
        score=score,
        quality_level=quality_level,
        dimension_scores=dimension_scores,
        verdict=verdict,
        summary=summary,
        top_issues=top_issues,
    )