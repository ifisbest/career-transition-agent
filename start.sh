#!/usr/bin/env bash
# ============================================================
#  当一个文科生决定转行 —— 一键启动脚本
#  用法：
#    ./start.sh                默认端口 8000，用内置数据集
#    ./start.sh 8080           指定端口
#    ./start.sh --real         开启 boss-cli 真实数据（需先扫码登录）
#    ./start.sh 8080 --real    指定端口 + 真实数据
# ============================================================
set -e

PORT=8000
REAL=0
for arg in "$@"; do
    case "$arg" in
        --real) REAL=1 ;;
        *[0-9]*) [ "$arg" -eq "$arg" ] 2>/dev/null && PORT="$arg" ;;
    esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"

echo "🐥 启动「当一个文科生决定转行」..."
echo "-----------------------------------------"

# 1) 找一个可用的 python
PY=""
for cand in \
    "/Users/if77/.workbuddy/binaries/python/envs/default/bin/python" \
    "python3" "python"; do
    if command -v "$cand" >/dev/null 2>&1 || [ -x "$cand" ]; then
        PY="$cand"; break
    fi
done
if [ -z "$PY" ]; then
    echo "❌ 没找到 Python，请先安装 Python 3.10+"; exit 1
fi
echo "✓ 使用 Python: $PY"

# 2) 检查并安装依赖
echo "✓ 检查依赖..."
"$PY" - <<'PYCHECK' || NEED_INSTALL=1
import importlib.util as u
mods = ["fastapi", "uvicorn", "dotenv", "pydantic"]
missing = [m for m in mods if u.find_spec("dotenv" if m=="dotenv" else m) is None]
raise SystemExit(1 if missing else 0)
PYCHECK
if [ "${NEED_INSTALL:-0}" = "1" ]; then
    echo "  安装缺失依赖中..."
    "$PY" -m pip install -q fastapi "uvicorn[standard]" python-dotenv pydantic
fi

# 3) 真实数据模式：定位 boss-cli 并检查登录态
if [ "$REAL" = "1" ]; then
    BOSS_BIN=""
    for cand in \
        "/Users/if77/.workbuddy/binaries/python/envs/default/bin/boss" \
        "boss"; do
        if command -v "$cand" >/dev/null 2>&1 || [ -x "$cand" ]; then
            BOSS_BIN="$cand"; break
        fi
    done
    if [ -z "$BOSS_BIN" ]; then
        echo "❌ 未找到 boss-cli，请先安装：pipx install kabi-boss-cli"; exit 1
    fi
    echo "✓ 找到 boss-cli: $BOSS_BIN"

    # 登录态检查：只看 credential_present（凭证是否存在，稳定）
    # 不看 authenticated（会飘 + Chrome 占用时读 cookie 超时）
    # 真正能否抓到由 export 验证，抓不到后端会自动降级到数据集
    echo "  检查 boss-cli 凭证（最多 20 秒）..."
    if command -v timeout >/dev/null 2>&1; then
        STATUS_JSON=$(timeout 20 "$BOSS_BIN" status --json 2>/dev/null || echo '{}')
    else
        STATUS_JSON=$(perl -e 'alarm 20; exec @ARGV' "$BOSS_BIN" status --json 2>/dev/null || echo '{}')
    fi
    HAS_CRED=$(echo "$STATUS_JSON" | "$PY" -c "import sys,json
try:
    d=json.load(sys.stdin)
    print('True' if (d.get('credential_present') or d.get('authenticated') or d.get('search_authenticated')) else 'False')
except: print('False')" 2>/dev/null || echo "False")
    if [ "$HAS_CRED" != "True" ]; then
        echo ""
        echo "⚠️  没检测到 boss-cli 登录凭证。请先扫码登录："
        echo "      $BOSS_BIN login"
        echo "   （现在将以内置数据集模式启动，功能照常可用）"
        echo ""
        REAL=0
    else
        echo "✓ 检测到 boss-cli 凭证，将尝试真实数据（失败会自动降级）🎉"
        export BOSS_ENABLED=true
        export BOSS_CLI_BIN="$BOSS_BIN"
    fi
fi

# 4) 端口被占用则清理（重试确认，确保彻底释放后再启动）
if command -v lsof >/dev/null 2>&1; then
    for attempt in 1 2 3; do
        PIDS=$(lsof -ti:"$PORT" 2>/dev/null || true)
        [ -z "$PIDS" ] && break
        echo "✓ 端口 $PORT 被占用（PID: $PIDS），正在释放...（第 $attempt 次）"
        echo "$PIDS" | xargs kill -9 2>/dev/null || true
        sleep 2
    done
    if [ -n "$(lsof -ti:"$PORT" 2>/dev/null || true)" ]; then
        echo "⚠️ 端口 $PORT 仍被占用，换用端口 $((PORT+1))"
        PORT=$((PORT+1))
    fi
fi

# 5) 启动
if [ "$REAL" = "1" ]; then MODE="真实数据(boss-cli)"; else MODE="内置数据集"; fi
echo "-----------------------------------------"
echo "🚀 服务启动中（数据源：${MODE}）"
echo "   👉  http://localhost:$PORT"
echo "   （停止服务：按 Ctrl + C）"
echo "-----------------------------------------"

cd "$BACKEND_DIR"
exec "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
