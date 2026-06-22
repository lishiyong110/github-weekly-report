# GH-Weekly 项目规格说明书

> GitHub 周报工具 —— 每周总结你在 GitHub 上贡献过的项目的进展。

---

## 一、产品概述

### 1.1 定位

`gh-weekly` 是一个命令行工具，面向 GitHub 贡献者，自动生成一份结构化的 Markdown 周报，涵盖用户提过 PR 的所有仓库在过去 7 天内的进展，并支持 AI 摘要提炼。

### 1.2 核心价值

- **省时**：不再需要逐个打开仓库查看动态
- **聚焦**：优先展示你关心的信息（你的 PR 状态 > 仓库动态 > AI 摘要）
- **可集成**：CLI 输出 + 文件落盘，Agent / CI / 上层调度系统可无缝对接

### 1.3 设计原则

| 原则 | 说明 |
|------|------|
| CLI 优先 | 核心能力通过命令行提供，stdout + 文件输出，Unix 管道友好 |
| 容错优先 | 单个仓库失败不影响整体，末尾附异常清单 |
| 灵活集成 | 三层认证、OpenAI 兼容 LLM、标准 PyPI 包分发 |
| 简单克制 | 不内置调度器，不常驻后台，工具只做一件事 |

---

## 二、功能需求

### 2.1 报告生成

运行 `gh-weekly`（或 `gh-weekly generate`）后：

1. **确定时间窗口**：默认最近 7 天（从当前时间往前推 7×24 小时），可通过 `--since` / `--until` 覆盖
2. **获取仓库清单**：从配置文件读取"我贡献过的仓库"列表
3. **拉取数据**：通过 GitHub GraphQL API 查询每个仓库在过去 7 天内的活动
4. **生成报告**：按优先级组织内容 → 调用 AI 生成摘要 → 输出 Markdown
5. **输出**：
   - stdout 打印完整报告
   - 同时写入当前目录 `gh-weekly-YYYY-MM-DD.md`

### 2.2 报告内容结构（优先级从高到低）

```
# GitHub 周报 2026-06-15 ~ 2026-06-22
---
##  我的 PR 进展
  - 每个你提的 PR：状态（merged/open/closed）、review 情况、评论数、链接
---
##  仓库动态
  按仓库分组：
    - 新合入的 PR（带作者、描述、链接）
    - 新开的 Issue（带标签、链接）
    - 新 Release（带版本号、链接）
    - 活跃 Discussion
---
##  AI 本周摘要
  对以上数据的归纳提炼：
    - 本周亮点
    - 需要你关注的事项
    - 整体趋势
---
## ️ 异常清单（如有）
  列出跳过的仓库及失败原因
```

### 2.3 报告详细程度

通过 `--detail` 参数控制：

| 级别 | 说明 |
|------|------|
| `simple` | 只包含"我的 PR 进展"，仓库动态仅显示合入 PR 数量 |
| `standard` | "我的 PR 进展" + "仓库动态"（含分类明细），无 AI 摘要 |
| `detailed`（默认） | 完整版：PR + 动态 + AI 摘要 |

### 2.4 仓库清单管理

通过 `gh-weekly config` 子命令管理：

```bash
gh-weekly config list              # 列出所有仓库
gh-weekly config add owner/repo    # 添加仓库
gh-weekly config remove owner/repo # 移除仓库
gh-weekly config discover          # 扫描你提过 PR 的所有仓库，自动加入清单
```

- 首次运行前建议执行 `discover` 建立初始清单
- 后续手动 `add` / `remove` 维护增量

### 2.5 配置管理

```bash
gh-weekly config set llm.base_url https://api.openai.com/v1
gh-weekly config set llm.api_key sk-xxx
gh-weekly config set llm.model gpt-4o
gh-weekly config set github.token ghp_xxx    # 可选，优先读环境变量
gh-weekly config show                        # 查看当前配置
```

---

## 三、技术架构

### 3.1 技术栈

| 组件 | 选型 | 原因 |
|------|------|------|
| 语言 | Python 3.11+ | 用户熟悉，生态成熟 |
| GitHub API | GraphQL (GitHub API v4) | 一次请求跨实体查询，减少请求数 |
| HTTP 客户端 | `httpx` | 异步支持、连接池、标准 |
| CLI 框架 | `click` | 成熟稳定，声明式 |
| 配置管理 | YAML + `pydantic` | 类型安全，校验友好 |
| 包管理 | `pyproject.toml` + `hatchling`/`poetry` | PyPI 标准 |
| 模板渲染 | `jinja2` | 报告 Markdown 生成 |
| AI 调用 | 直接 HTTP（OpenAI 兼容接口） | 灵活性最高，无 SDK 依赖 |

### 3.2 架构图

