# MBBM-IPTV 使用教程

## 1. 添加数据源

编辑挂载到容器的 `config/subscribe.txt`，每行一个订阅地址，支持 txt / m3u：

```text
https://example.com/iptv.txt
https://example.com/channels.m3u
```

本地自定义频道写入 `config/local.txt`，格式与 `config/demo.txt` 一致。

## 2. 调整测速与过滤

在 `config/config.ini` 中按需修改：

- `speed_test_filter_host=False`：逐 URL 独立测速，避免同 host 连坐
- `speed_test_timeout=10`、`speed_test_limit=12`：超时与并发
- `min_speed=0.4`：最低速率门槛
- `update_mode=interval`、`update_interval=12`：每 12 小时自动聚合

修改后重启容器或等待下一个更新周期生效。

## 3. 访问输出

服务输出位于 `output/`：

- `/m3u`、`/txt`：播放列表
- `/epg/epg.gz`、`/epg/epg.xml`：节目单

## 4. Docker 部署

```sh
docker build -t mbbm-iptv:latest .
docker run -d --name mbbm-iptv --network host --restart unless-stopped \
  -e TZ=Asia/Shanghai -e LANG=C.UTF-8 -e PYTHONUNBUFFERED=1 \
  -e NGINX_HTTP_PORT=8088 -e NGINX_RTMP_PORT=1935 -e APP_PORT=5180 \
  -e APP_WORKDIR=/mbbm-iptv \
  -e PUBLIC_URL=http://<你的地址>:8088 \
  -v "$PWD/config:/mbbm-iptv/config" \
  -v "$PWD/output:/mbbm-iptv/output" \
  mbbm-iptv:latest
```

## 5. 命名与兼容

新版统一使用 `/mbbm-iptv*` 路径和 `MBBM_IPTV_*` 环境变量。旧部署中的 `IPTV_API_*` 变量仍被兼容读取，`/iptv-api-config` 也会作为旧路径回退，因此无需立即重建旧容器。

## 6. 发布新版本

```sh
./scripts/publish.sh --bump patch --dry-run
./scripts/publish.sh --bump patch
```

推送 `v*` 标签后，GitHub Actions 会自动创建 Release 并上传源码包。
