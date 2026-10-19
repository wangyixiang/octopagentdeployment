# Octop 命令行部署完全指南

本文只讲一件事：**如何用命令行把 Octop 部署起来，并确认它真的可用**。

- 基线版本：`1.0.2b9`
- 验证镜像：`octop:v1.0.2b9`
- 适用平台：Linux / macOS（Windows 用户请看文末的原生 Windows 入口）
- 两条主路线：宿主机原生 CLI、Docker CLI

> 本文命令以 1.0.2b9 的实际 `--help` 和运行结果为准。上游 `docs/cli.md` 中出现的 `octop user login` 在该版本 CLI 里并不存在；遇到文档与命令不一致时，以目标环境里的 `octop <cmd> --help` 为准。

### 路径约定

本文涉及两个目录，执行命令前先确认自己在哪个目录：

| 变量 | 含义 | 示例 |
|------|------|------|
| `OCTOP_REPO` | Octop 源码仓库根目录 | `/home/yixiang/workspaces/allctop/Octop` |
| `DOCS_REPO` | 本学习包根目录 | `/home/yixiang/workspaces/octopagentdeployment` |

- `docker/docker_build.sh`、`docker/docker-compose.yml` 等命令在 **`OCTOP_REPO`** 执行；
- `examples/cli-deploy-tutor`、`scripts/install-example-expert.sh` 等命令在 **`DOCS_REPO`** 执行。

---

## 1. 先选部署形态

| 维度 | 宿主机原生 CLI | Docker CLI |
|------|----------------|------------|
| 隔离性 | 直接使用宿主机环境 | 镜像内自带 Python、浏览器依赖 |
| 版本控制 | 依赖 PyPI / 源码版本 | 镜像标签固定，回滚简单 |
| 服务管理 | systemd / launchd | Docker restart policy |
| 数据位置 | `~/.octop` 或 `OCTOP_HOME` | 数据卷 `/data/.octop` |
| 本地 Ollama | 直接访问 `127.0.0.1:11434` | 需要 `host.docker.internal` 或宿主网络 |
| 适合场景 | 单机、长期运行、需要直接操作宿主机 | 已有 Docker、需要隔离和固定版本 |

选择建议：

- 你已经有 `octop:v1.0.2b9` 镜像，且不希望处理 Python 依赖 → 走 Docker CLI。
- 你希望用 `systemctl` 管理，或需要 Agent 直接操作宿主机文件 → 走原生 CLI。
- 两条路线最后都通过同一个 `octop` CLI 管理用户、模型、Agent 和专家。

---

## 2. 部署前检查

### 2.1 原生 CLI 前置条件

```bash
uname -s
uname -m
command -v curl
command -v bash
```

- Linux / macOS；
- 能访问外网（或配置好 PyPI 镜像）；
- 建议至少 2 核 CPU、数 GB 可用内存；
- 数据目录所在磁盘要能容纳数据库、Agent 工作区和知识库文件。

安装脚本会通过 `uv` 创建隔离的 Python 3.12 环境，**不要求预装 Python**。

### 2.2 Docker CLI 前置条件

```bash
docker --version
docker info >/dev/null && echo "docker daemon OK"
docker image inspect octop:v1.0.2b9 --format '{{.Id}} {{.RepoTags}}'
```

确认镜像存在。若没有，先从源码构建，或从你的镜像仓库拉取：

```bash
# 在 OCTOP_REPO 从源码构建，并打上目标标签
bash docker/docker_build.sh octop:v1.0.2b9

# 或从你的镜像仓库拉取（把 registry 换成实际地址）
docker pull <registry>/octop:v1.0.2b9
```

### 2.3 端口与目录规划

先确定三件事，后面所有命令都围绕它们：

```bash
PORT=8088
DATA_DIR=/srv/octop          # 原生部署用
VOLUME_NAME=octop-data       # Docker 命名卷用
```

- 端口冲突检查：`ss -ltnp | grep ":${PORT} "`；
- Docker 绑定目录：提前创建并确认权限；
- 数据目录一旦确定，不要中途更换，否则会“看不到”原来的数据。

---

## 3. 路线 A：宿主机原生 CLI 部署

### 3.1 安装

#### 方式一：一键安装（推荐）

```bash
curl -fsSL https://finnie-1258344699.cos.ap-guangzhou.myqcloud.com/octop/install.sh | bash
```

安装脚本的行为：

1. 确保 `uv` 可用；
2. 在 `${OCTOP_HOME:-$HOME/.octop}/venv` 创建隔离环境；
3. 安装 `octop`；
4. 尽量把 `octop` 链接到 PATH 中已有目录；
5. 不会改动系统 Python。

安装后重开终端，或加载 shell 配置：

```bash
source ~/.bashrc    # Bash
# source ~/.zshrc   # Zsh
```

验证：

```bash
which octop
octop --version
```

预期：

```text
/home/<user>/.octop/bin/octop
octop v1.0.2b9
```

#### 方式二：从源码安装

在 Octop 仓库根目录：

```bash
bash scripts/install.sh --from-source .
```

如果你想用开发模式：

