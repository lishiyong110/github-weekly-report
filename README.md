# gh-weekly

GitHub 周报工具 —— 每周总结你在 GitHub 上贡献过的项目的进展。

> 🚧 开发中，尚未发布。

## 开发环境

```bash
# Python 3.12
brew install python@3.12

# 创建虚拟环境并安装
/opt/homebrew/bin/python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

---

## Phase 1：核心骨架 ✅

**目标**：可安装的包 + 配置管理 + CLI 框架

### 已验证的功能

| 命令 | 说明 | 状态 |
|------|------|------|
| `gh-weekly --version` | 显示版本号 | ✅ |
| `gh-weekly --help` | 显示帮助 | ✅ |
| `gh-weekly config show` | 查看完整配置（敏感字段脱敏） | ✅ |
| `gh-weekly config list` | 列出仓库清单 | ✅ |
| `gh-weekly config add <owner/repo>` | 添加仓库 | ✅ |
| `gh-weekly config remove <owner/repo>` | 移除仓库 | ✅ |
| `gh-weekly config set <key> <value>` | 设置配置项（自动类型转换） | ✅ |
| `gh-weekly config unset <key>` | 删除配置项（恢复默认值） | ✅ |
| `gh-weekly config discover` | 扫描用户提过 PR 的仓库 | ✅ |
| `gh-weekly generate` | 生成周报 | ✅ |

### 支持的配置项

| Key | 类型 | 默认值 | 说明 |
|-----|------|--------|------|
| `github.token` | str | - | GitHub PAT |
| `llm.base_url` | str | `https://api.openai.com/v1` | LLM API 地址 |
| `llm.api_key` | str | - | LLM API Key |
| `llm.model` | str | `gpt-4o` | 模型名称 |
| `llm.max_tokens` | int | `2048` | 最大输出 token（支持逗号分隔，如 `1,048,576`） |
| `llm.temperature` | float | `0.7` | 采样温度 |
| `report.detail` | str | `detailed` | 报告粒度 (simple/standard/detailed) |
| `report.output_dir` | str | `.` | 默认输出目录 |

### 测试命令

```bash
source .venv/bin/activate

# 基本命令
gh-weekly --version
gh-weekly --help
gh-weekly config --help
gh-weekly generate --help

# 配置管理
gh-weekly config show
gh-weekly config set report.detail standard
gh-weekly config set llm.model gpt-4o-mini
gh-weekly config set llm.max_tokens 1,048,576   # 逗号分隔数字
gh-weekly config unset report.detail

# 仓库清单
gh-weekly config list
gh-weekly config add owner/repo
gh-weekly config remove owner/repo
```

---

## Phase 2：数据获取 ✅

**目标**：认证解析 + GraphQL 查询构建 + 异步客户端

### 新增模块

| 文件 | 说明 |
|------|------|
| `core/auth.py` | 三层认证解析（env → gh CLI → config） |
| `core/query_builder.py` | GraphQL 查询构建，>20 仓库自动拆批 |
| `core/github_client.py` | 异步 GraphQL 客户端 + 结构化数据模型 |

### 数据模型

- `PullRequest`：title / number / state / url / repo / author / comments_count / review_states / updated_at
- `Issue`：title / number / url / author / labels / created_at
- `Release`：name / tag / url / published_at
- `Discussion`：title / number / url / author / category / is_answered / created_at
- `RepoActivity`：repo_name / merged_prs / new_issues / releases / discussions
- `ReportData`：user_prs / repos / errors

### 查询策略

- 单次 GraphQL 查询通过别名（`repo0`, `repo1`, ...）批量获取多仓库数据
- 超过 20 个仓库自动拆分为多批次，按顺序执行
- `viewer { pullRequests }` 仅在第一批次出现（避免重复）

### 认证优先级

1. 环境变量 `GITHUB_TOKEN`
2. GitHub CLI 配置 `~/.config/gh/hosts.yml`
3. 自定义配置 `gh-weekly config set github.token <token>`

### 测试命令

