---
name: octop-deploy-verify
description: Verify an Octop deployment end to end. Use after native or Docker CLI installation to check version, health endpoint, database, admin user, model provider, agent state, expert workspace seeding, and backup readiness.
argument-hint: "[base-url] [container-name]"
---

# Octop 部署验收

部署完成不等于部署成功。按本技能逐项取证，只有所有检查都通过才算完成。

## 验收原则

- **先只读，后写入**：先查版本、健康、列表；不要一上来就创建或删除对象。
- **每条结论都有命令输出**：不能凭“日志看起来正常”判断成功。
- **区分宿主机与容器**：容器内路径以 `/data/.octop` 为准，命令前加 `docker exec <container>`。
- **失败先定位再修**：记录失败命令、退出码、关键日志，再给修复方案。

## 一键验收脚本

专家工作区内自带脚本：

```bash
bash scripts/verify-octop.sh http://127.0.0.1:8088
```

它会检查：

1. `octop --version`
2. `GET /api/health`
3. `octop user list`
4. `octop models list`
5. `octop models active`
6. `octop --json agent list`

脚本失败时会以非零状态退出。逐项排查下面的检查。

## 1. 版本

```bash
octop --version
```

期望：与目标版本一致，例如 `octop v1.0.2b9`。

容器：

```bash
docker exec octop octop --version
```

## 2. 健康检查

```bash
curl -sS http://127.0.0.1:8088/api/health
```

期望：

```json
{"ok":true,"started_at":1792248306,"db":true,"users_loaded":1,"agents_running":0}
```

判定：

- `ok:true`：HTTP 服务已就绪；
- `db:true`：数据库可读；
- `users_loaded`：已加载用户数，至少为 1；
- `agents_running`：当前运行中的 Agent 数，可以为 0。

如果连接被重置，先等待启动完成，再查日志：

```bash
docker logs --tail 100 octop
tail -n 100 ~/.octop/logs/octop.log
```

## 3. 数据库

宿主机：

```bash
ls -lh ~/.octop/octop.db
```

容器：

```bash
docker exec octop ls -lh /data/.octop/octop.db
```

期望：文件存在且大小大于 0。使用 PostgreSQL 时，检查 `octop admin overview` 是否能正常返回。

## 4. 管理员

```bash
octop user list
```

期望：存在目标管理员，例如：

```text
id  username  email  role   disabled
1   admin     -      admin  False
```

容器：

```bash
docker exec octop octop user list
```

## 5. 模型与 Provider

```bash
octop provider list
octop models list
octop models active
```

判定：

- `provider list` 至少有一个启用的 Provider；
- `models list` 至少有一个可用模型；
- `models active` 输出 `provider / model`，不是 “unset”。

连通性测试：

```bash
octop provider test <PROVIDER_ID> --model <MODEL_ID>
```

期望：`ok (<latency> ms)`。

## 6. Agent

```bash
octop --json agent list
octop agent list
```

期望：目标 Agent 存在，`template_name` 与专家 ID 一致（例如 `cli-deploy-tutor`），状态符合预期。

启动 Agent：

```bash
octop agent start <AGENT_ID> --user admin
octop agent list
```

## 7. 专家文件已种入工作区

宿主机：

```bash
ls -la ~/.octop/agents/<AGENT_ID>/
find ~/.octop/agents/<AGENT_ID>/.octop/skills -name SKILL.md
head -n 20 ~/.octop/agents/<AGENT_ID>/AGENTS.md
```

容器：

```bash
docker exec octop ls -la /data/.octop/agents/<AGENT_ID>/
docker exec octop find /data/.octop/agents/<AGENT_ID>/.octop/skills -name SKILL.md
docker exec octop head -n 20 /data/.octop/agents/<AGENT_ID>/AGENTS.md
```

期望：

- `AGENTS.md` 存在；
- `skills/<slug>/SKILL.md` 至少一个；
- `.octop/manifest.json` 存在（欢迎语和快捷提示的来源）。

## 8. 技能可见性

```bash
octop skills list --agent <AGENT_ID>
```

期望：至少列出专家自带的技能，例如 `octop-cli-deploy`、`octop-deploy-verify`。

如果技能缺失：

1. 检查 Agent 是否真正启动过（种子复制发生在启动流程）；
2. 检查专家目录是否包含 `skills/`（种入工作区后会落在 `.octop/skills/`）；
3. 检查工作区路径是否与 `octop agent list` 的 Agent ID 一致。

## 9. 对话冒烟测试

```bash
octop chats send "用一句话说明这个实例已经部署成功" --agent <AGENT_ID>
```

期望：返回模型生成的回复。若失败，按“无回复 / 模型错误”排查 Provider、API Key、Base URL 和默认模型。

## 10. 备份能力

```bash
octop backup create
ls -lh ~/.octop/backups/
```

容器：

```bash
docker exec octop octop backup create
docker exec octop ls -lh /data/.octop/backups/
```

不要用 `-o /data/...` 指定容器内目标：归档会先在 `/tmp` 生成，跨文件系统 `rename` 可能失败。使用默认输出目录。

期望：归档文件存在且非空。`restore` 是破坏性操作，验收阶段只创建、不恢复。

## 验收结果表

把实际结果填入下表，作为交付证据：

| 项目 | 命令 | 实际结果 | 通过 |
|------|------|----------|------|
| 版本 | `octop --version` |  | ☐ |
| 健康 | `curl /api/health` |  | ☐ |
| 数据库 | `ls -lh octop.db` |  | ☐ |
| 管理员 | `octop user list` |  | ☐ |
| Provider | `octop provider list` |  | ☐ |
| 模型 | `octop models list` |  | ☐ |
| 默认模型 | `octop models active` |  | ☐ |
| Agent | `octop --json agent list` |  | ☐ |
| 专家文件 |  `ls AGENTS.md` / `find SKILL.md` |  | ☐ |
| 对话 | `octop chats send` |  | ☐ |
| 备份 | `octop backup create` |  | ☐ |

## 常见失败定位

| 失败项 | 先查什么 | 常见修复 |
|--------|----------|----------|
| 健康检查失败 | 进程日志、端口监听、数据库连接 | 等启动完成；检查端口冲突；检查数据卷 |
| 管理员不存在 | 首次启动日志、`octop-login.txt` | 完成 Web 向导，或重新执行 `octop init` |
| 模型列表为空 | Provider 是否 enabled、models 是否 enabled、API Key | 重新创建 Provider；设置 `models active` |
| Agent 启动失败 | 默认模型、Provider 连通性、工作区权限 | 修复模型；检查 `/data/.octop/agents` 权限 |
| 技能列表为空 | Agent 是否启动过、专家目录是否有 `skills/` | 启动 Agent；重新安装专家并重建 Agent |
| 容器重启后配置消失 | `/data/.octop` 是否挂载 | 使用命名卷或固定绑定目录 |
