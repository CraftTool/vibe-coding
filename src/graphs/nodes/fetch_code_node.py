"""
拉取代码节点 — 使用 Fetch URL 技能拉取 PR 代码和 diff 信息
"""
import os
import json
import re
import logging
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context
from coze_coding_dev_sdk.fetch import FetchClient
from graphs.state import FetchCodeInput, FetchCodeOutput

logger = logging.getLogger(__name__)


def fetch_code_node(
    state: FetchCodeInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> FetchCodeOutput:
    """
    title: 拉取 PR 代码
    desc: 使用 Fetch URL 技能拉取 PR 的 diff 内容和文件列表
    integrations: Fetch URL
    """
    ctx = runtime.context if hasattr(runtime, "context") else None
    client = FetchClient(ctx=ctx)

    pr_url = state.pr_url.strip()

    # 尝试构造 raw diff URL (GitHub / GitLab 支持 .diff 后缀)
    diff_url = None
    if pr_url.endswith("/"):
        pr_url = pr_url.rstrip("/")

    # 如果已经是 .diff 结尾，直接使用
    if pr_url.endswith(".diff"):
        diff_url = pr_url
    # GitHub PR: https://github.com/user/repo/pull/42 → .diff
    elif "github.com" in pr_url and "/pull/" in pr_url:
        diff_url = f"{pr_url}.diff"
    # GitLab MR: https://gitlab.com/user/repo/-/merge_requests/42 → .diff
    elif "gitlab.com" in pr_url and "/merge_requests/" in pr_url:
        diff_url = f"{pr_url}.diff"
    else:
        # 尝试直接使用原始 URL
        diff_url = pr_url

    diff_content = ""
    code_content = ""
    file_list: List[str] = []

    # 1. 拉取 diff 内容
    logger.info(f"Fetching diff from: {diff_url}")
    try:
        diff_resp = client.fetch(url=diff_url)
        if diff_resp.status_code == 0:
            text_parts = [
                item.text
                for item in diff_resp.content
                if item.type == "text" and hasattr(item, "text") and item.text
            ]
            diff_content = "\n".join(text_parts)

            # 从 diff 内容中提取文件列表
            file_pattern = r"(?:\+\+\+ b/|\-\-\- a/)(.+?)(?:\t|$)"
            found_files = re.findall(file_pattern, diff_content)
            file_list = sorted(set(f for f in found_files if f and f != "/dev/null"))

        else:
            logger.warning(f"Diff fetch returned status {diff_resp.status_code}: {diff_resp.status_message}")
            # fallback: 直接拉取 PR 页面
            page_resp = client.fetch(url=pr_url)
            if page_resp.status_code == 0:
                text_parts = [
                    item.text
                    for item in page_resp.content
                    if item.type == "text" and hasattr(item, "text") and item.text
                ]
                diff_content = "\n".join(text_parts)
    except Exception as e:
        logger.error(f"Failed to fetch diff: {e}")
        # 尝试拉取 PR 页面本身
        try:
            page_resp = client.fetch(url=pr_url)
            if page_resp.status_code == 0:
                text_parts = [
                    item.text
                    for item in page_resp.content
                    if item.type == "text" and hasattr(item, "text") and item.text
                ]
                diff_content = "\n".join(text_parts)
        except Exception as e2:
            logger.error(f"Failed to fetch PR page: {e2}")
            diff_content = f"无法拉取 PR 内容: {pr_url}"

    code_content = diff_content

    # 2. 如果 diff_content 为空，尝试拉取 PR 页面作为补充
    if not diff_content.strip() and diff_url != pr_url:
        try:
            page_resp = client.fetch(url=pr_url)
            if page_resp.status_code == 0:
                text_parts = [
                    item.text
                    for item in page_resp.content
                    if item.type == "text" and hasattr(item, "text") and item.text
                ]
                code_content = "\n".join(text_parts)
        except Exception as e:
            logger.error(f"Failed to fetch PR page as fallback: {e}")

    # 3. 如果仍然没有文件列表，尝试从 content 中提取文件名
    if not file_list and code_content:
        file_pattern = r"(?:File|file|path):\s*(\S+\.\w+)"
        found_files = re.findall(file_pattern, code_content)
        if found_files:
            file_list = sorted(set(found_files))

    return FetchCodeOutput(
        code_content=code_content[:50000] if len(code_content) > 50000 else code_content,
        file_list=file_list[:200] if len(file_list) > 200 else file_list,
        diff_content=diff_content[:50000] if len(diff_content) > 50000 else diff_content,
    )