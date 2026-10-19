# Octop 部署学习包

围绕 [TencentCloud/Octop](https://github.com/TencentCloud/Octop) 的命令行部署资料与示例专家。

本仓库解决三个问题：

1. **怎么用命令行部署 Octop**：宿主机原生 CLI 和 Docker CLI 两条完整路线。
2. **怎么开发并安装一个专家**：用 `AGENTS.md` + `SKILL.md` 组织，能通过 CLI 创建 Agent。
3. **怎么确认部署成功**：健康检查、模型、Agent、专家文件、备份逐项验收。

## 文档

| 文档 | 内容 |
|------|------|
| [docs/deployment-cli.md](docs/deployment-cli.md) | **主线**：命令行部署完全指南（原生 + Docker CLI，含命令、预期输出、排障） |
| [docs/deployment-other-methods.md](docs/deployment-other-methods.md) | 其他部署方式速览（Compose、GHCR、桌面端、fnOS、云镜像、源码） |
| [docs/verification-log.md](docs/verification-log.md) | 本次在 `octop:v1.0.2b9` 上的实际验证记录 |
| [examples/cli-deploy-tutor/README.md](examples/cli-deploy-tutor/README.md) | 示例专家说明与安装方法 |

## 专家开发 Skill

仓库提供两个互补的 Skill：

| Skill | 适用场景 | 入口 |
|---|---|---|
| `octop-expert-builder` | 从零设计一个 Octop 专家 | [`SKILL.md`](skills/octop-expert-builder/SKILL.md) |
| `octop-expert-packager` | 用户已提供 `AGENTS.md` + `SKILL.md`，需要审计、规范化并打包 | [`SKILL.md`](skills/octop-expert-packager/SKILL.md) |

`octop-expert-packager` 会保留用户原文，只补齐 Octop 包装层，并生成
`<expert-id>.build-report.json`，记录源文件哈希、审计发现、自动补全内容、
skill 结构校验和构建结果。安装与冒烟测试默认由用户手动执行。

安装到当前用户的技能目录：

```bash
mkdir -p "$HOME/.agents/skills"
ln -sfn "$PWD/skills/octop-expert-builder" \
  "$HOME/.agents/skills/octop-expert-builder"
ln -sfn "$PWD/skills/octop-expert-packager" \
  "$HOME/.agents/skills/octop-expert-packager"
```

校验一个专家目录：

```bash
python3 skills/octop-expert-builder/scripts/validate_expert.py examples/cli-deploy-tutor
```

打包用户已有源文件：

```bash
python3 skills/octop-expert-packager/scripts/package_expert.py \
  --config /tmp/build.json --out /tmp/<expert-id>
```

## 示例专家

`examples/cli-deploy-tutor/` 是一个“命令行部署教练”专家：

```text
examples/cli-deploy-tutor/
├── manifest.json
├── SOUL.md
├── AGENTS.md
├── BOOTSTRAP.md
├── skills/
│   ├── octop-cli-deploy/SKILL.md
│   └── octop-deploy-verify/SKILL.md
└── scripts/verify-octop.sh
```

- `AGENTS.md`：先问什么、按什么阶段推进、哪些操作必须先确认、如何交付验收结果。
- `SKILL.md`：原生 / Docker CLI 的具体部署流程，以及部署后的验收流程。
- `manifest.json`：专家 ID、名称、欢迎语、快捷提示。

## 快速开始

### 已有镜像：Docker CLI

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

curl -sS http://127.0.0.1:8088/api/health
docker exec octop cat /data/.octop/credential.txt
```

### 安装示例专家

```bash
# 容器
bash scripts/install-example-expert.sh --container octop --create-agent --user admin

# 宿主机原生
bash scripts/install-example-expert.sh --create-agent --user admin
```

### 验收

```bash
# 容器
bash scripts/verify-deployment.sh --container octop --url http://127.0.0.1:8088

# 宿主机
bash scripts/verify-deployment.sh --url http://127.0.0.1:8088
```

## 脚本

| 脚本 | 作用 |
|------|------|
| `scripts/install-example-expert.sh` | 把示例专家复制到 `expert_market/`，可选创建 Agent |
| `scripts/verify-deployment.sh` | 检查版本、健康、用户、Provider、模型、Agent |
| `examples/cli-deploy-tutor/scripts/verify-octop.sh` | 专家工作区内的验收脚本 |

## 学习路径

1. 读 `docs/deployment-cli.md` 第 2 节，确认部署形态与前置条件。
2. 按第 3 节（原生）或第 4 节（Docker）完成安装、初始化、启动。
3. 配置 Provider 和默认模型，确保 `octop models list` 有输出。
4. 安装 `examples/cli-deploy-tutor`，用 `octop agent from-expert` 创建 Agent。
5. 运行验收脚本，逐项确认版本、健康、管理员、模型、Agent、专家文件。

## 验证基线

- Octop 版本：`1.0.2b9`
- 镜像：`octop:v1.0.2b9`
- 验证日期：2026-10-17
- 已验证：原生 `octop init` / `octop run`、容器 `/api/health`、`octop user list`、`octop provider create`、`octop models active`、`octop models list`、`octop agent from-expert`、`octop agent start`、`octop skills list`、`octop backup create`、`octop backup restore`、容器内 CLI 调用

> 上游 `docs/cli.md` 中个别命令（例如 `octop user login`）在 1.0.2b9 的实际 CLI 中不存在。以目标环境里的 `octop <cmd> --help` 为准。
