#!/bin/bash
# Double-click launcher for macOS (counterpart of start.bat).
cd "$(dirname "$0")" || exit 1

if [ ! -x ".venv/bin/python" ]; then
    echo "未找到虚拟环境。请先在此目录执行："
    echo "  python3 -m venv .venv"
    echo "  .venv/bin/pip install -r requirements.txt"
    read -r -p "按回车键关闭…"
    exit 1
fi

if ! .venv/bin/python -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
    echo "虚拟环境的 Python 版本过低（$(.venv/bin/python --version 2>&1)），TodoCheck 需要 3.10 或更高版本。"
    echo "请安装 Python 3.12（brew install python@3.12 或从 python.org 下载），然后执行："
    echo "  rm -rf .venv"
    echo "  python3.12 -m venv .venv"
    echo "  .venv/bin/pip install -r requirements.txt"
    read -r -p "按回车键关闭…"
    exit 1
fi

if ! .venv/bin/python -c 'import PySide6' 2>/dev/null; then
    echo "依赖尚未安装，请先执行："
    echo "  .venv/bin/pip install -r requirements.txt"
    read -r -p "按回车键关闭…"
    exit 1
fi

LOG="$HOME/Library/Application Support/TodoCheck/logs/todocheck.log"
STATUS_FILE="$(mktemp "${TMPDIR:-/tmp}/todocheck-launch.XXXXXX")" || exit 1
nohup .venv/bin/python main.py --status-file "$STATUS_FILE" >/dev/null 2>&1 &
PID=$!

# main.py writes "started", "activated" or "activation-failed" to the status
# file. Wait for that word (or for the process to exit) rather than guessing
# from timing: a cold start can take several seconds.
STATE=""
for _ in $(seq 1 60); do
    STATE="$(cat "$STATUS_FILE" 2>/dev/null)"
    [ -n "$STATE" ] && break
    kill -0 "$PID" 2>/dev/null || break
    sleep 0.5
done
STATE="$(cat "$STATUS_FILE" 2>/dev/null)"
rm -f "$STATUS_FILE"

case "$STATE" in
    started)
        disown "$PID" 2>/dev/null
        echo "TodoCheck 已在后台启动，可以关闭此窗口。"
        exit 0 ;;
    activated)
        echo "TodoCheck 已经在运行，已为你打开今日面板。可以关闭此窗口。"
        exit 0 ;;
    activation-failed)
        echo "TodoCheck 已经在运行，但没能唤起它。请在菜单栏找到小鸡图标，或退出后重新启动。"
        echo "日志：$LOG" ;;
    *)
        if kill -0 "$PID" 2>/dev/null; then
            disown "$PID" 2>/dev/null
            echo "TodoCheck 仍在启动，请稍候。如果一直没有出现，请查看日志：$LOG"
            exit 0
        fi
        wait "$PID"
        echo "TodoCheck 启动失败（退出码 $?）。"
        echo "日志：$LOG" ;;
esac
read -r -p "按回车键关闭…"
exit 1
