#!/usr/bin/env bash
# ============================================================
#  小众行业公开机会采集
#  用法：
#    ./crawl_opportunities.sh                 抓默认公开源并写入本地爬取库
#    ./crawl_opportunities.sh --dry-run       只预览，不写入
#    ./crawl_opportunities.sh --category 音乐剧演员
# ============================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"

PY=""
for cand in \
    "/Users/if77/.workbuddy/binaries/python/envs/default/bin/python" \
    "python3" "python"; do
    if command -v "$cand" >/dev/null 2>&1 || [ -x "$cand" ]; then
        PY="$cand"; break
    fi
done

if [ -z "$PY" ]; then
    echo "没找到 Python，请先安装 Python 3.10+"
    exit 1
fi

cd "$BACKEND_DIR"
exec "$PY" -m app.scraper.industry_crawler "$@"
