# Octop 其他部署方式（概览）

本文只列入口和适用场景，不展开步骤。命令行原生部署与 Docker CLI 的完整流程见 [deployment-cli.md](./deployment-cli.md)。

> 下文带 `docker/` 前缀的命令都在 **Octop 源码仓库根目录** 执行（例如 `/home/yixiang/workspaces/allctop/Octop`），不是在本学习包目录执行。

## 1. Docker Compose

适合：单机自托管、希望用一份 YAML 管理端口、数据卷、环境变量和重启策略。

入口：

```bash
docker compose -f docker/docker-compose.yml up -d
```

要点：

- 默认镜像 `octop:latest`；
- 数据目录通过 `OCTOP_DATA` 挂载到 `/data/.octop`；
- 端口通过 `OCTOP_PORT` 控制；
- 已内置 `ulimit nofile=65535`；
- 可在 `docker/.env` 中配置 `OCTOP_DEFAULT_PASSWORD`、数据库和模型 API Key。

如果要用本地已构建的 `octop:v1.0.2b9`，把 compose 文件里的 `image:` 改成该标签，或先执行 `docker tag octop:v1.0.2b9 octop:latest`。

## 2. Docker Compose + 国内镜像

适合：无法直接访问 GHCR 的网络环境。

入口：

```bash
docker compose -f docker/docker-compose.cn.yml up -d
```

要点：

- 不本地构建，直接拉取 `ghcr.nju.edu.cn/tencentcloud/octop:latest`；
- 其余配置与普通 Compose 相同。

## 3. 预构建镜像 / GHCR

适合：已有容器编排平台，或希望固定镜像标签。

入口：

```bash
docker pull ghcr.io/tencentcloud/octop:<tag>
docker run -d --name octop -p 8088:8088 \
  -v octop-data:/data/.octop -e HOME=/data \
  ghcr.io/tencentcloud/octop:<tag>
```

你的本地镜像 `octop:v1.0.2b9` 就属于这一类；CLI 细节见主指南第 4 节。

## 4. 桌面客户端

适合：不希望使用终端、希望像普通桌面应用一样启动和管理。

入口：从 GitHub Releases 下载对应平台安装包：

- Windows：`Octop-desktop-windows-amd64-<version>.exe` / `arm64`；
- macOS：`Octop-desktop-darwin-arm64-<version>.dmg` / `amd64`；
- Linux：`Octop-desktop-linux-amd64-<version>.tar.gz` / `arm64`。

要点：桌面端内置服务进程，仍然使用 `~/.octop` 作为数据目录；适合个人使用，不适合多用户服务器。

## 5. 飞牛 NAS（fnOS）

适合：在飞牛 NAS 应用中心一键安装。

入口：GitHub Releases 中的 `.fpk` 包：

- `Octop-fnos-docker-<version>.fpk`（推荐，内置 Docker 镜像）；
- `Octop-fnos-native-<version>.fpk`（x86_64，无需 Docker）；
- `Octop-fnos-native-arm64-<version>.fpk`（ARM64 原生）。

要点：通过应用中心安装和管理，数据目录与端口由 NAS 应用配置决定。

## 6. 腾讯云轻量应用服务器 / CVM 镜像

适合：在腾讯云上一键开通预装环境。

入口：README 中的“部署到轻量云 / 部署到 CVM”按钮，选择对应镜像创建实例。

要点：本质是预装好的云主机；登录后仍然可以用 `octop service`、`octop run` 和本文的命令行方法管理。

## 7. 源码开发模式

适合：二次开发、调试、贡献代码。

入口：

```bash
uv sync --extra local-embedding
uv run octop init
uv run octop run --reload
```

要点：

- 使用仓库内代码，不安装 PyPI 包；
- `--reload` 仅用于开发；
- 数据目录仍由 `OCTOP_HOME` 或 `~/.octop` 决定。

## 8. 方式对比

| 方式 | 适用场景 | 运维成本 | 版本控制 | 多用户 / 生产 |
|------|----------|----------|----------|----------------|
| 原生 CLI | 单机、长期运行 | 中 | 中 | 适合 |
| Docker CLI | 隔离、固定版本 | 低 | 强 | 适合 |
| Docker Compose | 单机编排 | 低 | 强 | 适合 |
| 桌面客户端 | 个人使用 | 最低 | 跟随客户端 | 不适合 |
| fnOS 包 | NAS 家庭 / 小团队 | 低 | 跟随应用中心 | 有限 |
| 云厂商镜像 | 快速上线 | 低 | 跟随镜像 | 适合 |
| 源码开发 | 开发调试 | 高 | 最强 | 不作为生产默认 |
