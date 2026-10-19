---
name: octop-expert-packager
description: 将用户提供的 AGENTS.md 和 SKILL.md（或 skill 目录）审计、规范化并打包成可供 Octop 安装的专家。用于用户已有专家指令和技能、需要检查内容、补齐 manifest.json 与 skills/ 结构、生成 SOUL/BOOTSTRAP 包装层并交付手动 from-expert 安装与冒烟测试步骤的场景。
---

# Octop 专家打包器

这个 Skill 面向“用户已经有内容”的场景：用户提供 `AGENTS.md` 和一个或多个
`SKILL.md`，你负责审计、补齐 Octop 需要的包装层、生成 `manifest.json`，
最后产出可直接放进 `expert_market/<expert-id>/` 的专家目录。

它不是从零创作专家。需要从空白开始设计角色和流程时，使用
`octop-expert-builder`；本 Skill 的职责是**保留用户原文、检查问题、补齐结构、
通过结构校验并交付手动安装步骤**。

## 输入契约

至少需要：

- 一个 `AGENTS.md`：专家的操作规程。
- 一个或多个 `SKILL.md`：具体工作流；可以是单个文件，也可以是包含
  `SKILL.md`、`references/`、`scripts/` 的 skill 目录。

每个 skill 的 frontmatter 必须有非空 `description`，且 `name` 必须与最终
`skills/<slug>/` 的目录名完全一致。已有 `name` 与目标 slug 不一致是
BLOCKER：停止打包，要求用户改源文件或改 slug，不要自动改名。显式空引号、
非法 slug 也按 BLOCKER 处理；只有完全缺少 `name` 时才自动补目标 slug。

可选输入：

- `SOUL.md`：用户已经写好的身份/语气文件。
- `BOOTSTRAP.md`：首次对话引导。
- 目标 ID、中文/英文名称、图标、颜色、欢迎语等偏好。
- 已经部分打包的专家目录（其中可能已有 `manifest.json`）。

如果缺少 `AGENTS.md` 或 `SKILL.md`，不要凭想象补出一整套工作流。明确指出缺少
什么，并让用户提供；只有在用户明确要求时才代写。

## 输出契约

最终产出一个专家目录：

```text
<expert-id>/
├── manifest.json
├── AGENTS.md
├── SOUL.md                 # 可选
├── BOOTSTRAP.md            # 0 字节表示跳过通用 onboarding
├── .bootstrapped           # 0 字节表示首轮即加载人设/记忆
└── skills/<slug>/SKILL.md
```

同时在专家目录外生成 `<expert-id>.build-report.json`，记录：

- 源文件路径和 SHA-256；
- 最终写入的完整 manifest；
- 你在审计阶段记录的问题（`audit.findings`）；
- 自动补全或修改了哪些内容；
- 产出文件清单；
- 结构校验结果。

## Skill 可发现性（唯一标准）

实例能发现并加载一个 skill，只取决于三件事：

1. 最终目录有直接子目录 `skills/<slug>/SKILL.md`；
2. frontmatter 的 `name` 等于 `<slug>`，`description` 非空；
3. 实例没有在 `skills_disabled` 中禁用该 slug。

`manifest.json` 和 `AGENTS.md` 都不注册 skill。完整链路、`AGENTS.md` 路由
写法、手动验收和排障见 `references/skill-runtime.md`。

可发现不等于一定被采用。模型是否读取 `SKILL.md`，还取决于 `description` 的
匹配度、`AGENTS.md` 的路由，以及用户是否明确点名。

## 工作流程

### 1. 盘点并完整读取源文件

不要只看文件名。完整读取 `AGENTS.md`、所有 `SKILL.md`，以及它们引用的
`references/`、`scripts/`、模板文件。记录：

- 专家角色、目标用户、核心交付物；
- 主要工作流和触发条件；
- 必需输入、工具、数据源；
- 输出格式、验收标准、失败处理；
- 文件之间的引用路径；
- 明显的冲突、缺口和风险。

### 2. 按审计清单检查

阅读 `references/intake-audit.md`，逐项检查 `AGENTS.md` 和每个 `SKILL.md`。
把问题分成：

| 级别 | 含义 | 处理方式 |
|---|---|---|
| BLOCKER | 缺少源文件、skill 无法被发现、包含密钥、指令互相矛盾 | 先解决，未解决不得打包 |
| MAJOR | 没有触发条件、没有输出契约、没有验证步骤、引用不存在的文件 | 在副本中修正，并记录变更 |
| MINOR | 表述重复、长度、图标/颜色、双语措辞 | 建议改进，不阻塞打包 |

