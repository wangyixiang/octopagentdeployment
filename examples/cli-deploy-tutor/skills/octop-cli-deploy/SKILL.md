---
name: octop-cli-deploy
description: Deploy Octop from the command line, either natively on a host or with the prebuilt Docker image. Use when the user wants step-by-step installation, bootstrap, service setup, model provider configuration, or expert installation with copy-paste commands and verification points.
argument-hint: "[native|docker] [version] [port]"
---

# Octop 命令行部署

用命令行把 Octop 从零部署到可用状态。默认以 **Octop 1.0.2b9** 为基准；如果用户使用其他版本，先确认命令是否仍然适用。

## 输入

开始前收集这些值，并替换下面命令中的占位符：

| 占位符 | 含义 | 示例 |
|--------|------|------|
| `<VERSION>` | 镜像 / 软件版本 | `1.0.2b9` |
| `<PORT>` | HTTP 端口 | `8088` |
| `<DATA_DIR>` | 宿主机数据目录 | `/srv/octop` |
| `<ADMIN_USER>` | 管理员用户名 | `admin` |
| `<ADMIN_PASSWORD>` | 管理员密码 | 至少 8 位，含字母和数字 |
| `<PROVIDER_NAME>` | Provider 名称 | `deepseek` |
| `<MODEL_ID>` | 模型 ID | `deepseek-chat` |

## 第一步：选择部署形态

```text
用户已经有 octop 镜像，或希望隔离依赖 / 方便回滚？
├── 是 → 路线 B：Docker CLI
└── 否 → 路线 A：宿主机原生 CLI
```

- **路线 A**：适合单机长期运行、希望用 systemd / launchd 管理、需要直接访问宿主机文件与本地 Ollama 的场景。
- **路线 B**：适合已有 Docker、需要固定镜像版本、希望数据卷与运行环境隔离的场景。
- 两条路线都通过同一个 `octop` CLI 完成初始化、模型配置和 Agent 管理。

---

# 路线 A：宿主机原生 CLI

## A1. 安装

### A1.1 一键安装（推荐）

```bash
curl -fsSL https://finnie-1258344699.cos.ap-guangzhou.myqcloud.com/octop/install.sh | bash
```

安装脚本会：

- 在 `~/.octop/venv` 创建隔离的 Python 3.12 环境；
- 把 `octop` 链接到 PATH；
- 不改动系统 Python。

安装后重开终端，或执行：

```bash
source ~/.bashrc    # Bash
# source ~/.zshrc   # Zsh
octop --version
```

预期输出形如：

```text
octop v1.0.2b9
```

### A1.2 从源码安装

在 Octop 仓库根目录执行：

```bash
bash scripts/install.sh --from-source .
```

或者用 uv 直接跑开发环境：

```bash
uv sync --extra local-embedding
uv run octop --version
```

### A1.3 从 PyPI 安装

适合已经自行管理 Python 环境的用户：

```bash
pip install octop
octop --version
```

国内网络可加镜像：

```bash
pip install octop -i https://mirrors.cloud.tencent.com/pypi/simple
```

### A1.4 自定义安装目录

```bash
export OCTOP_HOME=/srv/octop
curl -fsSL https://finnie-1258344699.cos.ap-guangzhou.myqcloud.com/octop/install.sh | bash
```

后续所有 CLI 命令都要在同一个 `OCTOP_HOME` 下执行；否则会读写不同的数据库。

## A2. 初始化

### A2.1 交互式初始化

```bash
octop init
```

按提示输入管理员用户名和密码。密码策略：

- 至少 8 位；
- 同时包含字母和数字；
- 不能是常见弱密码。

### A2.2 非交互式初始化（适合脚本）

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

预期输出：

```text
✅ Octop bootstrapped at /home/<user>/.octop
   admin user: admin
   next: `octop run` (optional: `octop agent use <id>` to pin default agent)
```

### A2.3 初始化做了什么

- 创建 `~/.octop/`；
- 创建 SQLite 数据库 `~/.octop/octop.db`；
- 执行数据库迁移；
- 生成 JWT 密钥；
- 创建第一个管理员；
- 播种内置插件到 `~/.octop/plugins/`。

### A2.4 危险操作

```bash
octop init --force --yes
```

会**删除整个 `~/.octop`**（数据库、Agent 工作区、配置、插件）。除非用户明确要求重置，否则不要执行。

## A3. 启动

### A3.1 前台运行（调试 / 首次验证）

```bash
octop run --host 0.0.0.0 --port 8088
```

默认只监听 `127.0.0.1:8088`；需要远程访问时才用 `0.0.0.0`，并自行配置防火墙或反向代理。

另开一个终端验证：

```bash
curl -sS http://127.0.0.1:8088/api/health
```

预期：

```json
{"ok":true,"started_at":1792248306,"db":true,"users_loaded":1,"agents_running":0}
```

### A3.2 注册为系统服务（长期运行）

```bash
octop service start --host 0.0.0.0 --port 8088
```

行为：

