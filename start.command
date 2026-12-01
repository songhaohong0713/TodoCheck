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

nohup .venv/bin/python main.py >/dev/null 2>&1 &
disown
echo "TodoCheck 已在后台启动，可以关闭此窗口。"
