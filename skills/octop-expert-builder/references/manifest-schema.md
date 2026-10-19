# Octop `manifest.json` 字段说明

基线：Octop `1.0.2b9`。解析器比较宽容：未知字段会被忽略，格式错误的值通常
会回退到默认值，缺少 `manifest.json` 的目录只会从专家目录中消失。但“不会
报错”不等于“可以随便写”，面向用户的专家应当保持结构完整、双语自然。

## 最小可用示例

```json
{
  "id": "weekly-report-coach",
  "label": {
    "zh": "周报教练",
    "en": "Weekly Report Coach"
  },
  "description": {
    "zh": "把零散工作记录整理成结构清晰、可交付的周报。",
    "en": "Turns scattered work notes into a structured, deliverable weekly report."
  },
  "welcome_message": {
    "zh": "把本周的进展和问题发给我，我来整理成周报",
    "en": "Send me this week's progress and blockers, and I'll draft the report"
  },
  "prompt_files": ["SOUL.md", "AGENTS.md", "BOOTSTRAP.md"]
}
```

## 顶层字段

| 字段 | 类型 | 是否必需 | Octop 的行为 |
|---|---|---|---|
| `id` | string | 本 Skill 要求必需 | `from-expert` 使用的 catalog key。省略时用目录名。建议与目录名完全一致。 |
| `label` | `{zh,en}` | 必需 | 专家卡片标题，也是创建 Agent 时的默认名称。解析器也接受普通字符串，但会失去双语信息。 |
| `description` | `{zh,en}` | 必需 | 专家卡片和详情页描述。 |
| `welcome_message` | `{zh,en}` | 建议 | 空聊天页显示在 Agent 名称旁的一行欢迎语。要短，不要重复专家名，也不要写“我是……”。 |
| `icon_name` | string | 可选 | 控制台图标 key。未知值会回退到通用图标。 |
| `icon_url` | string | 可选 | 头像 URL。支持外链和已知的 `/experts/avatars/<id>.svg`。 |
| `color` | string | 可选 | 专家卡片强调色。建议使用 6 位 hex。 |
| `prompt_files` | string[] | 建议 | 创建专家抽屉中预览的根目录 markdown 文件名。只影响预览。 |
| `quick_prompts` | object[] | 建议 | 空聊天页的快捷卡片，详见下文。 |
| `task_examples` | `{zh:[],en:[]}` 或 `[]` | 建议 | 「自动化 / 定时任务」空状态和专家市场详情里的任务示例，详见下文。 |
| `source` / `skillhub` | object | 可选 | 用于选择场景默认头像的 scene 元数据。普通自定义专家不需要。 |

`model`、`tools`、`mcp_servers`、`permissions`、`cron`、`version`、`author`、
`homepage` 等字段**不会被专家 catalog 读取**。写进去没有运行时效果。

## 本地化值

规范形式：

```json
{ "zh": "中文", "en": "English" }
```

解析器也接受普通字符串，并在两种语言中复用。但正式专家不要依赖这种行为：
控制台和内置生成器都按双语对象处理，缺失英文会对英文用户可见。

## `quick_prompts`

每一项是一张空聊天页快捷卡片：

```json
{
  "title":       { "zh": "整理本周进展", "en": "Organize this week" },
  "description": { "zh": "把零散记录整理成周报", "en": "Turn notes into a report" },
  "prompt": {
    "zh": "请作为「周报教练」，帮我整理本周周报。\n我的工作记录是：\n",
    "en": "As the Weekly Report Coach, draft my weekly report.\nMy work notes are:\n"
  },
  "color": "#e8f4ff",
  "icon_name": "file-text"
}
```

规则：

- 3–6 张比较实用；内置生成器通常生成 6 张。
- `prompt` 是启动模板，不是完整 SOP。保持短小；需要用户上下文时，以输入
  提示行结尾。
- `title.zh` 要能放进卡片，约 8–16 个中文字符。
- 每张卡片用不同的浅色。优先使用 `#e8f4ff`、`#dcfce7`、`#fef3c7`、
  `#fce7f3`、`#f1f5f9`、`#eef2ff`、`#fdf4e7`。
- 优先使用下面 dashboard 真实存在的 `icon_name`；未知值会渲染成回退图标。

已知 dashboard 图标 key：

```text
sparkles globe book-open user users rocket fingerprint file-text video palette
trending-up pen-tool candlestick-chart home baby message-square cpu server wrench
heart mail zap terminal list-todo presentation activity hard-drive bar-chart-3
network shield-check refresh-cw utensils bell coffee shopping-bag cloudy cloud
cloud-cog laptop monitor wifi radio-tower satellite map-pin
```

## `task_examples`

规范形式：

```json
{
  "zh": ["每天「09:00」整理昨日进展，任务创建后立即启用"],
  "en": ["Every day at 09:00, summarize yesterday's progress — enable immediately"]
}
```

也接受普通字符串数组，两种语言共用同一组内容。

行为：

- 它只是**展示元数据**，不是 cron 定义。它出现在「自动化 / 定时任务」页
  空状态和专家市场详情抽屉里。
- 点击卡片会跳到 Chat 并预填输入，不会创建定时任务。
- 只用 3 或 6 条。UI 对 1–3 条原样展示，4–5 条截断为前 3 条，超过 6 条
  截到 6 条；`zh` 和 `en` 应保持相同数量。
- 每条都要有具体时间计划（`每天「09:00」`、`每周一「10:00」`、
  `every weekday at 18:00`），并且是该专家领域的重复性任务。
- 显式空数组可以隐藏推荐卡片，但正式专家通常应提供示例。

## `prompt_files`

只有根目录 markdown 文件名会参与创建专家抽屉的预览；`skills/**` 和
`agents/**` 会从目录清单中自动加入预览。

```json
"prompt_files": ["SOUL.md", "AGENTS.md", "BOOTSTRAP.md"]
```

- 列出的文件不存在时会被跳过，不会导致启动失败。
- 运行时实际加载的记忆文件是 `AGENTS.md`、`MEMORY.md`、`USER.md` 和
  `SOUL.md`；`prompt_files` 不改变这一点。
- 不要列不存在的文件。

## 文件放置与工作区映射

| 专家目录 | Agent 工作区 |
|---|---|
| `manifest.json` | `.octop/manifest.json` |
| `AGENTS.md`、`SOUL.md`、`BOOTSTRAP.md` | 工作区根目录 |
| `MEMORY.md`、`USER.md` | 工作区根目录（通常由用户维护） |
| `skills/<slug>/SKILL.md` | `.octop/skills/<slug>/SKILL.md` |
| `agents/<name>.md` | `.octop/agents/<name>.md` |
| `scripts/...`、`references/...` | 工作区中的同一相对路径 |

专家目录下的所有文件都会被种入，只有根目录的 `manifest.json` 会被复制到
`.octop/manifest.json`。

## manifest 不能做什么

- 不能选择模型或 Provider。模型要单独配置全局默认值或 Agent 配置。
- 不能声明工具、MCP Server、连接器或权限。
- 不能创建、启用或调度 cron 任务。
- 不能让缺失的 `SKILL.md` 或 `AGENTS.md` 自动出现。
- 不能强制执行行为。行为约束写在 `AGENTS.md`，真正的强制限制要放在运行时
  的 guard 里。

