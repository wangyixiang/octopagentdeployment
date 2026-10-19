---
name: octop-expert-builder
description: 编写、审查、校验并安装 Octop 自定义专家（agent 模板）。当用户要求创建或修改 Octop 专家/Agent、设计 manifest.json 字段、编写 AGENTS.md/SOUL.md/BOOTSTRAP.md、添加 workspace skill，或排查专家无法被发现/启动时使用。
---

# Octop 专家构建器

产出一个完整的专家目录，使 Octop 能通过 `octop agent from-expert` 发现它，
并通过 `octop agent start` 启动。

如果用户**已经提供了** `AGENTS.md` 和 `SKILL.md`，优先使用
`octop-expert-packager`：它专门负责审计用户源文件、保留原文并补齐 Octop
包装层。本 Skill 更适合从零设计专家。

## 目标目录结构

```text
<expert-id>/
├── manifest.json           # 必需：catalog 发现 + 控制台展示元数据
├── AGENTS.md               # 操作规程；作为 Agent 记忆加载
├── SOUL.md                 # 人设；可选
├── BOOTSTRAP.md            # 可选；0 字节表示跳过通用 onboarding
├── .bootstrapped           # 可选；0 字节表示首轮即加载人设/记忆
├── skills/<slug>/SKILL.md  # 具体流程能力；自动发现
└── agents/<name>.md        # 可选：子 Agent 定义
```

`manifest.json` **只是展示元数据**。它不能设置模型、声明工具、授予权限、
安装 MCP Server，也不能创建定时任务。模型和运行时能力属于 Agent/Provider
配置；真正的工作能力来自 `AGENTS.md`、`SOUL.md` 和 skill 目录。

## 工作流程

1. **先定义专家，再写文件。** 明确角色、目标用户、重复性工作流、必需输入、
   交付物、工具需求、硬性边界和“完成”的标准。如果用户只给了一个主题，
   要推导出具体角色和 3–6 个真实任务，不要写成通用助手。
2. **选择 ID。** 使用与目录名一致的小写 ASCII slug，例如
   `weekly-report-coach`。不要随意修改已安装专家的 ID：`from-expert` 以
   manifest 里的 `id` 作为 catalog key。
3. **复制模板。** 从 `assets/expert-template/` 开始，替换所有 `<...>` 占位符。
   保持目录结构简单：根目录 markdown、`skills/`、可选 `agents/`、可选
   `scripts/`，以及 skill 自己的资源目录。
4. **编写 `manifest.json`。** 先读 `references/manifest-schema.md`。
   `label`、`description`、`welcome_message`、`quick_prompts` 和
   `task_examples` 都要有自然的 `zh` + `en`；不要把中文复制到 `.en`。
5. **编写 `AGENTS.md` 和 `SOUL.md`。** 参考
   `references/authoring-patterns.md`。`AGENTS.md` 负责流程和边界，
   `SOUL.md` 负责身份和语气；不要把完整工作流重复写两遍。
6. **每个完整工作流写一个 skill。** 每个
   `skills/<slug>/SKILL.md` 都要有 YAML frontmatter；`name` 必须等于目录名
   `<slug>`，`description` 要写清能力和触发条件。长命令、schema、示例放到
   该 skill 的 `references/` 或 `scripts/`，不要把 `manifest.json` 撑大。
7. **本地校验。** 运行：

   ```bash
   python3 scripts/validate_expert.py <expert-dir>
   ```

   修掉所有 `ERROR`；把 `WARN` 当作需要复核的问题。然后再解析 manifest：

   ```bash
   python3 -m json.tool <expert-dir>/manifest.json >/dev/null
   ```

8. **安装并创建 Agent。** 宿主机安装：

   ```bash
   install_dir="${OCTOP_HOME:-$HOME/.octop}/expert_market/<expert-id>"
   mkdir -p "$install_dir"
   cp -R <expert-dir>/. "$install_dir"/
   octop agent from-expert <expert-id> --name "<显示名>" --user admin
   octop agent start <AGENT_ID> --user admin
   ```

   Docker 安装：把专家复制到容器内的
   `/data/.octop/expert_market/<expert-id>/`，然后用
   `docker exec <container> ...` 执行同样的两条 `octop agent` 命令。

9. **冒烟测试。** 确认 Agent 状态为 `running`，然后检查工作区：
   `AGENTS.md`/`SOUL.md`、`.octop/manifest.json`、
   `.octop/skills/<slug>/SKILL.md`，以及可选的 `.octop/.bootstrapped`。
   打开一次聊天，验证一个 quick prompt 和一个定时任务示例。

## 硬性规则

- **元数据必须双语。** `label`、`description`、`welcome_message`、每个
  quick prompt 字段和 `task_examples` 都要有自然的 `zh` 和 `en`。解析器
  虽然容忍缺失，但英文缺失就是质量缺陷。
- **`task_examples` 只用于展示。** 它出现在「自动化 / 定时任务」空状态和
  专家市场详情抽屉里。点击只会跳到 Chat 并预填文字，不会创建或启用 cron。
- **`task_examples` 只用 3 或 6 条。** 4–5 条会被 UI 截断为前 3 条，超过 6
  条会被截到 6 条。每条都要有具体时间计划，并且是该专家领域的重复性任务。
- **`prompt_files` 只是预览元数据。** 它只能列根目录下真实存在的 `.md`
  文件。列了不存在的文件不会导致启动失败，但预览会失真；实际记忆加载由
  运行时决定，不受这个列表控制。
- **`SOUL.md` 可选。** 缺失不会报错，也不会自动生成；不要在其他文件里引用
  一个不存在的 `SOUL.md`。
- **`BOOTSTRAP.md` 可以不由你提供。** 缺失时，正常工作区初始化会生成内置
  onboarding；0 字节则跳过 onboarding 注入。面向明确用途的专家，建议同时
  提供 0 字节 `BOOTSTRAP.md` 和 0 字节 `.bootstrapped`，让首轮就加载人设和
  记忆。
- **专家里不能有密钥。** 不要把 API Key、密码、Token、私有端点或客户数据
  写进 `manifest.json`、markdown 或脚本。
- **不要虚构能力。** 只写目标 Octop 运行时真实可用的工具、集成和工作流。

## 参考文件

- `references/manifest-schema.md` — 所有支持的字段、类型、回退行为和 UI
  消费位置。
- `references/authoring-patterns.md` — 如何在 `AGENTS.md`、`SOUL.md` 和
  skill 之间分工，以及 bootstrap/memory 模型。
- `assets/expert-template/` — 可直接复制的专家骨架。
- `scripts/validate_expert.py` — 确定性的结构、双语字段、quick prompt、
  task example 和 skill frontmatter 校验。

