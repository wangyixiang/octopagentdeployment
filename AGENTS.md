# AGENTS.md — 本学习包的维护说明

本仓库是 Octop 命令行部署的学习资料与示例专家，不是 Octop 源码仓库。

## 目录职责

| 路径 | 职责 |
|------|------|
| `docs/deployment-cli.md` | 命令行部署主文档（原生 + Docker CLI） |
| `docs/deployment-other-methods.md` | 其他部署方式速览 |
| `examples/cli-deploy-tutor/` | 可安装的示例专家（manifest + SOUL + AGENTS + skills） |
| `skills/octop-expert-builder/` | 指导 coding agent 编写、校验、安装 Octop 自定义专家的 Skill |
| `skills/octop-expert-packager/` | 把用户已有 AGENTS.md + SKILL.md 审计、规范化并打包成 Octop 专家的 Skill |
| `scripts/install-example-expert.sh` | 安装示例专家 |
| `scripts/verify-deployment.sh` | 部署验收 |

## 维护规则

1. **版本优先**：文档以实际验证过的 Octop 版本为准。当前基线是 `1.0.2b9` / 镜像 `octop:v1.0.2b9`。
2. **命令必须可执行**：新增或修改命令后，尽量在真实容器或宿主机上跑一遍，并把预期输出写清楚。
3. **不要凭上游文档猜测**：上游 `docs/cli.md` 可能与实际 CLI 不一致；以 `octop <cmd> --help` 和运行结果为准。
4. **文档与示例同步**：修改专家格式、安装路径或验收命令时，同时更新 `docs/deployment-cli.md`、示例 README 和技能文件。
5. **路径写清楚**：区分 `OCTOP_REPO`（Octop 源码）和 `DOCS_REPO`（本仓库）。
6. **密钥不入库**：示例里只出现占位符，不写真实密码或 API Key。
7. **中文为主**：文档面向中文读者；命令、路径、参数保持英文原样。

## 回归检查

```bash
bash -n scripts/install-example-expert.sh
bash -n scripts/verify-deployment.sh
bash -n examples/cli-deploy-tutor/scripts/verify-octop.sh
python3 -c 'import json; json.load(open("examples/cli-deploy-tutor/manifest.json"))'
```

如果本机有 Docker 和目标镜像，建议用一次性容器跑完整流程：

```bash
docker run -d --name octop-regression -p 18088:18088 \
  -v octop-regression:/data/.octop -e HOME=/data -e OCTOP_PORT=18088 \
  -e OCTOP_DEFAULT_PASSWORD='OctopRegress123' octop:v1.0.2b9

bash scripts/install-example-expert.sh --container octop-regression --create-agent --user admin
bash scripts/verify-deployment.sh --container octop-regression --url http://127.0.0.1:18088
```

测试结束后删除测试容器和卷。
