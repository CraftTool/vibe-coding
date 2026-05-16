"""
代码规范检查 Agent 节点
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
from graphs.state import CodeStyleInput, CodeStyleOutput

logger = logging.getLogger(__name__)


def code_style_node(
    state: CodeStyleInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> CodeStyleOutput:
    """
    title: 代码规范检查
    desc: 使用大语言模型对代码进行命名、格式、结构等规范检查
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
    user_prompt = up_tpl.render(code_content=state.code_content)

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

    # 移除可能的 Markdown 代码块标记
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*", "", content)
        content = re.sub(r"\s*```$", "", content)
    content = content.strip()

    # 解析 JSON
    style_issues = []
    try:
        parsed = json.loads(content)
        if isinstance(parsed, dict) and "style_issues" in parsed:
            style_issues = parsed["style_issues"]
        elif isinstance(parsed, list):
            style_issues = parsed
    except json.JSONDecodeError:
        logger.error(f"Failed to parse LLM response as JSON: {content[:200]}")
        # 尝试从文本中提取 JSON
        json_match = re.search(r"\{[\s\S]*\}", content)
        if json_match:
            try:
                parsed = json.loads(json_match.group())
                if isinstance(parsed, dict) and "style_issues" in parsed:
                    style_issues = parsed["style_issues"]
            except json.JSONDecodeError:
                pass

    if not isinstance(style_issues, list):
        style_issues = []

    return CodeStyleOutput(style_issues=style_issues)