```bash
uv sync --extra local-embedding
uv run octop --version
```

#### 方式三：PyPI

```bash
pip install octop
octop --version
```

国内镜像：

```bash
pip install octop -i https://mirrors.cloud.tencent.com/pypi/simple
```

#### 自定义安装目录

```bash
export OCTOP_HOME=/srv/octop
curl -fsSL https://finnie-1258344699.cos.ap-guangzhou.myqcloud.com/octop/install.sh | bash
```

**关键点：后续每条命令都必须在同一个 `OCTOP_HOME` 下执行。** 如果当前 shell 丢失了这个变量，CLI 会退回 `~/.octop`，看起来就像“数据丢了”。

### 3.2 初始化

#### 交互式

```bash
octop init
```

按提示输入：

- 管理员用户名；
- 管理员密码；
- 显示名（可选）。

密码策略：

- 至少 8 位；
- 同时包含字母和数字；
- 不能是常见弱密码。

#### 非交互式（脚本 / CI）

```bash
export OCTOP_ADMIN_USERNAME=admin
read -r -s -p "Admin password: " OCTOP_ADMIN_PASSWORD; echo
export OCTOP_ADMIN_PASSWORD

octop init --yes \
  --admin-username "$OCTOP_ADMIN_USERNAME" \
  --admin-password "$OCTOP_ADMIN_PASSWORD" \
  --admin-display-name "Admin"

unset OCTOP_ADMIN_PASSWORD
```

`octop init` 会：

- 创建 `~/.octop/`；
- 创建并迁移 SQLite 数据库 `~/.octop/octop.db`；
- 生成 JWT 密钥；
- 创建第一个管理员；
- 播种内置插件。

成功输出：

```text
✅ Octop bootstrapped at /home/<user>/.octop
   admin user: admin
   next: `octop run` (optional: `octop agent use <id>` to pin default agent)
```

#### 可选：使用 PostgreSQL

默认使用 SQLite。生产环境可切换到 PostgreSQL：

```bash
export OCTOP_DATABASE_DRIVER=postgresql
export OCTOP_DATABASE_URL='postgresql://octop:<password>@127.0.0.1:5432/octop'
octop init --yes --admin-username admin --admin-password '<ADMIN_PASSWORD>'
```

- `OCTOP_DATABASE_URL` 优先于分散的 `OCTOP_DATABASE_*` 变量；
- 数据库迁移由 `octop init` 执行；
- pgvector 等实例级扩展不由 Octop 迁移创建，需在数据库侧单独安装；
- 变量也可以写入 `${OCTOP_HOME:-$HOME/.octop}/env`，服务启动时会加载。

#### 重置（危险）

```bash
octop init --force --yes
```

这会删除整个 `~/.octop`。执行前必须：

1. 确认没有需要保留的 Agent 工作区；
2. 先创建备份（见 6.3）；
3. 明确告知用户不可恢复。

### 3.3 启动

#### 前台启动（先验证）

```bash
octop run --host 0.0.0.0 --port 8088
```

- 默认监听 `127.0.0.1:8088`；
- 需要远程访问时才绑定 `0.0.0.0`；
- 生产环境建议放在反向代理 / 防火墙之后。

另开终端验证：

```bash
curl -sS http://127.0.0.1:8088/api/health
```

预期：

```json
{"ok":true,"started_at":1792248306,"db":true,"users_loaded":1,"agents_running":0}
```

> 启动初期可能短暂出现连接被重置；等 30–90 秒再试，并以日志为准。

#### 注册为系统服务（长期运行）

```bash
octop service start --host 0.0.0.0 --port 8088
```

行为：

- Linux 使用 systemd；
- macOS 使用 launchd；
- root → system 级 unit；
- 普通用户 → user 级 unit；
- 自动写 `LimitNOFILE=65535` drop-in；
- 启动后探测健康接口并打印结果。

常用命令：

```bash
octop service status
octop service restart
octop service stop
```

普通用户的 user 级服务若需在退出登录后继续运行：

```bash
sudo loginctl enable-linger "$USER"
```

#### 日志

```bash
tail -n 100 ~/.octop/logs/octop.log
journalctl --user -u octop -n 100 --no-pager   # user scope
sudo journalctl -u octop -n 100 --no-pager     # system scope
```

### 3.4 配置模型 Provider

没有模型时，Agent 可以创建，但对话会失败。

#### 交互式（第一次推荐）

```bash
octop models config
```

流程：

1. 选择 Provider 预设；
2. 填 API Key；
3. 选择是否立即测试；
4. 选择默认模型。

#### 非交互式

OpenAI 兼容接口示例：

```bash
read -r -s -p "API key: " API_KEY; echo

octop provider create \
  --name my-openai \
  --kind openai \
  --base-url https://api.openai.com/v1 \
  --api-key "$API_KEY" \
  --models '[{"id":"gpt-4o-mini","name":"GPT-4o mini","enabled":true}]'

unset API_KEY

octop models active --provider my-openai --model gpt-4o-mini
```

检查：

```bash
octop provider list
octop models list
octop models active
```

`kind` 取值：