```bash
source .venv/bin/activate

# 仓库发现（需要有效 GITHUB_TOKEN）
gh-weekly config discover

# Python 脚本测试数据获取
python3 -c "
import asyncio, httpx
from gh_weekly.config.manager import ConfigManager
from gh_weekly.core.auth import resolve_token
from gh_weekly.core.github_client import GitHubClient
from gh_weekly.core.time_window import TimeWindow

async def main():
    config = await ConfigManager.load()
    auth = await resolve_token(config)
    async with httpx.AsyncClient() as client:
        gh = GitHubClient(client, auth.token)
        window = TimeWindow.last_seven_days()
        vars = window.to_graphql_vars()
        data = await gh.fetch_report_data(
            ['baidu/vLLM-Kunlun'], vars['since'], vars['until']
        )
        print(f'我的 PR: {len(data.user_prs)} 个')
        for name, a in data.repos.items():
            print(f'{name}: PR={len(a.merged_prs)} Issue={len(a.new_issues)} Release={len(a.releases)} Discussion={len(a.discussions)}')

asyncio.run(main())
"
```

---

## Phase 3：报告生成 ✅

**目标**：Jinja2 模板渲染 + stdout 输出 + 文件落盘

### 新增模块

| 文件 | 说明 |
|------|------|
| `output/templates/report.md.j2` | Jinja2 报告模板（4 段结构） |
| `output/markdown.py` | MarkdownRenderer + 自定义 filter（state_emoji, date_short） |
| `output/writer.py` | OutputWriter：终端打印 + 文件写入 |
| `core/report.py` | 主编排器：配置→认证→时间窗口→数据→渲染→输出 |

### 报告结构

```
# GitHub 周报 2026-01-01 ~ 2026-06-22
├── 🔵 我的 PR 进展
├── 📊 仓库动态（按仓库分组）
│   ├── 🔀 新合入的 PR / 🐛 新 Issue / 🏷️ Release / 💬 Discussion
│   └── simple 模式仅显示数量汇总
├── 🤖 AI 本周摘要（仅 detailed 模式）
└── ⚠️ 异常清单
```

### 自定义 Jinja2 过滤器

| Filter | 说明 | 示例 |
|--------|------|------|
| `state_emoji` | PR 状态 → emoji | `MERGED→✅ OPEN→🟡 CLOSED→❌` |
| `date_short` | ISO 8601 → YYYY-MM-DD | `2026-06-15T12:00:00Z` → `2026-06-15` |

### 测试命令

```bash
source .venv/bin/activate

# standard 模式（无 AI）
gh-weekly generate --detail standard --no-ai --since 2026-01-01 --until 2026-06-22

# simple 模式（仅汇总）
gh-weekly generate --detail simple --no-ai --since 2026-01-01 --until 2026-06-22

# 最近 7 天（默认）
gh-weekly generate --detail standard --no-ai

# 指定输出文件
gh-weekly generate --detail standard --no-ai -o my-report.md
```

---

## Phase 4：AI 摘要 ✅

**目标**：OpenAI 兼容 Chat Completions API 集成

### 新增模块

| 文件 | 说明 |
|------|------|
| `ai/prompt.py` | System/User prompt 构建，数据压缩为 LLM 友好格式 |
| `ai/summarizer.py` | AISummarizer：POST `/v1/chat/completions` + 429/超时自动重试 |

### 摘要结构

- 本周亮点（2-3 条有价值进展）
- 需要你关注的事项
- 整体趋势

### LLM 配置

```bash
# 配置 LLM
gh-weekly config set llm.base_url https://oneapi-comate.baidu-int.com
gh-weekly config set llm.api_key <your-key>
gh-weekly config set llm.model DeepSeek-V4-Pro
```

> **注意**：API 路径为 `{base_url}/v1/chat/completions`（OpenAI 兼容格式）。

### 重试策略

| 场景 | 策略 |
|------|------|
| HTTP 429 | 等待 `Retry-After`，重试 1 次 |
| 超时 / 连接失败 | 自动重试 1 次 |
| 2 次均失败 | 容错模式下降级输出不含摘要的报告；严格模式退出 |