不要为了“看起来完整”而编造用户没有提供的能力、工具或数据源。

### 3. 决定修改边界

默认只做包装层修改：

- 把 `SKILL.md` 放进 `skills/<slug>/SKILL.md`；
- 只为缺失的 frontmatter 字段补 `name` 和 `description`；
- 已有 `name` 与目标 `<slug>` 不一致时停止构建，不静默改写；
- 生成 `manifest.json`；
- 创建 0 字节 `BOOTSTRAP.md` 和 `.bootstrapped`；
- 复制用户提供的 `SOUL.md`。

以下修改属于语义修改，必须逐条记录理由，并优先在副本上做：

- 改写 `AGENTS.md` 的流程、边界或输出格式；
- 合并或拆分用户的工作流；
- 修改命令、路径、API、权限或安全规则；
- 删除用户明确要求保留的内容。

不要把用户的 `AGENTS.md` 和 `SKILL.md` 当成“素材”重写成另一套东西。

### 4. 推断 Octop metadata

阅读 `references/metadata-inference.md`，从用户内容中推断：

- `id`、`label.zh`、`label.en`；
- `description.zh`、`description.en`；
- `welcome_message.zh`、`welcome_message.en`；
- `quick_prompts`（3–6 个）；
- `task_examples`（严格 3 或 6 个，带时间计划）；
- `icon_name`、`color`。

所有 `.zh` 必须是自然简体中文，所有 `.en` 必须是自然英文；不要把中文复制到
`.en`。`welcome_message` 只写一句能力摘要，不要写“我是……”。

### 5. 写 build 配置并装配

复制 `assets/build.example.json` 为临时 `build.json`，填入 metadata、源文件
路径、skill slug，并把审计阶段的未决问题写入 `audit.findings`。然后运行：

```bash
python3 scripts/package_expert.py \
  --config /tmp/build.json \
  --out /tmp/<expert-id>
```

脚本会：

- 复制 `AGENTS.md`；
- 把每个 skill 目录原样复制到 `skills/<slug>/`；
- 只为缺失的 `name`/`description` 补值；
- 校验 `name` 与 `<slug>` 完全一致，不一致直接失败；
- 复制或创建 `SOUL.md`、`BOOTSTRAP.md`、`.bootstrapped`；
- 写入 `manifest.json`；
- 调用内置的 `validate_expert.py`；
- 输出 `<out>.build-report.json`。

skill 源应指向单个 `SKILL.md` 或独立 skill 目录。若误传包含 `AGENTS.md` 的
整个专家根目录，脚本会拒绝并提示改为传入具体 skill。

如果输出目录已存在且非空，默认拒绝覆盖；确认要替换时再加 `--force`。

`AGENTS.md` 只按 skill 名称引用，例如“使用 `my-workflow` skill”。不要写
“读取 `/absolute/path/SKILL.md`”或“读取 `.octop/skills/.../SKILL.md`”：
系统提示词会给出每个 skill 的实际路径，写死路径会在不同 backend 或工作区
布局下失效。发现硬编码路径时按 MAJOR 处理，请用户改成 skill 名称；打包器
不做路径字符串替换。

根目录还需要额外的模板、脚本或参考资料时，用 `sources.extra` 复制到指定相对
路径。skill 自己的资源放在 `skills/<slug>/` 内，不要通过 `sources.extra`
写进 `skills/`。

完整的源文件要求、种入映射、扫描规则、调用方式和排障表见
`references/skill-runtime.md`。

### 6. 审查 build report 并修正

不要只看脚本退出码。打开 build report，确认：

- 源文件哈希对应的是用户最新版本；
- 自动补全的 frontmatter 没有改变原意；
- 每个 skill 都位于 `skills/<slug>/SKILL.md`，且 `name` 与目录名完全一致；
- `AGENTS.md` 只按 skill 名称引用，没有写死 skill 路径；
- `task_examples` 是 3 或 6 条，且每条都有具体时间计划；
- `quick_prompts` 不是通用助手文案；
- `prompt_files` 只列真实存在的文件；
- validator 没有 `ERROR`，`WARN` 已逐条判断。

如果脚本自动补了 frontmatter，把补全内容展示给用户；如果做了语义修改，逐条
说明改了什么、为什么改、是否影响原工作流。

### 7. 交付：由用户手动安装与冒烟测试

本 Skill 在 validator 通过并生成 build report 后结束。默认不要执行安装命令，
不要运行 `from-expert` / `agent start`，也不要修改用户的 `OCTOP_HOME`；除非用户
在当前会话明确要求你执行。把下面的步骤交给用户，由用户手动完成。

宿主机：