| kind | 说明 |
|------|------|
| `openai` | OpenAI 官方和 OpenAI 兼容接口 |
| `anthropic` | Anthropic Claude |
| `gemini` | Google Gemini |
| `ollama` | 本地 Ollama |
| `azure` | Azure OpenAI |

测试：

```bash
octop provider test <PROVIDER_ID> --model <MODEL_ID>
```

该命令需要 `octop run` 或系统服务正在运行；纯离线环境只能做 Provider/模型的增删查。

预期：

```text
ok (123 ms)
```

> 注意：`octop provider create` 的 JSON 输出会包含明文 API Key。不要在公开日志、截图或聊天记录中保留该输出。

#### 本地 Ollama

```bash
octop provider create \
  --name ollama-local \
  --kind ollama \
  --base-url http://127.0.0.1:11434/v1 \
  --api-key ollama \
  --models '[{"id":"qwen2.5:7b","name":"Qwen2.5 7B","enabled":true}]'

octop models active --provider ollama-local --model qwen2.5:7b
octop models ollama-list
```

`ollama-list` / `ollama-pull` / `ollama-rm` 需要 `octop run` 正在运行。

### 3.5 创建 Agent

#### 从空白模板

```bash
octop agent create my-agent --user admin
```

#### 从内置专家

```bash
octop agent experts
octop agent from-expert engineering --name "工程专家" --user admin
```

#### 从自定义专家

先把专家放到 `${OCTOP_HOME:-$HOME/.octop}/expert_market/<expert-id>/`：

```bash
mkdir -p "${OCTOP_HOME:-$HOME/.octop}/expert_market"
cp -a examples/cli-deploy-tutor "${OCTOP_HOME:-$HOME/.octop}/expert_market/cli-deploy-tutor"
octop agent from-expert cli-deploy-tutor --name "CLI 部署教练" --user admin
```

#### 启动与固定

```bash
octop --json agent list
octop agent start <AGENT_ID> --user admin
octop agent use <AGENT_ID>
```

#### 对话

```bash
octop chats send "你好，介绍一下你能做什么" --agent <AGENT_ID>
```

### 3.6 用户管理

```bash
octop user list
octop user create alice --role user --display-name "Alice"
octop user role alice admin
octop user passwd alice
octop user disable alice
```

### 3.7 原生部署验收

运行仓库内的验收脚本：

```bash
bash scripts/verify-deployment.sh --url http://127.0.0.1:8088
```

或按第 6 节手动逐项检查。

---

## 4. 路线 B：Docker CLI 部署

本节以 `octop:v1.0.2b9` 为例。

### 4.1 确认镜像

```bash
docker image inspect octop:v1.0.2b9 --format '{{.Id}} {{.RepoTags}}'
docker run --rm octop:v1.0.2b9 octop --version
```

预期：

```text
octop v1.0.2b9
```

### 4.2 启动容器

#### 推荐：命名卷

```bash
docker run -d \
  --name octop \
  --restart unless-stopped \
  --ulimit nofile=65535:65535 \
  -p 8088:8088 \
  -v octop-data:/data/.octop \
  -e HOME=/data \
  -e OCTOP_PORT=8088 \
  -e OCTOP_DEFAULT_PASSWORD='<ADMIN_PASSWORD>' \
  -e OCTOP_ADMIN_USERNAME=admin \
  octop:v1.0.2b9
```

参数解释：

| 参数 | 作用 |
|------|------|
| `--name octop` | 固定容器名，方便 `docker exec` |
| `--restart unless-stopped` | 崩溃 / 重启后自动拉起 |
| `--ulimit nofile=65535:65535` | 多 Agent 场景的文件描述符上限 |
| `-p 8088:8088` | 宿主机端口:容器端口 |
| `-v octop-data:/data/.octop` | 持久化数据库、工作区、配置 |
| `-e HOME=/data` | 让 `~/.octop` 落在 `/data/.octop` |
| `-e OCTOP_PORT=8088` | 容器内监听端口，必须与 `-p` 一致 |
| `-e OCTOP_DEFAULT_PASSWORD` | 首次启动自动创建管理员 |

#### 绑定宿主机目录

```bash
sudo mkdir -p /srv/octop

docker run -d \
  --name octop \
  --restart unless-stopped \
  --ulimit nofile=65535:65535 \
  -p 8088:8088 \
  -v /srv/octop:/data/.octop \
  -e HOME=/data \
  -e OCTOP_PORT=8088 \
  -e OCTOP_DEFAULT_PASSWORD='<ADMIN_PASSWORD>' \
  octop:v1.0.2b9
```

镜像默认以 root 运行，绑定目录中的文件会是 root 所有。若宿主机用户需要直接编辑，部署后调整属主。

#### 修改端口

容器内外端口必须一致：

```bash
docker run -d \
  --name octop \
  -p 9090:9090 \
  -e HOME=/data \
  -e OCTOP_PORT=9090 \
  -v octop-data:/data/.octop \
  octop:v1.0.2b9
```

#### 访问宿主机 Ollama

