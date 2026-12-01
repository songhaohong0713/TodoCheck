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

nohup .venv/bin/python main.py >/dev/null 2>&1 &
disown
echo "TodoCheck 已在后台启动，可以关闭此窗口。"
