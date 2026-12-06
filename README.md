# MBBM-IPTV

[![Release](https://img.shields.io/github/v/release/songtao0476-1/mbbm-iptv)](https://github.com/songtao0476-1/mbbm-iptv/releases)
[![Publish Release](https://github.com/songtao0476-1/mbbm-iptv/actions/workflows/release.yml/badge.svg)](https://github.com/songtao0476-1/mbbm-iptv/actions/workflows/release.yml)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL%20v3-blue.svg)](LICENSE)

面向自有部署的 IPTV 直播源聚合、测速与播放列表输出服务。提供 Web 管理界面、桌面客户端和 Docker 部署方式，可将公开订阅源与本地频道接口聚合成 `/m3u`、`/txt`、`/epg` 等输出。

## 快速开始

```sh
# 构建镜像
docker build -t mbbm-iptv:latest .

# 运行（host 网络示例，端口按实际环境调整）
docker run -d --name mbbm-iptv --network host --restart unless-stopped \
  -e TZ=Asia/Shanghai -e LANG=C.UTF-8 -e PYTHONUNBUFFERED=1 \
  -e NGINX_HTTP_PORT=8088 -e NGINX_RTMP_PORT=1935 -e APP_PORT=5180 \
  -e APP_WORKDIR=/mbbm-iptv \
  -v "$PWD/config:/mbbm-iptv/config" \
  -v "$PWD/output:/mbbm-iptv/output" \
  mbbm-iptv:latest
```

配置放在 `config/config.ini`，订阅源放在 `config/subscribe.txt`，本地频道放在 `config/local.txt`。服务启动后会按 `update_mode` 周期聚合与测速。完整教程见 [中文](docs/tutorial.md) / [English](docs/tutorial_en.md)。

## 自研化改造

项目以自有品牌 MBBM-IPTV 对外呈现，已完成以下替换：

| 位置 | 改造内容 |
| --- | --- |
| `version.json` | 应用名 → `MBBM-IPTV` |
| `utils/version_check.py` | 版本检查与仓库链接 → 本 GitHub 仓库及其 Releases API |
| `utils/tools.py` | `GITHUB_REPOSITORY` 默认值 → 本 GitHub 仓库 |
| `scripts/publish_results.py` | 发布页标题、仓库判定、品牌文案 → MBBM-IPTV |
| `locales/*.json` | 界面品牌文案与文档链接 → 本仓库 README |
| `desktop_ui/*` | 应用名、窗口标题、User-Agent、作者入口、临时文件前缀 → MBBM-IPTV |
| `service/app.py` | 服务标识 → `mbbm-iptv-desktop-service` |
| `utils/diagnostics.py` | 诊断归档名 → `mbbm-iptv-*` |
| `Dockerfile` / `entrypoint.sh` / `nginx.conf.template` / `docker-compose.yml` / `Pipfile` | 容器路径 → `/mbbm-iptv*` |
| `utils/env_compat.py` + 各调用点 | 环境变量前缀 → `MBBM_IPTV_*` |
| `Dockerfile` / `docker-compose.yml` / `Pipfile` | 镜像名与容器名 → `mbbm-iptv` |

**向后兼容**：`utils/env_compat.py` 仍接受旧前缀 `IPTV_API_*`；`entrypoint.sh` 在 `/mbbm-iptv-config` 不存在时回退到 `/iptv-api-config`。因此旧镜像/旧容器不需要立即重建也能运行新版代码，但新构建与新部署统一使用自有命名。

`APP_PORT`、`NGINX_HTTP_PORT`、`NGINX_RTMP_PORT` 等运行时端口变量名保持通用，不属于品牌标识。

上游许可证与署名按开源协议保留，见文末「致谢与许可」及 `NOTICE.md`。

## 核心调优记录

### 源池有效率：同 host 连坐问题

早期配置 `speed_test_filter_host=True` 会按 host 复用测速结果：同 host 第一条源超时后整组跳过。对 294 条聚合接口的统计显示唯一 host 仅 80 个、单 host 最多承载 54 条接口，其中 **212 条（72%）从未进入测速**。

调整：

| 参数 | 原值 | 新值 | 意图 |
| --- | --- | --- | --- |
| `speed_test_filter_host` | True | **False** | 解除同 host 连坐，逐 URL 独立测速 |
| `speed_test_timeout` | 6 | 10 | 给慢源机会 |
| `speed_test_limit` | 8 | 12 | 提高并发 |
| `min_speed` | 0.5 | 0.4 | 放回速率边界源 |

保留不动：`min_resolution=1280x720`、`resolution_speed_map`、`speed_test_mode=quick`。

三轮实测（2026-11-25）：

| 轮次 | 聚合接口 | 实际测速 | 有效源 | 有源频道 |
| --- | --- | --- | --- | --- |
| 基线 | 411 | 161 | 36 | 28 |
| 调参后 | 294 | 80 | 32 | 28 |
| 关闭同 host 缓存 | 388 | 374 | **58** | 33 |

### 聚合阶段 DNS 瓶颈

`utils/channel.py` 原逻辑对每个非白名单源调用阻塞式 `getaddrinfo()` 做 IP 版本判断；订阅源约 768 个唯一 host，串行 DNS 耗时数分钟。且在 `location`/`isp` 过滤为空时，随后的 IP 归属查询（DNS + IP 库）结果会被直接丢弃。

优化：用纯字符串判断 `fast_get_ipv_type(host)` 替代逐 URL DNS 查询；仅当配置了地域或 ISP 过滤时才做 IP 归属解析。实测同一 12 小时周期总耗时 7:04 → 2:38（−63%），聚合阶段 4:47 → <1 秒，有效源 39 → 55，频道 54 → 74。

### 测速跟随重定向

`utils/speed.py` 的下载测速与内容读取显式开启 `allow_redirects=True`，避免跳转源被误判为失效。

## 部署示例（自有 NAS）

以下以 QNAP QTS + Container Station 为例，路径请替换为你的实际目录：

```sh
D=/path/to/container-station/bin/docker
SRC=/path/to/mbbm-iptv/src
DATA=/path/to/mbbm-iptv/data

$D build -t mbbm-iptv:latest "$SRC"
$D rm -f mbbm-iptv
$D run -d --name mbbm-iptv --network host --restart unless-stopped \
  -e TZ=Asia/Shanghai -e LANG=C.UTF-8 -e PYTHONUNBUFFERED=1 -e PYTHONIOENCODING=utf-8 \
  -e NGINX_HTTP_PORT=8088 -e NGINX_RTMP_PORT=1935 -e APP_PORT=5180 -e APP_WORKDIR=/mbbm-iptv \
  -e PUBLIC_URL=http://<你的服务地址>:8088 \
  -v "$DATA/config:/mbbm-iptv/config" \
  -v "$DATA/output:/mbbm-iptv/output" \
  mbbm-iptv:latest
```

生产配置建议单独快照维护，`src/config` 仅作为基线。回滚时先备份当前 `config` 与 `output`，再切回上一版镜像 tag。

## 版本管理

- 仓库：<https://github.com/songtao0476-1/mbbm-iptv>（Public）
- 分支：`main`
- 版本检查：`utils/version_check.py` 调用 GitHub Releases API

## 致谢与许可

本项目在开源项目 **iptv-api 3.1.0（Guovin）** 的源码基线上持续自研改造，并遵循其 AGPL-3.0 开源许可证。完整许可证见 `LICENSE`，上游信息与修改说明见 `NOTICE.md`。`config/subscribe.txt` 中保留的上游订阅地址仅作为公开数据源输入。