```bash
docker run -d \
  --name octop \
  --add-host=host.docker.internal:host-gateway \
  -p 8088:8088 \
  -e HOME=/data \
  -e OCTOP_PORT=8088 \
  -v octop-data:/data/.octop \
  octop:v1.0.2b9
```

Provider 的 `base-url` 使用：

```text
http://host.docker.internal:11434/v1
```

#### 可选：使用 PostgreSQL

把数据库连接通过环境变量传给容器：

```bash
docker run -d \
  --name octop \
  -p 8088:8088 \
  -e HOME=/data \
  -e OCTOP_PORT=8088 \
  -e OCTOP_DATABASE_DRIVER=postgresql \
  -e OCTOP_DATABASE_URL='postgresql://octop:<password>@host.docker.internal:5432/octop' \
  --add-host=host.docker.internal:host-gateway \
  -v octop-data:/data/.octop \
  octop:v1.0.2b9
```

使用外部数据库时，数据卷仍要保留：它保存 `config.json`、Agent 工作区、插件和日志。

### 4.3 首次初始化与凭据

```bash
docker logs -f octop
```

首次启动时，入口脚本会判断：

- `OCTOP_DEFAULT_PASSWORD` 存在且符合密码策略 → 自动执行 `octop init`，创建管理员；
- 未设置或密码不合格 → 不创建管理员，改为启动 Web 设置向导。

自动创建成功时：

```bash
docker exec octop cat /data/.octop/credential.txt
```

内容包含登录 URL、用户名和初始密码。首次登录后请立即修改密码。

走设置向导时：

```bash
docker exec octop cat /data/.octop/octop-login.txt
```

打开 `http://<host>:8088`，用向导口令完成管理员设置。

关键文件：

| 文件 | 作用 |
|------|------|
| `/data/.octop/octop.db` | SQLite 数据库 |
| `/data/.octop/config.json` | 运行配置 |
| `/data/.octop/credential.txt` | 自动创建管理员时的凭据 |
| `/data/.octop/octop-login.txt` | 设置向导口令 |
| `/data/.octop/.initialized` | 已初始化的标记 |

### 4.4 健康检查

```bash
curl -sS http://127.0.0.1:8088/api/health
docker inspect --format '{{.State.Health.Status}}' octop
```

健康状态会经历 `starting` → `healthy`，通常需要几十秒。

### 4.5 在容器内使用 CLI

容器已经设置 `HOME=/data`，所以 CLI 默认读写 `/data/.octop`：

```bash
docker exec -it octop octop --version
docker exec -it octop octop user list
docker exec -it octop octop agent list
```

#### 配置 Provider

```bash
docker exec -it octop octop provider create \
  --name my-openai \
  --kind openai \
  --base-url https://api.openai.com/v1 \
  --api-key '<API_KEY>' \
  --models '[{"id":"gpt-4o-mini","name":"GPT-4o mini","enabled":true}]'

docker exec -it octop octop models active --provider my-openai --model gpt-4o-mini
docker exec -it octop octop models list
```

`provider create` 的输出会包含明文 API Key；不要把它留在公开日志里。`provider list` 会把 Key 显示为 `***`。

#### 创建 Agent

```bash
docker exec -it octop octop agent create my-agent --user admin
docker exec -it octop octop --json agent list
```

#### 启动 Agent

```bash
docker exec -it octop octop agent start <AGENT_ID> --user admin
```

### 4.6 安装自定义专家

专家目录必须位于 `/data/.octop/expert_market/<expert-id>/`。

```bash
docker exec octop mkdir -p /data/.octop/expert_market
docker cp examples/cli-deploy-tutor octop:/data/.octop/expert_market/cli-deploy-tutor
docker exec octop octop agent from-expert cli-deploy-tutor --name "CLI 部署教练" --user admin
```

也可以用封装脚本：

```bash
bash scripts/install-example-expert.sh --container octop --create-agent --user admin
```

说明：

- `octop agent from-expert` 会启动一个**嵌入式服务**，重新扫描 `expert_market`，所以复制完立即生效；
- `octop agent experts` 和 Web 的“内置专家”列表只列出**内置**模板，不会列出 `expert_market` 中的自定义专家；
- 自定义专家是否出现在 Web 市场页取决于市场缓存/元数据，CLI 部署不需要依赖它。用 `from-expert` 能创建 Agent，就说明模板已安装成功。

### 4.7 验证专家文件

```bash
docker exec octop ls -la /data/.octop/agents/<AGENT_ID>/
docker exec octop find /data/.octop/agents/<AGENT_ID>/.octop/skills -name SKILL.md
docker exec octop head -n 20 /data/.octop/agents/<AGENT_ID>/AGENTS.md
docker exec octop cat /data/.octop/agents/<AGENT_ID>/.octop/manifest.json
```

这些文件存在，才说明专家模板真正种入了 Agent 工作区。

### 4.8 数据持久化

命名卷：

```bash
docker volume inspect octop-data
docker volume ls | grep octop
```

绑定目录：

```bash
du -sh /srv/octop
ls -la /srv/octop
```

**容器重建不会丢数据，前提是 `/data/.octop` 始终挂载到同一个卷或目录。**

