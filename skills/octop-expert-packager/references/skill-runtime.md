# Skill 运行时机制

这篇文档回答一个问题：专家安装后，用户从该专家创建一个 Agent 实例，实例
为什么能发现并调用专家里的 skill。

结论先写在前面：**skill 是否可用，只由实例工作区里的
`skills/<slug>/SKILL.md` 和它的 frontmatter 决定。** `manifest.json` 不注册
skill，`AGENTS.md` 也不注册 skill。

## 1. 一条不变式

下面三条同时成立，skill 才会出现在 Harness 的技能列表里：

1. 实例工作区存在 skill 根目录（标准布局 `.octop/skills/`，旧布局根目录
   `skills/`），其直接子目录 `<slug>/` 中有 `SKILL.md`；
2. `SKILL.md` 的 frontmatter 有 `name: <slug>`，且与目录名完全一致；
3. 该 slug 没有被 Agent 配置里的 `skills_disabled` 禁用。

`description` 也必须非空。它决定模型能否判断“什么时候该用这个 skill”。

这里区分两件事：

- **可发现**：skill 出现在系统提示词的技能列表里。由上面的结构决定。
- **被采用**：模型读到该 skill 的 `SKILL.md` 并执行其中的流程。由
  `description`、`AGENTS.md` 的路由和用户的自然语言请求共同决定。

打包器能保证“可发现”，不能保证模型每次都会主动选中。

## 2. 源文件形态

一个 skill 是一个目录，根目录必须有 `SKILL.md`：

```text
my-skill/
├── SKILL.md
├── references/
│   └── checklist.md
└── scripts/
    └── check.sh
```

`SKILL.md` 的最小 frontmatter：

```yaml
---
name: my-skill
description: 处理某类任务；当用户要求做 X 时使用。
---
```

硬性约束：

- `name` 必须与最终目录名完全一致，例如最终目录是 `skills/my-skill/`，
  `name` 也必须是 `my-skill`。源目录名可以不同，打包时会复制到
  `skills/<slug>/`；运行时只检查最终目录名。
- `name` 只允许 ASCII 小写字母、数字和单个连字符；不能以连字符开头或结尾，
  不能出现连续连字符；最长 64 个字符。
- 只有完全缺少 `name` 字段（或 `name:` 为空）时才自动补目标 slug；显式写了
  空引号、非法值或与目标 slug 不同的值，都按构建失败处理。
- `description` 不能为空。
- `SKILL.md` 必须是 skill 目录的直接子文件。`skills/a/b/SKILL.md` 不会被
  扫描到。

`references/`、`scripts/`、模板等资源放在 skill 目录内部。运行时模型读取
`SKILL.md` 后，会按其中的相对路径或系统提示词给出的绝对路径访问这些资源。

## 3. 打包阶段

`scripts/package_expert.py` 做四件事：

1. 把用户提供的 `SKILL.md` 或 skill 目录复制到专家的
   `skills/<slug>/`；
2. 只为**缺失**的 frontmatter 字段补 `name` / `description`；
3. 如果已有 `name` 与目标 `<slug>` 不一致，直接失败，不自动改名；
4. 调用 `validate_expert.py` 检查最终目录。

自动补全只解决“能加载”，不解决“模型会选”。如果补出来的 `description` 只是
泛化句子，要在交付前请用户改成具体能力和触发条件。

因此打包成功后，专家目录里应当有：

```text
<expert-id>/
├── manifest.json
├── AGENTS.md
└── skills/
    └── <slug>/
        ├── SKILL.md
        └── ...
```

`name` 不一致时脚本会给出类似错误：

```text
skills/my-skill/SKILL.md: frontmatter name 'old-name' must equal the skill slug 'my-skill'
```

处理方式是改源文件的 `name`，或改 `sources.skills[].slug`，然后重新构建。
不要指望运行时自动纠正。

## 4. 创建实例阶段

用户执行：

```bash
octop agent from-expert <expert-id> --name "<显示名>" --user admin
```

`from-expert` 把 `template_name` 设为专家 id。Agent 创建时，
`_seed_expert_template()` 调用 `seed_expert_directory()`，把专家目录里的
文件整体种入实例工作区。标准工作区的映射是：

```text
专家目录                         实例工作区
skills/<slug>/...          ->    .octop/skills/<slug>/...
AGENTS.md                  ->    AGENTS.md
SOUL.md                    ->    SOUL.md
BOOTSTRAP.md               ->    BOOTSTRAP.md
manifest.json              ->    .octop/manifest.json
agents/...                 ->    .octop/agents/...
```

