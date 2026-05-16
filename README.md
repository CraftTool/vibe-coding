# 🔍 代码审查与质量报告工作流

基于 LangGraph 构建的自动化代码审查系统，支持对 GitHub/GitLab PR 进行 **4 路并行分析**，根据安全漏洞严重程度自动阻断或评分，并生成 **PDF 审查报告**。

---

## 架构总览

```
输入: pr_url
  │
  ▼
fetch_code ──┬──→ code_style ──┐
             ├──→ security_scan ─┤
             ├──→ performance ──┤
             └──→ test_coverage ─┤
                                 ▼
                              merge (4路汇聚)
                                 │
                          severity_check (条件分支)
                            ├── "阻断" → block_report_gen → END
                            └── "继续评分" → comprehensive_scoring → report_gen → END
```

---

## 功能特性

| 特性 | 说明 |
|------|------|
| 🚀 **4 路并行** | 代码规范、安全漏洞、性能瓶颈、测试覆盖同时审查 |
| 🚫 **条件阻断** | 发现 Critical 级别安全漏洞时自动阻断 PR |
| 📊 **综合评分** | 加权计算 4 维度评分，给出质量等级和审查结论 |
| 📄 **PDF 报告** | 自动生成结构化审查报告并上传至对象存储 |
| 💰 **成本优化** | 3/5 的 LLM 节点使用 lite 模型，安全扫描和评分用 pro 模型 |
| 🔌 **CI/CD 友好** | 输出结构化 JSON，可直接集成到 GitHub Actions/GitLab CI |

---

## 节点清单

| 节点 | 类型 | 模型 | 功能 |
|------|------|------|------|
| `fetch_code` | Task | - | 拉取 PR diff + 文件列表 |
| `code_style` | Agent | doubao-seed-2-0-lite-260215 | 代码规范检查（命名/格式/结构） |
| `security_scan` | Agent | doubao-seed-2-0-pro-260215 | 安全漏洞扫描（OWASP Top 10） |
| `performance_analysis` | Agent | doubao-seed-2-0-lite-260215 | 性能瓶颈分析（N+1/复杂度/缓存） |
| `test_coverage` | Agent | doubao-seed-2-0-lite-260215 | 测试覆盖率评估 |
| `merge` | Task | - | 4 路并行汇聚节点 |
| `severity_check` | Condition | - | 检查是否有 critical 漏洞 |
| `block_report_gen` | Task | - | 生成阻断报告 PDF |
| `comprehensive_scoring` | Agent | doubao-seed-2-0-pro-260215 | 综合评分（加权计算） |
| `report_gen` | Task | - | 生成完整审查报告 PDF |

---

## 双路径输出

### 🚫 阻断路径（存在 Critical 漏洞）
```json
{
  "verdict": "REJECT",
  "block_report_url": "https://...block_report.pdf",
  "score": 0,
  "summary": "存在 X 个 Critical 安全漏洞，PR 被阻断"
}
```

### ✅ 正常路径（无 Critical 漏洞）
```json
{
  "verdict": "APPROVE / APPROVE_WITH_CHANGES",
  "score": 72.5,
  "quality_level": "B (需改进)",
  "report_url": "https://...review_report.pdf",
  "summary": "代码整体质量中等...",
  "top_issues": ["🔴 [安全] src/api/auth.py:28 SQL注入漏洞"]
}
```

---

## 质量等级

| 等级 | 评分范围 | 含义 |
|------|---------|------|
| A | ≥ 90 | 优秀，可直接合并 |
| B | 70-89 | 需改进，建议修复后合并 |
| C | 50-69 | 较差，必须修复主要问题 |
| D | < 50 | 不合格，需大幅重构 |

---

## 本地运行

### 运行完整工作流
```bash
bash scripts/local_run.sh -m flow
```

### 运行单个节点
```bash
bash scripts/local_run.sh -m node -n node_name
```

### 启动 HTTP 服务
```bash
bash scripts/http_run.sh -m http -p 5000
```

### Python 直接调用
```python
from graphs.graph import run_review

result = run_review("https://github.com/user/repo/pull/42")
print(result["verdict"])  # APPROVE / REJECT
print(result["score"])    # 0-100
print(result["report_url"])  # PDF 下载链接
```

---

## 项目结构

```
├── config/                          # LLM 配置文件
│   ├── code_style_llm_cfg.json      # 代码规范检查配置
│   ├── security_scan_llm_cfg.json   # 安全漏洞扫描配置
│   ├── performance_llm_cfg.json     # 性能瓶颈分析配置
│   ├── test_coverage_llm_cfg.json   # 测试覆盖率评估配置
│   └── scoring_llm_cfg.json         # 综合评分配置
├── src/
│   ├── graphs/
│   │   ├── state.py                 # 状态定义（全局 + 节点出入参）
│   │   ├── graph.py                 # 主图编排 + 条件分支函数
│   │   └── nodes/                   # 节点实现
│   │       ├── fetch_code_node.py
│   │       ├── code_style_node.py
│   │       ├── security_scan_node.py
│   │       ├── performance_analysis_node.py
│   │       ├── test_coverage_node.py
│   │       ├── block_report_gen_node.py
│   │       ├── comprehensive_scoring_node.py
│   │       └── report_gen_node.py
├── AGENTS.md                        # 项目索引文件
└── README.md                        # 本文件
```

---

## 技能依赖

| 技能 | 使用节点 |
|------|---------|
| Fetch URL | `fetch_code` |
| 大语言模型 | `code_style`, `security_scan`, `performance_analysis`, `test_coverage`, `comprehensive_scoring` |
| Document Generation | `block_report_gen`, `report_gen` |