### 4.9 日志与资源

```bash
docker logs -f octop
docker logs --tail 200 octop
docker stats octop
docker inspect --format '{{.HostConfig.Ulimits}}' octop
```

容器内的应用日志：

```bash
docker exec octop tail -n 100 /data/.octop/logs/octop.log
```

### 4.10 停止、删除、升级、回滚

```bash
# 停止 / 启动
docker stop octop
docker start octop

# 删除容器，保留命名卷
docker rm octop

# 删除容器并删除匿名卷（命名卷通常不会因此删除）
docker rm -v octop
```

升级：

```bash
# 如果镜像来自仓库
docker pull <registry>/octop:v1.0.2b9
# 如果镜像是本地构建的（在 OCTOP_REPO 执行）
bash docker/docker_build.sh octop:v1.0.2b9
docker stop octop
docker rm octop
docker run -d \
  --name octop \
  --restart unless-stopped \
  --ulimit nofile=65535:65535 \
  -p 8088:8088 \
  -v octop-data:/data/.octop \
  -e HOME=/data \
  -e OCTOP_PORT=8088 \
  octop:v1.0.2b9
```

回滚：保持数据卷不变，把镜像标签换回旧版本。回滚前先备份，并确认新版本没有执行不可逆的数据库迁移。

---

## 5. 专家部署：AGENTS.md + SKILL.md

### 5.1 一个专家由什么组成

```text
<expert-id>/
├── manifest.json                         # 必需：ID、名称、描述、欢迎语、快捷提示
├── SOUL.md                               # 身份、语气、边界
├── AGENTS.md                             # 操作规程：先问什么、怎么做、如何验收
├── BOOTSTRAP.md                          # 可选：首次对话的加载与开场规则
├── .bootstrapped                         # 可选：0 字节标记，首轮即加载人设/记忆
├── skills/
│   └── <skill-slug>/
│       └── SKILL.md                      # 具体流程，带 YAML frontmatter
├── agents/                               # 可选：子 Agent 定义（*.md）
└── scripts/                              # 可选：技能引用的脚本
```

三份文件的分工：

| 文件 | 回答的问题 | 不应该放什么 |
|------|------------|--------------|
| `SOUL.md` | 我是谁、什么语气、哪些事不做 | 具体命令步骤 |
| `AGENTS.md` | 我怎么工作、先收集什么、如何验收、哪些操作要确认 | 大段可复用流程 |
| `BOOTSTRAP.md` | 首次对话先读什么、如何开场 | 具体部署命令 |
| `SKILL.md` | 这一类任务按什么步骤执行 | 身份设定和全局边界 |

### 5.1.1 `SOUL.md` / `BOOTSTRAP.md` 是必需的吗？

**不是启动的硬性依赖。** 但两者行为不同：

| 文件 | 缺失时会发生什么 | 建议 |
|------|------------------|------|
| `SOUL.md` | 不会报错；它只是记忆/人设来源之一，缺失时加载器跳过。不会自动生成。 | 需要人设就提供；不需要可以完全省略。 |
| `BOOTSTRAP.md` | 启动不会失败；`BootstrapMiddleware` 发现文件不存在时记录 warning 并跳过注入。 | 正常创建流程会用内置模板**自动补一个**；不想走通用 onboarding 时，提供一个**空文件**。 |

实测（Octop 1.0.2b9）：

- 专家只有 `manifest.json` + `AGENTS.md` + `SKILL.md`，没有 `SOUL.md`、没有 `BOOTSTRAP.md`：Agent 正常创建并进入 `running`；工作区里 `SOUL.md` 不存在，`BOOTSTRAP.md` 被自动生成（约 1.1 KB 的内置引导）。
- 专家提供 **0 字节** 的 `BOOTSTRAP.md`：Agent 正常启动，`BOOTSTRAP.md` 保持空文件，不会注入通用引导。

两个容易忽略的点：

1. **首次对话的人设/记忆加载**：没有 `.bootstrapped` 标记时，Octop 会先按 onboarding 处理，首轮不预加载 `system_prompt` 和记忆文件；首轮产生非空回复后才会写入 `.bootstrapped` 并重新加载。若希望 `SOUL.md` 从第一轮就生效，可以在专家模板里预置空的 `.bootstrapped`；它会随模板种到工作区的 `.octop/.bootstrapped`（实测 Agent 正常启动）。
2. **不要在别的文件里引用不存在的文件**：如果省略 `SOUL.md`，就不要在 `BOOTSTRAP.md` / `AGENTS.md` 里写“先读 SOUL.md”。否则模型会去读一个不存在的文件。

`manifest.json` 的 `prompt_files` 只是控制台预览元数据；列出不存在的文件不会导致启动失败，预览时会跳过。

### 5.1.2 用 Skill 指导 coding agent 写专家

仓库提供两个可直接加载的 Skill：

```text
skills/octop-expert-builder/SKILL.md
skills/octop-expert-packager/SKILL.md
```