```
gh-weekly
├── cli/                  # CLI 入口 + 子命令
│   ├── main.py           # 主命令入口
│   └── config_cmd.py     # config 子命令
├── core/                 # 核心业务逻辑
│   ├── report.py         # 报告生成编排
│   ├── github_client.py  # GraphQL 查询封装
│   ├── repo_list.py      # 仓库清单管理
│   └── time_window.py    # 时间窗口计算
├── ai/                   # AI 摘要模块
│   ├── summarizer.py     # LLM 调用封装
│   └── prompt.py         # Prompt 模板
├── output/               # 输出模块
│   ├── markdown.py       # Markdown 报告渲染（jinja2）
│   └── writer.py         # stdout + 文件写入
├── config/               # 配置模块
│   ├── model.py          # pydantic 配置模型
│   └── manager.py        # 配置读写
└── exceptions.py         # 异常定义
```

### 3.3 认证三层优先级

```
1. 环境变量 GITHUB_TOKEN
2. GitHub CLI 配置 (~/.config/gh/hosts.yml)
3. 自定义配置 (~/.config/gh-weekly/config.yml 中的 github.token)
```

### 3.4 GraphQL 查询设计

核心是一次组合查询而非多次 REST 调用：

```graphql
query($repos: [String!], $since: DateTime!, $until: DateTime!) {
  viewer {
    # 我最近的 PR
    pullRequests(first: 50, orderBy: {field: UPDATED_AT, direction: DESC}) {
      nodes {
        title state url repository { nameWithOwner }
        reviews(last: 5) { nodes { state author { login } } }
        comments { totalCount }
        updatedAt
      }
    }
  }
  # 每个仓库的动态（通过别名拆分）
  repo0: repository(owner: "x", name: "y") {
    ...RepoActivity
  }
  repo1: repository(owner: "a", name: "b") {
    ...RepoActivity
  }
}

fragment RepoActivity on Repository {
  mergedPRs: pullRequests(first: 20, states: MERGED, orderBy: {...}) { nodes { ... } }
  newIssues: issues(first: 20, states: OPEN, filterBy: {since: $since}) { nodes { ... } }
  releases(first: 10, orderBy: {field: CREATED_AT, direction: DESC}) { nodes { ... } }
}
```

---

## 四、配置文件设计

### 4.1 路径

```
~/.config/gh-weekly/config.yml
```

### 4.2 Schema

```yaml
# ~/.config/gh-weekly/config.yml
version: 1

# GitHub 认证（可选，优先使用环境变量）
github:
  token: ghp_xxx          # 可选

# LLM 配置（OpenAI 兼容接口）
llm:
  base_url: https://api.openai.com/v1
  api_key: sk-xxx
  model: gpt-4o
  max_tokens: 2048
  temperature: 0.7

# 我贡献过的仓库列表
repos:
  - owner/python
  - owner/another-repo

# 报告偏好
report:
  detail: detailed         # simple | standard | detailed
  output_dir: .            # 默认当前目录
```

---

## 五、CLI 接口设计

### 5.1 命令总览

```
gh-weekly [OPTIONS] COMMAND [ARGS]

Commands:
  generate    生成周报（默认命令）
  config      管理配置

Options:
  --help      Show help
  --version   Show version
```

### 5.2 `generate` 命令

```
gh-weekly generate [OPTIONS]

Options:
  --since TEXT          起始日期 (YYYY-MM-DD)，默认 7 天前
  --until TEXT          结束日期 (YYYY-MM-DD)，默认今天
  --detail [simple|standard|detailed]   报告粒度，默认 detailed
  -o, --output PATH     输出文件路径（覆盖默认的 gh-weekly-YYYY-MM-DD.md）
  --no-ai               跳过 AI 摘要
  --strict              遇到任何错误立即退出（默认容错模式）
  --help                Show help
```

### 5.3 `config` 子命令

```
gh-weekly config show                       查看完整配置
gh-weekly config list                       列出仓库清单
gh-weekly config add <owner/repo>           添加仓库
gh-weekly config remove <owner/repo>        移除仓库
gh-weekly config discover                   扫描所有你提过 PR 的仓库并加入清单
gh-weekly config set <key> <value>          设置配置项
gh-weekly config unset <key>                删除配置项
```

---

## 六、AI 摘要设计

### 6.1 集成方式

调用 OpenAI 兼容 Chat Completions API：

```
POST {base_url}/chat/completions
Authorization: Bearer {api_key}
Content-Type: application/json

{
  "model": "{model}",
  "messages": [
    {"role": "system", "content": "你是 GitHub 项目进展分析师..."},
    {"role": "user", "content": "{结构化数据 + 摘要要求}"}
  ],
  "max_tokens": 2048,
  "temperature": 0.7
}
```

### 6.2 摘要要求

- 本周亮点（2-3 条最有价值的进展）
- 需要你关注的事项（如你的 PR 需要修改、重要 issue 需要参与讨论）
- 整体趋势（项目活跃度上升/下降/正常）

### 6.3 开关

- `--no-ai`：完全跳过 LLM 调用
- `--detail simple|standard`：跳过 AI 摘要
- LLM 调用失败时：降级输出不含摘要的报告，并在异常清单中注明

