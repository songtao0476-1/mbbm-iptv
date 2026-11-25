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

### 本轮调参（给慢源与边界源更多机会）

| 参数 | 原值 | 新值 | 意图 |
| --- | --- | --- | --- |
| `speed_test_timeout` | 6 | 10 | 超时的 50 条中若有慢而可用的源可转正 |
| `speed_test_limit` | 8 | 12 | 提高并发，缩短整轮耗时（单轮 CPU 峰值仅 0.03%，余量充足） |
| `min_speed` | 0.5 | 0.4 | 放回部分速率边界源 |

保留不动：`min_resolution=1280x720`、`resolution_speed_map`、`speed_test_filter_host=True`、`speed_test_mode=quick`。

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

现网容器 `iptv-api` 仍运行上游镜像，与自研基线并行存在，替换前需单独确认。

## 版本管理

- 远端：`http://192.168.0.119:3000/MBBM/mbbm-iptv`（私有仓库）
- 分支：`main`
- 宿主 NAS 无 `git`，提交推送通过临时容器挂载源码目录完成

## 回滚

品牌化改造前整包备份：`/share/CACHEDEV5_DATA/mbbm-iptv/backup/src.pre-brand.<时间戳>.tar.gz`
现网配置备份：`/share/CACHEDEV5_DATA/iptv-api/config/config.ini.bak.<时间戳>`
