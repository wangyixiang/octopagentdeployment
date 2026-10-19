# cli-deploy-tutor — Octop 命令行部署教练

这是一个可直接安装到 Octop 的示例专家，用来学习和测试“命令行部署 + 专家安装”的完整流程。

## 文件结构

```text
cli-deploy-tutor/
├── manifest.json                         # 专家元数据（ID、名称、欢迎语、快捷提示）
├── SOUL.md                               # 身份与行为准则
├── AGENTS.md                             # 操作规程（本专家的核心工作说明）
├── BOOTSTRAP.md                          # 首次对话的加载与开场规则
├── skills/
│   ├── octop-cli-deploy/SKILL.md         # 原生 / Docker CLI 部署流程
│   └── octop-deploy-verify/SKILL.md      # 部署后验收流程
└── scripts/
    └── verify-octop.sh                   # 可执行的验收脚本
```

## 安装到 Octop

### 宿主机原生安装

```bash
mkdir -p "${OCTOP_HOME:-$HOME/.octop}/expert_market"
cp -a examples/cli-deploy-tutor "${OCTOP_HOME:-$HOME/.octop}/expert_market/cli-deploy-tutor"
octop agent from-expert cli-deploy-tutor --name "CLI 部署教练" --user admin
```

### Docker 容器

```bash
docker exec octop mkdir -p /data/.octop/expert_market
docker cp examples/cli-deploy-tutor octop:/data/.octop/expert_market/cli-deploy-tutor
docker exec octop octop agent from-expert cli-deploy-tutor --name "CLI 部署教练" --user admin
```

也可以用仓库根目录的封装脚本：

```bash
bash scripts/install-example-expert.sh --container octop --create-agent --user admin
```

## 验证专家已被复制进 Agent 工作区

创建 Agent 后执行 `octop agent start <agent-id>`，然后检查：

```bash
ls -la "${OCTOP_HOME:-$HOME/.octop}/agents/<agent-id>/"
find "${OCTOP_HOME:-$HOME/.octop}/agents/<agent-id>/.octop/skills" -name SKILL.md
```

容器内对应路径为 `/data/.octop/agents/<agent-id>/`。

## 对话示例

安装并启动 Agent 后，可以直接说：

- “我有 `octop:v1.0.2b9` 镜像，用 docker run 带我部署并验证。”
- “帮我检查这个 Octop 实例为什么 `models list` 是空的。”
- “把 `AGENTS.md` + `SKILL.md` 专家安装到运行中的容器里，并创建 Agent。”

## 设计说明

- `AGENTS.md` 是专家的操作规程，回答“怎么干活、先问什么、如何验收、哪些操作必须先确认”。
- `SKILL.md` 是可复用的具体流程，回答“这一类任务按什么步骤执行”。
- `SOUL.md` 只放身份、语气和边界，不重复具体命令，避免三份文件互相冲突。

## 可选文件说明

- `SOUL.md` **不是必需的**；省略后 Agent 仍可启动，只是没有这份人设文本。
- `BOOTSTRAP.md` **不是启动必需的**；但正常创建流程会在缺失时自动补一个内置引导。若不想走通用 onboarding，提供一个空 `BOOTSTRAP.md`。
- 没有 `.bootstrapped` 标记时，首轮不会预加载人设/记忆；首轮回复后才会写入标记并重新加载。需要首轮即生效时可预置空 `.bootstrapped`（种入后位于工作区 `.octop/.bootstrapped`）。
