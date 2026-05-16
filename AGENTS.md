## 项目概述
- **名称**: 代码审查与质量报告
- **功能**: 对 PR 代码进行 4 路并行审查（代码规范、安全漏洞、性能瓶颈、测试覆盖），根据安全漏洞严重程度自动阻断或评分，生成 PDF 审查报告

### 节点清单
| 节点名 | 文件位置 | 类型 | 功能描述 | 分支逻辑 | 配置文件 |
|-------|---------|------|---------|---------|---------|
| fetch_code | `nodes/fetch_code_node.py` | task | 拉取 PR 代码和 diff 内容 | - | - |
| code_style | `nodes/code_style_node.py` | agent | 代码规范检查（命名/格式/结构） | - | `config/code_style_llm_cfg.json` |
| security_scan | `nodes/security_scan_node.py` | agent | 安全漏洞扫描（OWASP Top 10） | - | `config/security_scan_llm_cfg.json` |
| performance_analysis | `nodes/performance_analysis_node.py` | agent | 性能瓶颈分析（N+1/复杂度/缓存） | - | `config/performance_llm_cfg.json` |
| test_coverage | `nodes/test_coverage_node.py` | agent | 测试覆盖率评估 | - | `config/test_coverage_llm_cfg.json` |
| merge | `graph.py` | task | 4 路并行汇聚节点 | - | - |
| severity_check | `graph.py` | condition | 检查是否有 critical 漏洞 | "阻断"→block_report_gen, "继续评分"→comprehensive_scoring | - |
| block_report_gen | `nodes/block_report_gen_node.py` | task | 生成阻断报告 PDF | - | - |
| comprehensive_scoring | `nodes/comprehensive_scoring_node.py` | agent | 综合评分（加权计算） | - | `config/scoring_llm_cfg.json` |
| report_gen | `nodes/report_gen_node.py` | task | 生成完整审查报告 PDF | - | - |

**类型说明**: task(task节点) / agent(大模型) / condition(条件分支)

## 技能使用
- `fetch_code` 节点使用 Fetch URL 技能拉取 PR 代码
- `code_style`、`security_scan`、`performance_analysis`、`test_coverage`、`comprehensive_scoring` 节点使用大语言模型技能
- `block_report_gen`、`report_gen` 节点使用 Document Generation 技能生成 PDF 报告

## 工作流架构
```
输入: pr_url
  │
  ▼
fetch_code ──┬──→ code_style ──┐
             ├──→ security_scan ─┤
             ├──→ performance ──┤
             └──→ test_coverage ─┤
                                 ▼
                              merge (汇聚)
                                 │
                          severity_check
                            ├── "阻断" → block_report_gen → END
                            └── "继续评分" → comprehensive_scoring → report_gen → END
```

## 成本优化
- 3/5 的 LLM 节点使用 lite 模型（code_style, performance, test_coverage）
- 安全扫描和综合评分使用 pro 模型确保准确性