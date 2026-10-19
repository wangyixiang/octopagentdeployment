# 验证记录

- 日期：2026-10-17
- 镜像：`octop:v1.0.2b9`
- 镜像 ID：`755fbd2f8f53`
- 验证方式：全新命名卷 + `docker run`，按 README 快速开始执行

## 1. 镜像版本

```bash
$ docker run --rm octop:v1.0.2b9 octop --version
octop v1.0.2b9
```

## 2. 首次启动与健康检查

```bash
$ docker run -d --name octop-doc-final \
    --ulimit nofile=65535:65535 \
    -p 18089:18089 \
    -v octop-doc-final:/data/.octop \
    -e HOME=/data \
    -e OCTOP_PORT=18089 \
    -e OCTOP_DEFAULT_PASSWORD='OctopFinal123' \
    -e OCTOP_ADMIN_USERNAME=admin \
    octop:v1.0.2b9

$ curl -sS http://127.0.0.1:18089/api/health
{"ok":true,"started_at":1792249113,"db":true,"users_loaded":1,"agents_running":0}
```

入口脚本日志确认：

```text
[entrypoint] 凭据已保存至: /data/.octop/credential.txt
[entrypoint] 已写入初始化标记 /data/.octop/.initialized
[entrypoint] 正在启动 Octop，端口 18089...
INFO:     Uvicorn running on http://0.0.0.0:18089
```

## 3. Provider 与默认模型

```bash
$ docker exec octop-doc-final octop provider create \
    --name demo-openai --kind openai \
    --base-url https://api.openai.com/v1 \
    --api-key sk-test-not-real \
    --models '[{"id":"gpt-4o-mini","name":"GPT-4o mini","enabled":true}]'

$ docker exec octop-doc-final octop models active --provider demo-openai --model gpt-4o-mini
{
  "provider_name": "demo-openai",
  "model": "gpt-4o-mini"
}
```

> 这里的 Key 是测试占位符；对话冒烟测试需要替换为真实 Key。

## 4. 安装示例专家并创建 Agent

```bash
$ bash scripts/install-example-expert.sh \
    --container octop-doc-final --create-agent --user admin
installed expert: octop-doc-final:/data/.octop/expert_market/cli-deploy-tutor
{
  "agent_id": "7NM066",
  "name": "CLI 部署教练"
}
```

启动 Agent：

```bash
$ docker exec octop-doc-final octop agent start 7NM066 --user admin
ok
```

## 5. 专家工作区文件

```bash
$ docker exec octop-doc-final sh -c '
    ls /data/.octop/agents/7NM066/AGENTS.md \
       /data/.octop/agents/7NM066/.octop/manifest.json;
    find /data/.octop/agents/7NM066/.octop/skills -name SKILL.md | sort'
/data/.octop/agents/7NM066/.octop/manifest.json
/data/.octop/agents/7NM066/AGENTS.md
/data/.octop/agents/7NM066/.octop/skills/octop-cli-deploy/SKILL.md
/data/.octop/agents/7NM066/.octop/skills/octop-deploy-verify/SKILL.md
```

技能列表：

```bash
$ docker exec octop-doc-final octop skills list --agent 7NM066
...
│ octop-cli-deploy     │ True    │ workspace │
│ octop-deploy-verify  │ True    │ workspace │
```

## 6. 验收脚本

```bash
$ bash scripts/verify-deployment.sh --container octop-doc-final \
    --url http://127.0.0.1:18089
PASS  octop --version
PASS  health
PASS  users
PASS  providers
PASS  models
PASS  active model
PASS  agents
RESULT: PASS
```

## 7. 备份

```bash
$ docker exec octop-doc-final octop backup create
wrote /data/.octop/backups/octop-backup-20261017T150034Z.tar.gz (401383 bytes)
```

恢复也在一次性容器中验证过：

```text
restored: {'schema_version': 21, 'octop_version': '1.0.2b9', 'agents': 1,
'workspace_files': 128, 'restore_config': True, 'database_driver': 'sqlite'}
```

## 8. 已知限制

- 对话冒烟测试需要真实模型 API Key；本次验证只确认了 Provider/模型配置链路。
- 原生一键 `install.sh` 没有重复执行；原生 CLI 链路已用源码环境的 `uv run octop` 在临时 `OCTOP_HOME` 中验证。

## 9. 原生 CLI 路线

```bash
$ cd /home/yixiang/workspaces/allctop/Octop
$ uv run octop --version
octop v1.0.2b9

$ OCTOP_HOME=<tmp> uv run octop init --yes \
    --admin-username admin --admin-password 'OctopNative123'
✅ Octop bootstrapped at <tmp>
   admin user: admin

$ OCTOP_HOME=<tmp> uv run octop run --host 127.0.0.1 --port 18090
INFO:     Uvicorn running on http://127.0.0.1:18090

$ curl -sS http://127.0.0.1:18090/api/health
{"ok":true,"started_at":1792249522,"db":true,"users_loaded":1,"agents_running":0}
```