---

## 七、异常处理策略

### 7.1 默认模式（容错）

| 场景 | 处理方式 |
|------|----------|
| Token 过期 / Rate limit | 输出错误信息，终止全部（认证级错误无法继续） |
| 某仓库无权限 | 跳过该仓库，异常清单注明 |
| 某仓库无活动 | 报告中显示"本周无新动态" |
| GraphQL 部分查询失败 | 跳过失败部分，尽量保留已获取的数据 |
| AI 调用失败 | 降级为 standard 模式报告，异常清单注明 |
| 网络超时 | 重试 1 次，仍失败则跳过对应仓库 |

### 7.2 严格模式（`--strict`）

任何非预期情况立即退出，退出码非 0，stderr 输出错误信息。

---

## 八、数据流

```
用户执行 gh-weekly
       │
       ▼
┌─────────────────┐
│ 1. 读取配置      │  ~/.config/gh-weekly/config.yml
│    + 环境变量    │  GITHUB_TOKEN
└────────┬────────┘
         ▼
┌─────────────────┐
│ 2. 计算时间窗口  │  now - 7d → now
└────────┬────────┘
         ▼
┌─────────────────┐
│ 3. 构造 GraphQL  │  用户 PR + 所有仓库动态
│    批量查询      │
└────────┬────────┘
         ▼
┌─────────────────┐
│ 4. 执行查询      │  HTTP POST GitHub GraphQL
│    (单次请求)    │
└────────┬────────┘
         ▼
┌─────────────────┐
│ 5. 解析 + 过滤   │  只保留 within 时间窗口的数据
└────────┬────────┘
         ▼
┌─────────────────┐
│ 6. 渲染报告      │  jinja2 → Markdown
│    (standard)    │
└────────┬────────┘
         ▼ (仅 detailed)
┌─────────────────┐
│ 7. AI 摘要       │  OpenAI 兼容 API
└────────┬────────┘
         ▼
┌─────────────────┐
│ 8. 输出          │  stdout 打印 + 文件落盘
└─────────────────┘
```

---

## 九、项目结构

```
gh-weekly-report/
├── pyproject.toml
├── README.md
├── SPEC.md                    # 本文件
├── LICENSE
├── src/
│   └── gh_weekly/
│       ├── __init__.py
│       ├── __main__.py        # python -m gh_weekly
│       ├── cli/
│       │   ├── __init__.py
│       │   ├── main.py        # 主入口
│       │   └── config_cmd.py  # config 子命令
│       ├── core/
│       │   ├── __init__.py
│       │   ├── report.py      # 报告生成编排
│       │   ├── github_client.py
│       │   ├── repo_list.py
│       │   └── time_window.py
│       ├── ai/
│       │   ├── __init__.py
│       │   ├── summarizer.py
│       │   └── prompt.py
│       ├── output/
│       │   ├── __init__.py
│       │   ├── markdown.py
│       │   └── writer.py
│       ├── config/
│       │   ├── __init__.py
│       │   ├── model.py       # pydantic models
│       │   └── manager.py
│       └── exceptions.py
└── tests/
    ├── __init__.py
    ├── test_config.py
    ├── test_github_client.py
    ├── test_report.py
    └── test_summarizer.py
```

---

## 十、开发计划

### Phase 1：核心骨架

- [ ] 项目初始化（pyproject.toml、包结构）
- [ ] 配置模块（pydantic model + YAML 读写 + 环境变量读取）
- [ ] CLI 基础框架（click 入口 + config 子命令）
- [ ] 仓库发现功能（GraphQL 查用户所有 PR → 提取唯一 repo）

### Phase 2：数据获取

- [ ] GitHub GraphQL 客户端（认证、查询封装、分页）
- [ ] 时间窗口逻辑
- [ ] 核心查询构建（用户 PR + 多仓库动态）

### Phase 3：报告生成

- [ ] Markdown 模板（jinja2）
- [ ] 输出模块（stdout + 文件写入）
- [ ] 三种 detail 级别实现

### Phase 4：AI 摘要

- [ ] OpenAI 兼容接口客户端
- [ ] Prompt 模板设计
- [ ] 摘要结果注入报告

### Phase 5：异常处理

- [ ] 容错模式实现
- [ ] 严格模式实现
- [ ] 异常清单生成

### Phase 6：发布

- [ ] 单元测试 + 集成测试
- [ ] README 文档
- [ ] PyPI 发布配置
- [ ] GitHub Action 示例（可选）

---

## 十一、版本定义

- **v0.1.0** — Phase 1+2：能拉配置、发现仓库、查 GraphQL
- **v0.2.0** — Phase 3：生成 standard 报告
- **v0.3.0** — Phase 4：AI 摘要
- **v0.4.0** — Phase 5+6：异常处理完善 + 发布
- **v1.0.0** — 经过自用验证后的正式版

---

> **最后更新**：2026-06-22
> **状态**：待评审