### 测试命令

```bash
source .venv/bin/activate

# detailed 模式（含 AI 摘要）
gh-weekly generate --detail detailed --since 2026-01-01 --until 2026-06-22

# 跳过 AI 摘要
gh-weekly generate --detail detailed --no-ai
```

---

## Phase 5：异常处理 ✅

**目标**：容错模式 + 严格模式 + 异常清单

### 容错模式（默认）

| 场景 | 处理方式 |
|------|----------|
| Token 过期 / Rate limit | 终止全部（认证级错误无法继续） |
| 某仓库无权限 | 跳过该仓库，异常清单注明 |
| GraphQL 部分失败 | 整批失败为批次内每个仓库记录错误，继续 |
| 网络超时 / 连接失败 | 重试 1 次，仍失败则跳过对应仓库 |
| AI 调用失败 | 降级输出不含摘要的报告，异常清单注明 |

### 严格模式（`--strict`）

任何非预期情况立即退出，退出码非 0，stderr 输出错误信息。

### 异常清单格式

```markdown
## ⚠️ 异常清单

- `owner/repo`: 仓库 owner/repo 无权限访问
- AI 摘要失败: LLM API 返回 500
```

### 测试命令

```bash
source .venv/bin/activate

# 容错模式（默认）
gh-weekly generate

# 严格模式
gh-weekly generate --strict
```

---

## Phase 6：测试与发布 ✅

**目标**：测试覆盖 + LICENSE

### 测试覆盖

| 模块 | 测试数 | 覆盖内容 |
|------|--------|----------|
| `test_config.py` | 13 | AppConfig 默认值/部分覆盖、ConfigManager CRUD、数值类型转换（逗号/下划线） |
| `test_auth.py` | 4 | 三层认证优先级、空 token 抛出 |
| `test_time_window.py` | 6 | 默认 7 天窗口、解析、GraphQL 变量、范围校验 |
| `test_query_builder.py` | 6 | 空仓库、单批次、多批次拆分、viewer 仅第一批、fragment 完整性 |
| `test_markdown.py` | 5 | emoji filter、日期 filter、渲染含数据/含错误/含 AI 摘要 |
| `test_summarizer.py` | 6 | prompt 构建、空数据、429 重试、LLM 调用失败 |
| **总计** | **40** | 全部通过 |

### 运行测试

```bash
source .venv/bin/activate
python3 -m pytest tests/ -v
```

### 项目结构总览

```
gh-weekly-report/
├── pyproject.toml
├── README.md
├── LICENSE
├── SPEC.md
├── src/gh_weekly/
│   ├── __init__.py / __main__.py
│   ├── exceptions.py
│   ├── config/
│   │   ├── model.py          # pydantic 配置模型
│   │   └── manager.py        # YAML 读写（asyncio.to_thread）
│   ├── cli/
│   │   ├── main.py           # Click 入口 + generate 命令
│   │   └── config_cmd.py     # config 子命令组
│   ├── core/
│   │   ├── auth.py           # 3 层认证解析
│   │   ├── time_window.py    # 时间窗口计算
│   │   ├── query_builder.py  # GraphQL 查询构建 + 批量拆分
│   │   ├── github_client.py  # 异步 GraphQL 客户端 + 数据模型
│   │   ├── repo_list.py      # 仓库发现
│   │   └── report.py         # 主编排器
│   ├── ai/
│   │   ├── prompt.py         # LLM prompt 模板
│   │   └── summarizer.py     # OpenAI 兼容 API 调用 + 重试
│   └── output/
│       ├── templates/report.md.j2
│       ├── markdown.py       # Jinja2 渲染
│       └── writer.py         # stdout + 文件输出
└── tests/
    ├── conftest.py
    ├── test_config.py
    ├── test_auth.py
    ├── test_time_window.py
    ├── test_query_builder.py
    ├── test_markdown.py
    └── test_summarizer.py
```
