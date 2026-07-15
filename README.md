# 牧场任务簿

一个使用 PySide6 和 SQLite 构建的本地桌面 Todo 小程序，采用温暖木质像素农场主题和原创白色母鸡图标。数据库无需配置，首次启动时会自动创建。

## 环境要求

- Python 3.10 或更高版本（推荐 Python 3.12）
- Windows 10/11

## 安装与运行

当前项目如果已经包含 `.venv`，可以直接双击 `start.bat` 启动。

也可以在 PowerShell 中运行：

```powershell
.\start.bat
```

在其他电脑首次安装时，执行：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

数据库默认保存在：

```text
%LOCALAPPDATA%\DailyTodo\todo.db
```

如果 `LOCALAPPDATA` 不可用，则保存在用户目录下的 `.daily_todo/todo.db`。

## 当前功能

- 添加今日任务
- 编辑任务标题
- 标记完成或恢复为待办
- 删除任务（带确认）
- 自动保存到本地 SQLite
- 重启程序后恢复当日任务
- 点击小鸡打开日历并查看对应日期
- 今日清单自动汇总今日任务与历史未完成任务
- 任务延期到明天