```bash
octop --version
export OCTOP_HOME="${OCTOP_HOME:-$HOME/.octop}"
install_dir="$OCTOP_HOME/expert_market/<expert-id>"
mkdir -p "$install_dir"
cp -R /tmp/<expert-id>/. "$install_dir"/
octop agent from-expert <expert-id> --name "<显示名>" --user admin
octop agent start <AGENT_ID> --user admin
octop skills list --agent <AGENT_ID>
octop agent list --user admin
```

Docker：

```bash
docker cp /tmp/<expert-id>/. <container>:/data/.octop/expert_market/<expert-id>/
docker exec <container> octop agent from-expert <expert-id> \
  --name "<显示名>" --user admin
docker exec <container> octop agent start <AGENT_ID> --user admin
docker exec <container> octop skills list --agent <AGENT_ID>
docker exec <container> octop agent list --user admin
```

其中 `AGENT_ID` 以 `from-expert` 的输出为准。手动验收时确认 Agent 状态为
`running`，`octop skills list` 中能看到专家的 `<slug>` 且 `enabled` 为
true，并检查工作区中出现：

```text
AGENTS.md
.octop/manifest.json
.octop/skills/<slug>/SKILL.md
.octop/.bootstrapped        # 如果 build 配置启用了
```

最后打开一次聊天，点击一个 quick prompt，并在自动化页点击一个 task example，
确认只是预填输入，不会自动创建定时任务。再用自然语言明确点名一次专家 skill，
例如“请使用 `<slug>` skill，先复述它的触发条件，再执行第一个步骤”，确认回复
确实来自该 `SKILL.md`。

`octop skills list` 只证明 catalog 扫到了文件，不校验 `name` 是否等于目录名；
即使列表里有 slug，Harness 仍可能跳过它。因此要同时检查日志中是否有
`failed metadata parse or name validation`。不要用 `/<slug>` 做验收：Octop
1.0.x 不注册按 skill 名的 slash 命令。启动失败时查看：

```bash
tail -n 100 "${OCTOP_HOME:-$HOME/.octop}/logs/octop.log"
```

## 硬性规则

- **先审计，后打包。** 不要直接复制用户文件生成 manifest，就宣称“专家可用”。
- **保留原文。** 默认只改包装层；语义修改必须记录并说明理由。
- **Skill 可发现性由结构保证。** 最终目录必须有直接子目录
  `skills/<slug>/SKILL.md`，frontmatter 的 `name` 必须等于 `<slug>`，
  `description` 必须非空；否则构建失败。
- **`AGENTS.md` 不写 skill 路径。** 只写“什么任务使用哪个 skill”；实际路径
  由系统提示词提供。
- **不要把 `/<slug>` 当成调用命令。** Octop 1.0.x 没有按 skill slug 注册的
  slash 命令；未知 slash 会作为普通聊天文本继续发送。验收时用自然语言明确
  点名 skill。
- **不要补造工作流。** 用户没提供的工具、数据源、命令和能力，不要写进
  `AGENTS.md`、`SKILL.md` 或 metadata。
- **`task_examples` 只用于 UI。** 它是「自动化 / 定时任务」空状态卡片；
  点击只会跳转 Chat 预填，不会创建 cron。必须严格 3 或 6 条，4–5 条会被
  截断。
- **`manifest.json` 不是能力配置。** 不能设置模型、工具、权限、MCP 或 cron。
- **`.bootstrapped` 是首轮开关。** 0 字节 `.bootstrapped` 让首轮加载人设和
  记忆；没有它时首轮不会预加载 `system_prompt` 和记忆文件。
- **密钥不入库。** 发现 API Key、密码、Token、私有端点时，先移除或脱敏，
  并把它列为 BLOCKER。
- **安装由用户手动执行。** 默认不运行 `from-expert`、`agent start`，也不修改
  用户的 Octop 数据目录。
- **不虚构验证结果。** validator 通过只代表目录结构合格；用户未实际执行
  `from-expert` / `agent start` 前，不得声称安装或启动验证通过。

## 参考文件

- `references/skill-runtime.md` — skill 从源文件到实例发现、系统提示词注入、
  模型选择、`AGENTS.md` 路由和手动验收的完整机制。
- `references/intake-audit.md` — `AGENTS.md` / `SKILL.md` 审计清单、问题分级、
  修改边界。
- `references/metadata-inference.md` — 从用户内容推断 manifest 字段的规则。
- `assets/build.example.json` — 完整 build 配置示例。
- `scripts/package_expert.py` — 确定性装配脚本。
- `scripts/validate_expert.py` — 结构校验脚本（随本 Skill 自带）。