- `octop-expert-builder`：从零设计专家。
- `octop-expert-packager`：用户已经提供 `AGENTS.md` 和 `SKILL.md` 时，先审计源文件，再补齐 `manifest.json`、`skills/`、`BOOTSTRAP.md`、`.bootstrapped`，并生成构建报告。

`octop-expert-builder` 的资源：

| 资源 | 用途 |
|------|------|
| `references/manifest-schema.md` | `manifest.json` 全字段说明、默认值、UI 消费位置和不能做的事 |
| `references/authoring-patterns.md` | 三层职责划分、workspace skill 写法、bootstrap/memory 模型 |
| `assets/expert-template/` | 可复制的专家骨架 |
| `scripts/validate_expert.py` | 结构、双语字段、`quick_prompts`、`task_examples`、skill frontmatter 校验 |

`octop-expert-packager` 的资源：

| 资源 | 用途 |
|------|------|
| `references/skill-runtime.md` | skill 从源文件到实例发现、系统提示词注入、调用和验收的完整机制 |
| `references/intake-audit.md` | 已有 `AGENTS.md` / `SKILL.md` 的审计清单、问题分级和修改边界 |
| `references/metadata-inference.md` | 从用户内容推断 `label`、`description`、quick prompts、task examples |
| `assets/build.example.json` | 装配配置示例 |
| `scripts/package_expert.py` | 复制源文件、补 frontmatter、校验 skill slug、生成 manifest 和构建报告 |
| `scripts/validate_expert.py` | 装配后的结构校验 |

从零创建：

```bash
cp -R skills/octop-expert-builder/assets/expert-template /tmp/my-expert
python3 skills/octop-expert-builder/scripts/validate_expert.py /tmp/my-expert
```

把目录改成专家 ID，替换所有 `<...>` 占位符后再校验。详细字段语义见 `references/manifest-schema.md`。

基于用户已有源文件打包：

```bash
cp skills/octop-expert-packager/assets/build.example.json /tmp/build.json
# 编辑 build.json：填写 manifest、sources.agents、sources.skills
python3 skills/octop-expert-packager/scripts/package_expert.py \
  --config /tmp/build.json --out /tmp/<expert-id>
```

构建报告写到 `/tmp/<expert-id>.build-report.json`，包含源文件哈希、自动补全内容和校验结果。

打包 Skill 到构建报告为止；`from-expert`、`agent start` 和工作区验收由用户手动执行。`AGENTS.md` 只按 skill 名称路由，不写死路径；打包器不再做路径字符串替换。

### 5.2 安装位置

自定义专家放在：

```text
${OCTOP_HOME:-$HOME/.octop}/expert_market/<expert-id>/
```

Docker：

```text
/data/.octop/expert_market/<expert-id>/
```

目录名建议与 `manifest.json` 的 `id` 一致，避免 `from-expert` 时找不到。

### 5.3 创建 Agent

```bash
octop agent from-expert <expert-id> --name "<显示名>" --user admin
```

输出：

```json
{
  "agent_id": "<generated-id>",
  "name": "CLI 部署教练"
}
```

### 5.4 启动后才会种入工作区

`from-expert` 使用 `defer_bootstrap=True` 创建 Agent 行；模板文件在 Agent 启动时才复制到工作区：

```bash
octop agent start <AGENT_ID> --user admin
```

种入后的关键路径：`AGENTS.md` 在工作区根目录，技能在 `.octop/skills/<slug>/SKILL.md`，欢迎元数据在 `.octop/manifest.json`。

然后验证：

```bash
ls -la ~/.octop/agents/<AGENT_ID>/
find ~/.octop/agents/<AGENT_ID>/.octop/skills -name SKILL.md
```

### 5.5 更新专家

1. 修改 `expert_market/<expert-id>/` 下的文件；
2. 新建一个 Agent（推荐，最干净）：

```bash
octop agent from-expert <expert-id> --name "<新名字>" --user admin
```

3. 或把文件直接复制到已有 Agent 工作区，再 `octop agent reload <AGENT_ID>`。

注意：直接改工作区不会反向修改 `expert_market` 模板；下次新建 Agent 仍使用模板中的旧内容。

### 5.6 替代方式：直接写入 Agent 工作区

如果不想使用 `expert_market`，也可以先创建普通 Agent，再把文件放进它的工作区。适合临时实验或调试：

```bash
octop agent create my-agent --user admin
octop --json agent list        # 找到 <AGENT_ID>
octop agent start <AGENT_ID> --user admin

cp examples/cli-deploy-tutor/AGENTS.md ~/.octop/agents/<AGENT_ID>/AGENTS.md
mkdir -p ~/.octop/agents/<AGENT_ID>/.octop/skills
cp -a examples/cli-deploy-tutor/skills/* ~/.octop/agents/<AGENT_ID>/.octop/skills/
cp examples/cli-deploy-tutor/manifest.json ~/.octop/agents/<AGENT_ID>/.octop/manifest.json

octop agent reload <AGENT_ID> --user admin
```

注意：

- 这种方式不会把 `template_name` 写成专家 ID；
- 直接覆盖工作区文件前先备份；
- 新建 Agent 不会自动继承这些手工复制的内容。

### 5.7 删除专家

