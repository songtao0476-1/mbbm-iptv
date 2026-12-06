# 更新日志

本项目版本号遵循语义化版本（MAJOR.MINOR.PATCH）。发布记录与源码包见 [Releases](https://github.com/songtao0476-1/mbbm-iptv/releases)。

## v3.1.1 (2026-12-06)

- 对外品牌与链接统一为 MBBM-IPTV，新增 `NOTICE.md` 说明上游来源与 AGPL-3.0 许可
- 容器路径统一为 `/mbbm-iptv`，环境变量前缀统一为 `MBBM_IPTV_*`
- 新增 `utils/env_compat.py` 兼容层，旧部署无需立即重建即可升级代码
- 入口脚本移除旧路径回退与旧环境变量导出，新镜像不再包含 `/iptv-api`
- 新增中英文教程、Issue 模板与仓库徽章
- 修复发布脚本 `--bump patch` 写法与干跑版本号显示

## v3.1.0 (2026-12-06)

- 跳过无效 DNS 归属查询，测速允许跟随重定向
- 新增基于 GitHub Actions 的 tag 自动发布流程与 `scripts/publish.sh` 一键发布脚本
- 首次公开发布，包含源码 tar.gz / zip 与 SHA256SUMS 校验文件
- 新增频道台标本地化与列表 / EPG 客户端缓存
