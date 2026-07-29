#!/usr/bin/env bash
# ============================================================
#  主流转行岗位公开源采集
#  用法：
#    ./crawl_mainstream_jobs.sh                 抓默认公司源并写入每日岗位库
#    ./crawl_mainstream_jobs.sh --dry-run       只预览，不写入
#    ./crawl_mainstream_jobs.sh --category 产品经理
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
exec "$PY" -m app.scraper.mainstream_crawler "$@"
