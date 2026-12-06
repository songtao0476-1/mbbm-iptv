# MBBM-IPTV Tutorial

## 1. Add sources

Edit `config/subscribe.txt` inside the mounted config directory, one URL per line (txt or m3u):

```text
https://example.com/iptv.txt
https://example.com/channels.m3u
```

Custom local channels go into `config/local.txt`; see `config/demo.txt` for the format.

## 2. Tune speed tests and filters

Useful keys in `config/config.ini`:

- `speed_test_filter_host=False` — test each URL independently instead of reusing results per host
- `speed_test_timeout=10`, `speed_test_limit=12` — timeout and concurrency
- `min_speed=0.4` — minimum acceptable speed
- `update_mode=interval`, `update_interval=12` — refresh every 12 hours

Restart the container or wait for the next cycle to apply changes.

## 3. Outputs

- `/m3u`, `/txt` — playlists
- `/epg/epg.gz`, `/epg/epg.xml` — EPG data

## 4. Docker deployment

```sh
docker build -t mbbm-iptv:latest .
docker run -d --name mbbm-iptv --network host --restart unless-stopped \
  -e TZ=Asia/Shanghai -e LANG=C.UTF-8 -e PYTHONUNBUFFERED=1 \
  -e NGINX_HTTP_PORT=8088 -e NGINX_RTMP_PORT=1935 -e APP_PORT=5180 \
  -e APP_WORKDIR=/mbbm-iptv \
  -e PUBLIC_URL=http://<your-address>:8088 \
  -v "$PWD/config:/mbbm-iptv/config" \
  -v "$PWD/output:/mbbm-iptv/output" \
  mbbm-iptv:latest
```

## 5. Naming and compatibility

New builds use `/mbbm-iptv*` paths and `MBBM_IPTV_*` variables. Legacy `IPTV_API_*` variables are still accepted, and `/iptv-api-config` is used as a fallback, so existing containers keep working without an immediate rebuild.

## 6. Publishing a release

```sh
./scripts/publish.sh --bump patch --dry-run
./scripts/publish.sh --bump patch
```

Pushing a `v*` tag triggers GitHub Actions to create a Release and upload source archives.
