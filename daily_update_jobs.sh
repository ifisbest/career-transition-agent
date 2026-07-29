#!/usr/bin/env bash
# ============================================================
#  每日更新岗位/机会库
#  用法：
#    ./daily_update_jobs.sh
# ============================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "更新主流转行岗位库..."
"$SCRIPT_DIR/crawl_mainstream_jobs.sh"

echo "更新小众行业机会库..."
"$SCRIPT_DIR/crawl_opportunities.sh"

echo "更新完成"
