# MBBM-IPTV

自研 IPTV 直播源聚合与测速服务，基于上游 `iptv-api` 3.1.0 源码基线（2026-10-13 构建）二次开发。

## 上游与基线

| 项 | 值 |
| --- | --- |
| 上游项目 | iptv-api（Guovin），版本 3.1.0 |
| 基线镜像 | hub.rat.dev/guovern/iptv-api:latest |
| 基线抽取方式 | 从运行中容器 tar 管道导出，剔除 `.venv`/`__pycache__`/`config`/`output` |
| 首次入库 | 2026-11-25，`chore: MBBM-IPTV 自研基线入库` |

## 品牌化改造（已完成）

对外可见的品牌标识已全部指向自有项目，残留扫描为 0。

| 位置 | 改造内容 |
| --- | --- |
| `version.json` | `name` → `MBBM-IPTV` |
| `utils/version_check.py` | `REPOSITORY_URL`/`LATEST_RELEASE_API` → 自有 Gitea |
| `utils/tools.py` | 默认仓库 `Guovin/iptv-api` → `MBBM/mbbm-iptv` |
| `scripts/publish_results.py` | 页面标题、品牌文案、仓库判定 → MBBM-IPTV |
| `locales/en.json`、`locales/zh_CN.json` | 品牌文案与文档链接 → 自有 Gitea |
| `desktop_ui/*` | 应用名、窗口标题、User-Agent → MBBM-IPTV |
| `utils/diagnostics.py` | 诊断归档名 → `mbbm-iptv-*` |
| `Dockerfile` / `docker-compose.yml` / `Pipfile` | 镜像名 → `mbbm-iptv`，容器名 → `mbbm-iptv` |

**刻意保留不改的部分**（改则破坏构建链或既有部署兼容）：

- 容器内工作目录 `/iptv-api`，以及 `/iptv-api-config`、`/iptv-api-entrypoint.sh` 的 COPY 路径
- 环境变量前缀 `IPTV_API_*`（entrypoint、服务与外部 compose/脚本已依赖）
- `APP_PORT`、`NGINX_HTTP_PORT`、`NGINX_RTMP_PORT` 等运行时端口变量

## 源池有效率优化

### 基线问题（2026-11-25 10:52 一轮，run_id `4fb1b671`）

74 个频道、161 条待测源，有效率 22.4%（36/161）。失败构成：

| 状态 | 条数 | 占比 | 含义 |
| --- | --- | --- | --- |
| unreachable | 64 | 39.8% | 境外 IP、组播地址（239.x）、掩码死链，源本身已失效 |
| timeout | 50 | 31.1% | 测速超时 |
| valid | 36 | 22.4% | 可用 |
| filtered_speed | 9 | 5.6% | 速率低于门槛 |
| filtered_resolution | 2 | 1.2% | 分辨率低于门槛 |

结论：约 71% 属网络层失败，被过滤规则砍掉的仅 6.8%。**根因是公开源池自然衰减，不是过滤参数过严**。74 个频道平均每频道仅 2.2 条源，池子本身稀薄。

### 核心瓶颈：`speed_test_filter_host=True` 造成同 host 连坐

从 `output/data/channel_results.db` 统计 294 条聚合接口：唯一 host 仅 80 个，最大单 host 承载 54 条接口，80 个 host 平均每个 3.7 条。该开关按 host 复用测速结果，同 host 第一条超时后整组直接跳过 —— 实测 294 条接口里 **212 条（72%）从未进入测速**，只有 82 条被真正测试。

这是“有效率低”的真正主因：不是过滤参数过严，而是绝大多数源根本没被测过。

### 本轮调参

| 参数 | 原值 | 新值 | 意图 |
| --- | --- | --- | --- |
| `speed_test_filter_host` | True | **False** | 关键项：解除同 host 连坐，逐 URL 独立测速 |
| `speed_test_timeout` | 6 | 10 | 给慢源机会 |
| `speed_test_limit` | 8 | 12 | 提高并发（单轮 CPU 峰值仅 0.03%，余量充足） |
| `min_speed` | 0.5 | 0.4 | 放回速率边界源 |

保留不动：`min_resolution=1280x720`、`resolution_speed_map`、`speed_test_mode=quick`。

### 三轮实测对比（2026-11-25 同日）

| 轮次 | 聚合接口 | 实际测速 | 有效源 | 有源频道 | 说明 |
| --- | --- | --- | --- | --- | --- |
| 基线 10:52 | 411 | 161 | 36 | 28 | 原始配置 |
| 调参后 11:00 | 294 | 80 | 32 | 28 | 仅调 timeout/limit/min_speed，源池波动导致绝对数略降 |
| 关同 host 缓存 11:19 | 388 | 374 | **58** | 33 | 测速覆盖率 28%→96%，有效源较基线 +61% |

有效率分母扩大（多测了 294 条从未测过的源），故百分比从 22.4% 降到 15.5%，但可用源绝对数从 36 提升到 58，频道覆盖 28→33。