删除 `expert_market/<expert-id>/` 只影响以后新建 Agent，不会自动删除已经创建的 Agent 及其工作区。

```bash
octop agent delete <AGENT_ID> --yes
```

会同时删除该 Agent 的工作区，执行前先确认。

---

## 6. 部署验收

### 6.1 一键验收

```bash
bash scripts/verify-deployment.sh --url http://127.0.0.1:8088
bash scripts/verify-deployment.sh --container octop --url http://127.0.0.1:8088
```

### 6.2 手动验收表

| 项目 | 命令 | 通过标准 |
|------|------|----------|
| 版本 | `octop --version` | `octop v1.0.2b9` |
| 健康 | `curl -sS http://127.0.0.1:8088/api/health` | `ok:true`、`db:true` |
| 管理员 | `octop user list` | 存在 `admin` |
| 数据库 | `ls -lh ~/.octop/octop.db` | 文件存在且非空 |
| Provider | `octop provider list` | 至少一个启用项 |
| 模型 | `octop models list` | 至少一个可用模型 |
| 默认模型 | `octop models active` | `provider / model` |
| Agent | `octop --json agent list` | 目标 Agent 存在 |
| 专家文件 | `ls ~/.octop/agents/<id>/AGENTS.md` | 文件存在 |
| 技能文件 | `find ~/.octop/agents/<id>/.octop/skills -name SKILL.md` | 至少一个 |
| 对话 | `octop chats send "hello" --agent <id>` | 返回模型回复 |
| 备份 | `octop backup create` | 归档非空，路径出现在输出中 |

Docker 场景把 `~/.octop` 换成 `/data/.octop`，并在命令前加 `docker exec <container>`。

### 6.3 备份与恢复

创建备份（不指定 `-o`，归档会写入 `~/.octop/backups/`）：

```bash
octop backup create
```

输出示例：

```text
wrote /home/<user>/.octop/backups/octop-backup-20261017T145337Z.tar.gz (401287 bytes)
```

默认包含数据库、配置、Agent 工作区、技能包、插件和知识库文件，但**不包含聊天记录**；需要聊天历史时加 `--include-chats`。

容器内：

```bash
docker exec octop octop backup create
docker cp octop:/data/.octop/backups/octop-backup-20261017T145337Z.tar.gz ./
```

> 在容器里不要把 `-o` 指向 `/data`：命令会先在 `/tmp` 生成归档，再尝试跨文件系统 `rename`，可能报 `Invalid cross-device link`。使用默认输出目录最稳。

恢复（会覆盖当前数据）：

```bash
octop service stop
octop backup restore ~/.octop/backups/<archive>.tar.gz --yes
octop service start
```

容器：

```bash
docker stop octop
docker cp ./<archive>.tar.gz octop:/data/.octop/
docker run --rm \
  -v octop-data:/data/.octop \
  -e HOME=/data \
  octop:v1.0.2b9 \
  octop backup restore /data/.octop/<archive>.tar.gz --yes
docker start octop
```

用一次性容器执行恢复，可以保证恢复期间没有服务进程写数据库。

---

## 7. 日常运维命令速查

```bash
# 版本与健康
octop --version
curl -sS http://127.0.0.1:8088/api/health

# 用户
octop user list
octop user create alice --role user
octop user passwd alice

# 模型
octop provider list
octop models list
octop models active
octop provider test <PROVIDER_ID> --model <MODEL_ID>

# Agent
octop agent list
octop agent start <AGENT_ID> --user admin
octop agent stop <AGENT_ID> --user admin
octop agent reload <AGENT_ID> --user admin

# 技能
octop skills list --agent <AGENT_ID>

# 备份
octop backup create
octop backup auto status

# 管理概览与审计
octop admin overview
octop admin audit --limit 50

# 服务
octop service status
octop service restart
```

容器场景统一加前缀：

```bash
docker exec -it octop octop <subcommand>
```

---

## 8. 故障排查

### 8.1 服务起不来

```bash
docker logs --tail 200 octop
tail -n 200 ~/.octop/logs/octop.log
ss -ltnp | grep ":8088 "
```

常见原因：

- 端口被占用；
- 数据目录不可写；
- 数据库文件损坏；
- 挂载路径不是 `/data/.octop`；
- PostgreSQL DSN 错误。

### 8.2 健康检查一直 `starting`

- 首次启动要执行迁移、加载专家与子智能体目录，可能需要 30–90 秒；
- 查看应用日志最后 50 行；
- 确认数据库可读；
- 确认 `OCTOP_PORT` 与 `-p` 一致。

### 8.3 `octop init` 报目录非空

```text
error: /home/<user>/.octop already exists and is not empty. Use --force to reset.
```

不要直接加 `--force`。先确认：

```bash
ls -la ~/.octop
ls -lh ~/.octop/octop.db
octop user list
```

如果只是 `octop.db` 已存在，说明已经初始化过，直接 `octop run` 或 `octop service start` 即可。

### 8.4 登录失败

```bash
octop user list
octop user passwd <username>
octop user role <username> admin
```

容器自动创建的初始密码在：