映射规则来自工作区的 `system_files_path`。标准新 Agent 是 `.octop`；旧 Agent
可能是空前缀，此时 `skills/<slug>/` 留在工作区根目录。Harness 会同时扫描
`.octop/skills` 和根目录 `skills/`，所以专家目录的写法不需要跟着实例布局变。

实例是创建时的快照。专家安装后新增或修改 skill，不会自动同步到已经创建的
实例；需要新建实例，或手动把文件复制到实例工作区并重启 Agent。

## 5. 启动与发现阶段

Agent 启动时，Harness 调用：

```python
self._workspace.skill_paths(extra=self._config.skills_dir)
```

`skill_paths()` 包含：

- `_builtin_skills/`：内置技能；
- `.octop/skills/`：专家和用户安装的 workspace skill；
- 根目录 `skills/`：旧布局兼容；
- `skills_dir` 配置的额外 skill 包目录。

deepagents 的 `SkillsMiddleware` 对每个 skill 根目录只扫描**直接子目录**。
一个直接子目录只有包含 `SKILL.md` 才会被当作 skill；没有 `SKILL.md` 的子目录
会被忽略。它读取文件、解析 YAML frontmatter，并执行运行时校验：

- `name` 必填；
- `name` 只能是合法 slug；
- `name` 必须与父目录名完全一致；
- `description` 必须有内容。

校验失败时 skill 会被跳过，日志里会出现类似：

```text
Skill at .../SKILL.md failed metadata parse or name validation; skipping
```

校验通过后，Harness 把每个 skill 的 `name`、`description` 和 `SKILL.md` 的
实际路径注入系统提示词。模型看到的是技能列表，不是全文。

## 6. 模型调用阶段

模型看到的是技能列表：每个 skill 的 `name`、`description` 和 `SKILL.md` 实际
路径。是否进入某个 skill，由模型根据当前请求判断：

1. **自然语言匹配**：用户请求与某个 skill 的 `description` 匹配，模型读取
   对应的 `SKILL.md` 并执行。
2. **显式自然语言点名**：用户说“请使用 `<slug>` skill 完成这个任务”，或
   `AGENTS.md` 规定“遇到某类任务必须使用 `<slug>` skill”。这仍然是模型
   根据系统提示词和用户文本做出的选择，不是宿主的强制路由。

**不要把 `/<slug>` 当作 skill 调用命令。** Octop 1.0.x 的 slash 命令表里没有
按 skill slug 注册的命令；未知的 `/foo` 不会被 slash dispatcher 处理，而是作为
普通聊天文本继续交给模型。模型可能把 `/foo` 当成提示，也可能完全忽略，因此
它既不是稳定入口，也不能作为验收标准。

要稳定触发，推荐两层配合：

- 在 `AGENTS.md` 写明任务到 skill 的路由；
- 在用户请求里用自然语言明确点名 skill，而不是只写 `/slug`。

## 7. `AGENTS.md` 应该怎么写

`AGENTS.md` 只负责路由，不负责注册。推荐写法：

```text
处理部署、初始化和模型配置时，使用 `octop-cli-deploy` skill。
处理安装验收时，使用 `octop-deploy-verify` skill。
```

不要写：

```text
读取 /home/me/source/octop-cli-deploy/SKILL.md
读取 skills/octop-cli-deploy/SKILL.md
读取 .octop/skills/octop-cli-deploy/SKILL.md
```

原因有三点：

- 系统提示词已经把每个 skill 的实际路径给了模型，`AGENTS.md` 不需要重复；
- 实际路径随 backend 和 `system_files_path` 变化，写死路径会失效；
- 路径写错时，模型可能被引向不存在的文件，反而绕开已经发现的 skill。

源 `AGENTS.md` 里如果出现写死的 skill 路径，按 MAJOR 处理：请用户改成 skill
名称。打包器不再做路径字符串替换。

## 8. `manifest.json` 不注册 skill

`manifest.json` 是市场和欢迎页 metadata，不是能力配置。相关字段的边界：

| 字段 | 用途 | 是否影响 skill 可用 |
|---|---|---|
| `prompt_files` | 创建专家抽屉里的文件预览提示 | 否 |
| `quick_prompts` | Chat 空状态快捷卡片 | 否 |
| `task_examples` | 「自动化 / 定时任务」空状态卡片 | 否 |
| `welcome_message` | Chat 欢迎语 | 否 |
| `icon_name` / `color` | 市场展示 | 否 |