- Linux 使用 systemd；macOS 使用 launchd；
- root 安装 system 级 unit，普通用户安装 user 级 unit；
- 自动写入 `LimitNOFILE=65535` 的 drop-in；
- 启动后探测 `/api/health` 并打印结果。

常用命令：

```bash
octop service status
octop service restart
octop service stop
```

普通用户的 user 级服务如果需要在退出登录后继续运行，执行：

```bash
sudo loginctl enable-linger "$USER"
```

### A3.3 查看日志

```bash
tail -n 100 ~/.octop/logs/octop.log
# systemd user scope
journalctl --user -u octop -n 100 --no-pager
# systemd system scope
sudo journalctl -u octop -n 100 --no-pager
```

## A4. 配置模型

没有可用模型时，Agent 可以创建，但无法正常对话。先配置 Provider 和默认模型。

### A4.1 交互式配置（推荐第一次使用）

```bash
octop models config
```

按提示选择预设、填写 API Key、测试连通性、选择默认模型。

### A4.2 非交互式配置

以 OpenAI 兼容接口为例：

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
octop models list
```

`kind` 的常用取值：

| kind | 适用场景 |
|------|----------|
| `openai` | OpenAI 官方，以及绝大多数 OpenAI 兼容接口 |
| `anthropic` | Anthropic Claude |
| `gemini` | Google Gemini |
| `ollama` | 本地 Ollama |
| `azure` | Azure OpenAI |

注意：`provider create` 的 JSON 输出会包含 API Key。不要把该输出直接贴到公开日志或聊天记录里。

### A4.3 测试 Provider

```bash
octop provider list
octop provider test <PROVIDER_ID> --model <MODEL_ID>
```

预期：

```text
ok (123 ms)
```

### A4.4 本地 Ollama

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

`ollama-list` / `ollama-pull` 需要 `octop run` 正在运行。

## A5. 创建 Agent

### A5.1 从空白模板创建

```bash
octop agent create my-agent --user admin
```

### A5.2 从内置专家创建

```bash
octop agent experts
octop agent from-expert engineering --name "工程专家" --user admin
```

### A5.3 从自定义专家创建

先把专家目录放到 `~/.octop/expert_market/<expert-id>/`，再执行：

```bash
octop agent from-expert cli-deploy-tutor --name "CLI 部署教练" --user admin
```

### A5.4 启动并固定 Agent

```bash
octop --json agent list
octop agent start <AGENT_ID> --user admin
octop agent use <AGENT_ID>
```

### A5.5 与 Agent 对话

```bash
octop chats send "你好，介绍一下你能做什么" --agent <AGENT_ID>
```

首次对话会触发模型调用；如果报模型错误，回到 A4 检查 Provider 和默认模型。

## A6. 用户管理

```bash
octop user list
octop user create alice --role user --display-name "Alice"
octop user role alice admin
octop user passwd alice
octop user disable alice
```

---

# 路线 B：Docker CLI

以下命令以已构建好的镜像 `octop:v1.0.2b9` 为例；如果标签不同，替换即可。

## B1. 确认镜像

```bash
docker image inspect octop:v1.0.2b9 --format '{{.Id}} {{.RepoTags}}'
docker run --rm octop:v1.0.2b9 octop --version
```

预期：

```text
octop v1.0.2b9
```

## B2. 启动容器

### B2.1 推荐：命名卷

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

### B2.2 绑定宿主机目录

```bash
sudo mkdir -p /srv/octop
sudo chown -R 0:0 /srv/octop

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

镜像默认以 root 运行，绑定目录会被写成 root 所有；如果宿主机用户需要直接编辑，部署后调整属主。

### B2.3 修改端口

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

### B2.4 连接宿主机上的 Ollama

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

然后在容器内把 Provider 的 `base-url` 配成 `http://host.docker.internal:11434/v1`。

## B3. 首次启动与凭据

```bash
docker logs -f octop
```

设置合格密码时，入口脚本会自动执行 `octop init`，并写入：

```bash
docker exec octop cat /data/.octop/credential.txt
```

没有设置密码，或密码未通过策略时，不会自动建管理员，而是启动设置向导：

```bash
docker exec octop cat /data/.octop/octop-login.txt
```

打开 `http://<host>:8088`，用向导口令完成管理员设置。

## B4. 健康检查

```bash
curl -sS http://127.0.0.1:8088/api/health
docker inspect --format '{{.State.Health.Status}}' octop
```

预期健康状态最终为 `healthy`。

## B5. 在容器内使用 CLI

容器已经设置 `HOME=/data`，因此 CLI 默认读写 `/data/.octop`：

```bash
docker exec -it octop octop --version
docker exec -it octop octop user list
docker exec -it octop octop agent list
```

配置模型：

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

创建 Agent：

```bash
docker exec -it octop octop agent create my-agent --user admin
docker exec -it octop octop --json agent list
```

## B6. 安装自定义专家

先把专家目录复制进数据卷，再用 CLI 创建 Agent：