```bash
docker exec octop cat /data/.octop/credential.txt
```

### 8.5 Agent 不回复

按顺序检查：

```bash
octop models list
octop models active
octop provider list
octop provider test <PROVIDER_ID> --model <MODEL_ID>
octop agent list
```

- 没有模型 → 配置 Provider；
- 有模型但测试失败 → API Key / Base URL / 网络；
- Agent 未启动 → `octop agent start <id> --user admin`；
- Agent 启动失败 → 查看 `~/.octop/logs/octop.log`。

### 8.6 `from-expert` 报 not found

检查：

```bash
ls -la "${OCTOP_HOME:-$HOME/.octop}/expert_market/<expert-id>/manifest.json"
python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' \
  "${OCTOP_HOME:-$HOME/.octop}/expert_market/<expert-id>/manifest.json"
```

确认：

- 目录层级是 `expert_market/<id>/manifest.json`；
- `manifest.json` 的 `id` 与命令里的 `<expert-id>` 一致；
- `manifest.json` 是合法 JSON。

### 8.7 内置专家列表里没有自定义专家

`octop agent experts` 和 Web 的“内置专家”列表只展示内置模板。自定义专家位于 `expert_market`，用 `from-expert <id>` 直接创建即可。不要用“内置列表里没有”判断安装失败。

### 8.8 文件描述符不足

Docker：

```bash
docker run ... --ulimit nofile=65535:65535 ...
```

原生：

```bash
octop service restart
```

服务启动时会写入 systemd drop-in，并在日志中打印实际 soft/hard limit。

### 8.9 容器重建后配置丢失

检查：

```bash
docker inspect octop --format '{{json .Mounts}}'
```

必须存在：

```text
Destination: /data/.octop
```

否则数据库和 Agent 工作区都写在容器可写层，重建即丢失。

### 8.10 绑定目录权限异常

镜像默认以 root 运行。两种处理：

- 用命名卷，避免宿主机权限问题；
- 或部署后调整宿主目录属主：

```bash
sudo chown -R "$USER":"$USER" /srv/octop
```

调整前确认容器仍能写入；如果容器以非 root 运行，属主应与之匹配。

---

## 9. 命令速查表

| 目标 | 命令 |
|------|------|
| 安装 | `curl -fsSL .../install.sh \| bash` |
| 初始化 | `octop init --yes --admin-username admin --admin-password '...'` |
| 前台运行 | `octop run --host 0.0.0.0 --port 8088` |
| 系统服务 | `octop service start --host 0.0.0.0 --port 8088` |
| 服务状态 | `octop service status` |
| 创建 Provider | `octop provider create --name X --kind openai --base-url URL --api-key KEY --models JSON` |
| 设置默认模型 | `octop models active --provider X --model Y` |
| 创建 Agent | `octop agent create NAME --user admin` |
| 从专家创建 | `octop agent from-expert EXPERT_ID --name NAME --user admin` |
| 启动 Agent | `octop agent start AGENT_ID --user admin` |
| 对话 | `octop chats send "..." --agent AGENT_ID` |
| 技能列表 | `octop skills list --agent AGENT_ID` |
| 备份 | `octop backup create` |
| Docker 运行 | `docker run -d --name octop -p 8088:8088 -v octop-data:/data/.octop -e HOME=/data octop:v1.0.2b9` |
| 容器内 CLI | `docker exec -it octop octop ...` |

---

## 10. Windows 入口

Windows 原生部署使用：

```powershell
irm https://finnie-1258344699.cos.ap-guangzhou.myqcloud.com/octop/install.ps1 | iex
```

或下载 `install.bat` 后运行。安装完成后同样使用 `octop init`、`octop run`、`octop service start`。本文的 Docker CLI 路线在 Windows 上同样适用。

---

## 11. 最小可复现实验（建议按顺序执行）

如果你只想用最短路径验证自己已经学会，按下面做：

```bash
# 1. 启动容器
docker run -d \
  --name octop-lab \
  --ulimit nofile=65535:65535 \
  -p 18088:18088 \
  -v octop-lab-data:/data/.octop \
  -e HOME=/data \
  -e OCTOP_PORT=18088 \
  -e OCTOP_DEFAULT_PASSWORD='OctopLab123' \
  octop:v1.0.2b9

# 2. 等待并验证
sleep 30
curl -sS http://127.0.0.1:18088/api/health

# 3. 查看凭据
docker exec octop-lab cat /data/.octop/credential.txt

# 4. 安装示例专家
docker exec octop-lab mkdir -p /data/.octop/expert_market
docker cp examples/cli-deploy-tutor octop-lab:/data/.octop/expert_market/cli-deploy-tutor
docker exec octop-lab octop agent from-expert cli-deploy-tutor --name "CLI 部署教练" --user admin

# 5. 查看 Agent
docker exec octop-lab octop --json agent list

# 6. 验收
bash scripts/verify-deployment.sh --container octop-lab --url http://127.0.0.1:18088
```

实验结束后清理：

```bash
docker stop octop-lab
docker rm octop-lab
docker volume rm octop-lab-data   # 仅在确认不再需要数据时执行
```