`task_examples` 只预填 Chat，不会创建 cron。它由
`GET /agents/{id}/chat/welcome` 和 `GET /agents/{id}/cron/examples` 读取；
实例只读工作区 `.octop/manifest.json`（旧布局兼容根目录）；字段缺失或无效时
返回 `null`，由 Dashboard 使用内置通用卡片。显示数量为 3 或 6 条，4–5 条
截断为 3 条，超过 6 条截断为 6 条；显式空数组会隐藏卡片。

## 9. 手动验收

安装并启动实例后，按顺序检查：

```bash
octop agent from-expert <expert-id> --name "<显示名>" --user admin
octop agent start <AGENT_ID> --user admin
octop skills list --agent <AGENT_ID>
```

`skills list` 中应看到 `<slug>`，`enabled` 为 true，来源是 workspace。然后：

1. 打开 Dashboard 的 Skills 页，确认同一个 skill 可见；
2. 打开 Chat，用自然语言明确点名：例如“请使用 `<slug>` skill，先复述它的
   触发条件，再执行第一个步骤”；
3. 确认回复内容确实来自该 `SKILL.md`，或者日志/工具调用显示模型读取了它；
4. 如果启用自动化，点击一个 `task_examples` 卡片，确认只预填 Chat，不创建
   cron。

`octop skills list` 只证明 catalog 扫到了 `<slug>/SKILL.md`；它不校验
`name == <slug>`，也不校验 `description` 是否为空。因此即使列表里有该 slug，
Harness 仍可能因 metadata 校验失败而把它从系统提示词里跳过。列表结果是必要
条件，不是充分条件。

不要用 `/<slug> <任务>` 做验收：Octop 1.0.x 不注册按 skill 名的 slash 命令，
未知 slash 只会作为普通文本继续发送，是否进入 skill 取决于模型。

如果 skill 没出现，按下面的顺序排查：

| 现象 | 最可能的原因 | 处理 |
|---|---|---|
| `skills list` 没有 slug | 专家目录没有 `skills/<slug>/SKILL.md`，或 `from-expert` 没种入 | 检查专家目录和实例工作区；重新创建实例 |
| 有 slug 但 `enabled=false` | 被 `skills_disabled` 禁用 | `octop skills enable <slug> --agent <id>` |
| 有 slug 但模型不主动用 | `description` 太泛，或 `AGENTS.md` 没有路由 | 补具体触发条件；在 `AGENTS.md` 写“什么任务用哪个 skill” |
| `skills list` 有 slug，但系统提示词里没有 | catalog 不做目录名校验，Harness 校验失败后跳过 | 检查日志中的 metadata warning；用 validator 重查 `name`、目录层级和 `description` |
| 日志出现 `failed metadata parse or name validation; skipping` | `name` 与目录名不一致、`name` 非法或 `description` 为空 | 改源文件，重新打包并重建实例 |
| 模型去读一个不存在的路径 | `AGENTS.md` 写死了旧路径 | 删除路径，改成 skill 名称 |
| 专家改了 skill，旧实例没变化 | 实例是创建时的快照 | 新建实例，或手动同步文件并重启 |

启动失败时查看日志：

```bash
tail -n 200 "${OCTOP_HOME:-$HOME/.octop}/logs/octop.log"
```

## 10. 打包器的保证边界

打包器能保证：

- 最终目录中存在 `skills/<slug>/SKILL.md`；
- `name` 与 `<slug>` 一致；
- `description` 非空；
- 结构校验不通过时构建失败。

打包器不能保证：

- 模型一定主动选择这个 skill；
- `octop skills list` 一定反映 Harness 的最终加载结果；
- 用户实例不会被手动禁用或删除该 skill；
- 专家后续修改会自动同步到已有实例；
- 用户没有按交付步骤安装、启动和验收。

因此，交付时要把“结构可发现”和“模型实际采用”分开说：

- validator 通过，表示目录结构和 metadata 满足 Harness 的扫描条件；
- `from-expert`、`agent start`、`skills list` 通过，表示实例已创建、已启动且
  catalog 能看到该 skill；
- 只有 Chat 明确点名后模型实际读取了 `SKILL.md`，才能说这个实例“调用成功”。