### 尚未解决：输出层收敛过紧

有效源 58 条分布在 33 个频道，但 `output/result.txt` 仅输出 21 行、`result.m3u` 仅 17 条频道条目，且连续三轮文件字节数完全一致（1546B / 3957B）。`output_urls_limit=5`、`urls_limit=5` 不构成此限制，输出阶段的稳定性筛选与同 host 去重逻辑需继续核查 —— 这是下一个能直接改善用户可看频道数的环节。

### 后续提升路径（按收益排序）

1. **扩源**：新增订阅源或定向补 `config/local.txt`。公开源池会持续衰减，扩源是唯一能实质性抬高有效数的杠杆。
2. **源池卫生**：清理组播地址（224.0.0.0/4）、含 `***` 掩码的占位 URL、境外 IP 段，减少无效测试占比。
3. **累积更新**：`update_mode=interval`、间隔 12h，多轮结果可互补。

## 部署

本机 NAS 环境：QTS + Container Station，docker 必须使用绝对路径。

```sh
D=/share/CACHEDEV5_DATA/.qpkg/container-station/bin/docker
$D build -t mbbm-iptv:latest /share/CACHEDEV5_DATA/mbbm-iptv/src
```

现网容器为自研 `mbbm-iptv`。2026-11-27 已完成收口：旧 iptv-api 容器与目录均已下线，数据挂载在 /share/CACHEDEV5_DATA/mbbm-iptv/data。

## 版本管理

- 远端：`http://192.168.0.119:3000/MBBM/mbbm-iptv`（私有仓库）
- 分支：`main`
- 宿主 NAS 无 `git`，提交推送通过临时容器挂载源码目录完成

## 回滚

品牌化改造前整包备份：`/share/CACHEDEV5_DATA/mbbm-iptv/backup/src.pre-brand.<时间戳>.tar.gz`
现网配置备份：`/share/CACHEDEV5_DATA/iptv-api/config/config.ini.bak.<时间戳>`

## 现网部署现状（2026-11-27 收口）

| 项 | 值 |
| --- | --- |
| 容器名 | `mbbm-iptv` |
| 镜像 | `mbbm-iptv:latest`（= `mbbm-iptv:logo20261125152626`，2026-11-25 15:26 构建） |
| 网络 | host（nginx 直占 8088，rtmp 1935，app 127.0.0.1:5180） |
| 重启策略 | unless-stopped |
| 数据挂载 | `/share/CACHEDEV5_DATA/mbbm-iptv/data/config` → `/iptv-api/config`；`.../data/output` → `/iptv-api/output` |
| 生产配置快照 | `/share/CACHEDEV5_DATA/mbbm-iptv/config-prod`（以此为准，src/config 仅作上游基线） |
| 关键环境变量 | `NGINX_HTTP_PORT=8088`、`PUBLIC_URL=http://192.168.0.119:8088`、`APP_PORT=5180`、`APP_WORKDIR=/iptv-api`、`TZ=Asia/Shanghai` |

### 重建命令

```sh
D=/share/CACHEDEV5_DATA/.qpkg/container-station/bin/docker
$D rm -f mbbm-iptv
$D run -d --name mbbm-iptv --network host --restart unless-stopped \
  -e TZ=Asia/Shanghai -e LANG=C.UTF-8 -e PYTHONUNBUFFERED=1 -e PYTHONIOENCODING=utf-8 \
  -e NGINX_HTTP_PORT=8088 -e NGINX_RTMP_PORT=1935 -e APP_PORT=5180 -e APP_WORKDIR=/iptv-api \
  -e PUBLIC_URL=http://192.168.0.119:8088 \
  -v /share/CACHEDEV5_DATA/mbbm-iptv/data/config:/iptv-api/config \
  -v /share/CACHEDEV5_DATA/mbbm-iptv/data/output:/iptv-api/output \
  mbbm-iptv:latest
```

### 本次收口做了什么

1. 生产配置回流至 `config-prod`（local.txt 4160B、config.ini 生产调优），仓库可复现生产行为。
2. 数据从 `/share/CACHEDEV5_DATA/iptv-api` 迁至 `mbbm-iptv/data`，容器重建指向新路径，8088 中断约 1 分钟。
3. 旧目录整体归档至 `backup/iptv-api.removed.20261127-171856`，另有打包 `backup/iptv-api-data.20261127-171856.tar.gz`（3.6M）。

### 回滚

```sh
D=/share/CACHEDEV5_DATA/.qpkg/container-station/bin/docker
$D rm -f mbbm-iptv
$D run -d --name mbbm-iptv --network host --restart unless-stopped \
  -v /share/CACHEDEV5_DATA/mbbm-iptv/backup/iptv-api.removed.20261127-171856/config:/iptv-api/config \
  -v /share/CACHEDEV5_DATA/mbbm-iptv/backup/iptv-api.removed.20261127-171856/output:/iptv-api/output \
  mbbm-iptv:latest
```
