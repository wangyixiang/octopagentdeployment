# 从 AGENTS.md / SKILL.md 推断 manifest 元数据

目标：用用户已经提供的内容生成 Octop 展示和发现所需的 metadata，而不是另写
一个与源文件无关的专家介绍。

## 推断原则

- 先读 `AGENTS.md` 的角色、流程、边界，再读每个 `SKILL.md` 的具体工作流。
- 所有字段都要能从源文件或用户明确说明中找到依据。
- `.zh` 和 `.en` 要表达同一件事，但分别用地道语言写作，不要逐字直译。
- 不要声称源文件没有提到的工具、数据源、权限或交付物。
- 不确定时用更保守、更具体的表述，不要用“全能助手”这类空话。

## `id`

优先级：

1. 用户明确给出的 ID；
2. 英文名称转成小写 slug；
3. `SKILL.md` frontmatter 的 `name` 转成 slug。

规则：小写 ASCII，`a-z0-9-`，以字母或数字开头；必须与输出目录名一致。

## `label`

从 `AGENTS.md` 标题、`SKILL.md` 标题或用户说明中提炼专家角色。

- 中文：自然角色名，通常以“专家 / 教练 / 助手”结尾，但不要机械套后缀。
- 英文：自然的 Expert/Coach/Assistant 名称。
- 如果源文件只有中文，翻译成自然英文；只有英文，翻译成自然中文。

示例：

```json
{
  "zh": "周报教练",
  "en": "Weekly Report Coach"
}
```

## `description`

用 1–2 句话说明：

1. 专家帮助谁；
2. 把什么输入变成什么交付物；
3. 最重要的方法或边界。

不要重复 `label`，不要写“这是一个非常专业的专家”。

## `welcome_message`

一句能力摘要，显示在空聊天页 Agent 名称旁：

- 中文约 12–36 字；
- 英文一行，约 80 字符以内；
- 不写“我是……”，不重复专家名，不引导用户点卡片；
- 不截断成省略号，不留“再到……”这类悬空连接。

## `quick_prompts`

从 `SKILL.md` 的主要工作流和 `AGENTS.md` 的阶段中提取 3–6 个入口。

每个卡片：

```json
{
  "title": { "zh": "...", "en": "..." },
  "description": { "zh": "...", "en": "..." },
  "prompt": { "zh": "...", "en": "..." },
  "color": "#e8f4ff",
  "icon_name": "file-text"
}
```

规则：

- 标题短，能放进卡片；
- 描述一行，说明产出；
- `prompt` 是一个启动模板，不是完整 SOP；需要用户上下文时以输入提示结尾；
- 每张卡片对应一个真实工作流，不要生成通用“总结 / 翻译 / 头脑风暴”卡片，
  除非源文件确实包含这些能力；
- 优先覆盖“获取输入 → 分析/处理 → 交付/检查”三类动作。

## `task_examples`

这些是「自动化 / 定时任务」空状态的推荐卡片，不是 cron 定义。

- 严格 3 或 6 条；4–5 条会被 UI 截断为前 3 条。
- 每条必须包含具体时间计划，例如 `每天「09:00」`、`每周一「10:00」`、
  `every weekday at 18:00`。
- 每条必须是该专家领域的重复性任务，不要写一次性部署请求。
- `zh` 和 `en` 数量一致、语义一致。
- 优先覆盖：日常巡检、每周复盘、每月总结、交付物推送。

## `icon_name` 与 `color`

从 dashboard 支持的图标 key 中选择一个与领域匹配的值，例如：

```text
terminal server wrench cpu network shield-check file-text list-todo
trending-up presentation activity hard-drive globe mail sparkles
```

颜色使用浅色 6 位 hex，例如 `#e8f4ff`、`#dcfce7`、`#fef3c7`、
`#fce7f3`、`#f1f5f9`。

## `prompt_files`

通常写：

```json
["SOUL.md", "AGENTS.md", "BOOTSTRAP.md"]
```

只列真实存在的根目录 markdown。打包脚本在字段缺失时会自动填入实际文件；
如果用户已有值，保留它并检查文件是否存在。

## 生成后的自检

- 每句话是否能在 `AGENTS.md` 或 `SKILL.md` 中找到依据？
- 中文和英文是否表达同一件事？
- quick prompt 是否具体到能直接开始工作？
- task example 是否有时间计划，并且真的是重复性任务？
- 是否把 manifest 当成了模型/工具/权限/cron 配置？如果是，删掉这些字段。

