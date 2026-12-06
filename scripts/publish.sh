#!/usr/bin/env bash
# 一键发布：可选升版本 -> 提交 -> 打 tag -> 推送，触发 GitHub Actions 自动创建 Release。
# 不依赖任何长期 PAT，推送复用本机已配置的 GitHub SSH 密钥。
set -euo pipefail

BUMP=""
DRY_RUN=0

usage() {
  echo "用法: scripts/publish.sh [--bump patch|minor|major] [--dry-run]"
  echo "  --bump    升版本并提交（默认不升版本，直接发布当前 version.json）"
  echo "  --dry-run 只检查并打印将要执行的操作，不修改仓库、不推送"
}

for ((i = 1; i <= $#; i++)); do
  arg="${!i}"
  case "$arg" in
    --bump=*) BUMP="${arg#--bump=}" ;;
    --bump)
      i=$((i + 1))
      if (( i > $# )); then
        echo "错误: --bump 缺少取值" >&2
        exit 1
      fi
      BUMP="${!i}"
      ;;
    --dry-run) DRY_RUN=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "未知参数: $arg" >&2; usage >&2; exit 1 ;;
  esac
done

cd "$(dirname "$0")/.."

REMOTE_URL="$(git remote get-url origin 2>/dev/null || true)"
if [[ "$REMOTE_URL" != *"github.com"* ]]; then
  echo "错误: origin 不是 GitHub 仓库: ${REMOTE_URL:-<未配置>}" >&2
  exit 1
fi

BRANCH="$(git symbolic-ref --short HEAD)"
if [[ "$BRANCH" != "main" ]]; then
  echo "错误: 发布必须从 main 分支执行，当前为 $BRANCH" >&2
  exit 1
fi

if [[ -n "$(git status --porcelain)" ]]; then
  echo "错误: 工作区有未提交改动，请先提交或使用 .gitignore 排除" >&2
  git status --short >&2
  exit 1
fi

case "$BUMP" in
  ""|patch|minor|major) ;;
  *) echo "错误: --bump 只能是 patch|minor|major" >&2; exit 1 ;;
esac

if [[ -n "$BUMP" ]]; then
  BUILD_TIME="$(date '+%Y-%m-%d %H:%M:%S')"
  export BUILD_TIME
  python3 - "$BUMP" <<'PY'
import json
import pathlib
import sys

part = sys.argv[1]
path = pathlib.Path("version.json")
data = json.loads(path.read_text(encoding="utf-8"))
major, minor, patch = (int(x) for x in data["version"].split(".")[:3])
if part == "major":
    major, minor, patch = major + 1, 0, 0
elif part == "minor":
    minor, patch = minor + 1, 0
else:
    patch += 1
data["version"] = f"{major}.{minor}.{patch}"
data["build_time"] = __import__("os").environ["BUILD_TIME"]
path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(data["version"])
PY
  if (( DRY_RUN )); then
    echo "[dry-run] 将提交版本升级: $(python3 -c 'import json;print(json.load(open("version.json"))["version"])')"
    git checkout -- version.json
  else
    git add version.json
    git commit -m "chore(release): v$(python3 -c 'import json;print(json.load(open("version.json"))["version"])')"
  fi
fi

VERSION="$(python3 -c 'import json; print(json.load(open("version.json"))["version"])')"
TAG="v${VERSION}"

if git rev-parse -q --verify "refs/tags/${TAG}" >/dev/null; then
  echo "错误: 标签 ${TAG} 已存在，请升高版本后再发布" >&2
  exit 1
fi

if (( DRY_RUN )); then
  echo "[dry-run] 将推送 main 与标签 ${TAG}，触发自动发布"
  exit 0
fi

git push origin HEAD:main
git tag -a "$TAG" -m "MBBM-IPTV $TAG"
git push origin "$TAG"

echo "已推送 ${TAG}，自动发布进度:"
echo "https://github.com/songtao0476-1/mbbm-iptv/actions/workflows/release.yml"