原生专家链路：

```text
installed expert: <tmp>/expert_market/cli-deploy-tutor
agent_id: S1P22C
octop agent start S1P22C --user admin -> ok

<tmp>/agents/S1P22C/AGENTS.md
<tmp>/agents/S1P22C/.octop/skills/octop-cli-deploy/SKILL.md
<tmp>/agents/S1P22C/.octop/skills/octop-deploy-verify/SKILL.md
```

## 10. 专家开发 Skill 与模板验证

- 日期：2026-10-18
- 基线：Octop `1.0.2b9`（源码环境 `.venv/bin/octop`）
- 验证对象：`skills/octop-expert-builder/`

结构校验：

```bash
$ python3 skills/octop-expert-builder/scripts/validate_expert.py \
    skills/octop-expert-builder/assets/expert-template
INFO  BOOTSTRAP.md is zero bytes (valid)
INFO  .bootstrapped is zero bytes (valid)
Result: 0 error(s), 0 warning(s), 2 note(s)
```

真实 Octop 解析器可以加载模板：

```text
id: example-expert
label: 示例专家 / Example Expert
quick_prompts: 3
task_examples: 3
files: ['.bootstrapped', 'AGENTS.md', 'BOOTSTRAP.md', 'SOUL.md',
        'skills/example-workflow/SKILL.md']
```

端到端创建（临时 `OCTOP_HOME`，专家目录名为 `example-expert`）：

```bash
$ OCTOP_HOME=<tmp> octop agent from-expert example-expert \
    --name 'Example Expert Test' --user admin
{"agent_id": "KRYM5F", "name": "Example Expert Test"}

$ OCTOP_HOME=<tmp> octop agent start KRYM5F --user admin
ok

$ OCTOP_HOME=<tmp> octop --json agent list
[{"agent_id": "KRYM5F", "state": "running", ...}]
```

工作区种入结果：

```text
.octop/.bootstrapped                  0 bytes
.octop/manifest.json               3020 bytes
.octop/skills/example-workflow/SKILL.md
AGENTS.md
BOOTSTRAP.md                          0 bytes
SOUL.md
```

结论：模板可被 catalog 发现，`from-expert` 可创建 Agent，`agent start` 后状态为 `running`，零字节 `.bootstrapped` 与 workspace skill 均按预期落位。

## 11. 用户源文件打包 Skill 验证

- 日期：2026-10-18
- 基线：Octop `1.0.2b9`
- 验证对象：`skills/octop-expert-packager/`

用已有 `AGENTS.md` + `SKILL.md` 装配：

```bash
$ python3 skills/octop-expert-packager/scripts/package_expert.py \
    --config <tmp>/build.json --out <tmp>/weekly-report-coach
Built expert: <tmp>/weekly-report-coach
Validation: PASS
Result: 0 error(s), 1 warning(s), 3 note(s)
```

无 frontmatter 的 skill 会被补全，同时保留正文和资源目录：

```text
---
name: "my-workflow"
description: "处理输入并生成结构化结果；当用户要求执行该工作流时使用。"
---

# 我的工作流
...

skills/my-workflow/SKILL.md
skills/my-workflow/references/template.md
skills/my-workflow/scripts/check.sh
```

空 `name:` / `description:` 的 frontmatter 也会被正确回填，不会出现跨行误判。

覆盖保护与错误配置：

```text
非空输出目录且未加 --force -> exit 1
加 --force -> 重新装配成功
sources.extra 写入 skills/ -> exit 1，拒绝覆盖核心结构
整个专家根目录误当 skill 源（根级或嵌套 SKILL.md）-> exit 1，提示 looks like an expert root
skill frontmatter name 与目标 slug 不一致 -> exit 1，且不创建输出目录
skill 目录内出现第二层 SKILL.md -> exit 1，提示不会被运行时发现
build 配置包含未知字段（例如旧的路径替换字段）-> exit 1
```

安装与冒烟测试在交付说明中由用户手动执行；packager 只负责装配、validator 和
build report，不运行 `from-expert` / `agent start`。

真实 Octop 加载打包产物：

```bash
$ OCTOP_HOME=<tmp> octop agent from-expert weekly-report-coach \
    --name 'Weekly Report Coach Test' --user admin
{"agent_id": "W1N4V9", "name": "Weekly Report Coach Test"}

$ OCTOP_HOME=<tmp> octop agent start W1N4V9 --user admin
ok

$ OCTOP_HOME=<tmp> octop --json agent list
[{"agent_id": "W1N4V9", "state": "running", ...}]
```

工作区种入结果：

```text
.octop/.bootstrapped
.octop/manifest.json
.octop/skills/weekly-report/SKILL.md
AGENTS.md
BOOTSTRAP.md
```

结论：packager 可以从用户已有的 `AGENTS.md` / `SKILL.md` 生成可安装专家；自动补 frontmatter、生成 manifest、创建 bootstrap 包装层、输出构建报告，并通过真实 `from-expert` / `agent start` 验证。