```bash
docker exec octop mkdir -p /data/.octop/expert_market
docker cp examples/cli-deploy-tutor octop:/data/.octop/expert_market/cli-deploy-tutor
docker exec octop octop agent from-expert cli-deploy-tutor --name "CLI 部署教练" --user admin
```

`from-expert` 使用**新启动的嵌入式服务**扫描 `expert_market`，所以不需要重启主容器就能创建 Agent。`octop agent experts` 和 Web 的“内置专家”列表只展示内置模板；不要用它们判断自定义专家是否安装成功。

## B7. 数据持久化与备份

命名卷方式：

```bash
docker volume inspect octop-data
```

在容器内创建备份：

```bash
docker exec octop octop backup create
docker exec octop ls -lh /data/.octop/backups/
docker cp octop:/data/.octop/backups/<archive-name>.tar.gz ./
```

在容器内不要把 `-o` 指向 `/data`：归档先在 `/tmp` 生成，跨文件系统移动可能报 `Invalid cross-device link`。使用默认输出目录。

恢复前先停止服务，避免数据库写入：

```bash
docker stop octop
docker cp ./manual-2026-10-17.tar.gz octop:/data/.octop/backups/
docker start octop
docker exec octop octop backup restore /data/.octop/backups/manual-2026-10-17.tar.gz --yes
```

恢复是破坏性操作，必须先确认备份文件与目标实例。

## B8. 升级与回滚

升级：

```bash
docker pull octop:v1.0.2b9
docker stop octop
docker rm octop
docker run -d ... octop:v1.0.2b9
```

只要数据卷不变（`octop-data:/data/.octop`），数据库、Agent 工作区和配置都会保留。

回滚：用同样的 `docker run` 命令换回旧标签。回滚前先备份，并确认新版本没有执行不可逆的数据库迁移。

## B9. 常用运维

```bash
docker logs -f octop
docker exec -it octop octop --version
docker exec -it octop octop admin overview
docker exec -it octop octop backup auto status
docker stats octop
docker stop octop
docker start octop
```

删除容器但保留数据：

```bash
docker rm octop
```

删除容器和数据卷（不可恢复）：

```bash
docker rm -v octop
```

---

# 通用验收清单

部署完成后逐项确认：

| 检查项 | 命令 | 成功标志 |
|--------|------|----------|
| 版本 | `octop --version` | `octop v1.0.2b9` |
| 健康 | `curl -sS http://127.0.0.1:8088/api/health` | `"ok":true` 且 `"db":true` |
| 管理员 | `octop user list` | 存在 `admin` |
| 数据库 | `ls -l ~/.octop/octop.db` | 文件存在且非空 |
| 模型 | `octop models list` | 至少一行可用模型 |
| 默认模型 | `octop models active` | `provider / model` |
| Agent | `octop --json agent list` | 目标 Agent 存在 |
| 专家文件 | `ls ~/.octop/agents/<id>/AGENTS.md` | 文件存在 |
| 技能文件 | `find ~/.octop/agents/<id>/.octop/skills -name SKILL.md` | 至少一个 `SKILL.md` |

容器内把 `~/.octop` 换成 `/data/.octop`，并在命令前加 `docker exec octop`。

# 常见故障

| 现象 | 最可能原因 | 检查 / 处理 |
|------|------------|-------------|
| `curl` 连接被重置 | 服务仍在启动 | 等 30-90 秒，`docker logs` 或 `tail ~/.octop/logs/octop.log` |
| `octop init` 报目录非空 | 已有初始化数据 | 不要直接 `--force`；先备份，确认是否应复用 |
| 登录失败 | 密码策略 / 账号被禁用 | `octop user list`；`octop user passwd <user>` |
| Agent 无回复 | 没有可用模型 | `octop models list`；`octop models active`；`octop provider test` |
| `from-expert` 报 not found | 专家目录层级不对 | 确认 `expert_market/<id>/manifest.json` 存在，且 `id` 与目录名一致 |
| 专家没出现在 `agent experts` | 正常现象：该命令只列内置模板 | 用 `from-expert <id>` 验证；能创建 Agent 即安装成功 |
| 文件描述符不足 | 未设置 nofile | Docker 加 `--ulimit nofile=65535:65535`；原生服务用 `octop service restart` 写入 drop-in |
| 容器重建后配置丢失 | 没有挂载 `/data/.octop` | 检查 `-v`；数据必须落在 `/data/.octop` |
| 绑定宿主机目录后权限异常 | 容器 root 写入 | 使用命名卷，或调整宿主机目录属主 |

# 不要做的事

- 不要在未备份时执行 `octop init --force`。
- 不要把 `OCTOP_DEFAULT_PASSWORD` 或 API Key 写进仓库、脚本或聊天记录。
- 不要用 `docker rm -v` 清理容器，除非确认数据卷可以删除。
- 不要在服务运行中直接恢复备份。
- 不要假设 `octop agent experts` 会列出 `expert_market` 中的自定义专家；该命令只列出内置模板，自定义专家用 `from-expert <id>` 直接创建。
