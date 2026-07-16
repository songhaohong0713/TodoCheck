# TodoCheck 桌面待办宠物

TodoCheck 是一个面向 Windows 的本地桌面待办工具。小鸡宠物常驻桌面，点击即可打开今日任务面板；数据只保存在本机 SQLite 数据库中，不需要安装、配置或连接外部数据库。

## 系统要求

- Windows 10 或 Windows 11
- Python 3.10 或更高版本
- 运行依赖仅为 `PySide6>=6.7,<7`

## 安装与启动

首次使用时，在项目目录打开 PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

之后双击 `start.bat`，或在 PowerShell 中执行：

```powershell
.\start.bat
```

脚本会使用项目内 `.venv` 的 `pythonw.exe` 启动应用。如果虚拟环境不存在，脚本会显示提示并退出。

## 数据、迁移与备份

数据库默认位于：

```text
%LOCALAPPDATA%\TodoCheck\todo.db
```

无需任何数据库配置。升级时，如发现旧版 `%LOCALAPPDATA%\DailyTodo\todo.db` 且新位置尚无数据库，TodoCheck 会复制旧数据，保留已有任务。若数据库损坏，原文件会在同一目录重命名为带时间戳的 `todo.corrupt-*.db` 备份，并通过托盘消息告知备份位置。

建议备份时先退出 TodoCheck，再复制 `todo.db`。恢复时也应先退出应用，然后用备份文件替换该文件。

## 使用说明

- 默认面板显示今天创建的任务，以及所有历史未完成任务。
- 历史日期只读，未来日期不可选择。
- 点击小鸡打开或收起任务面板；右键小鸡或托盘图标可使用相关菜单。
- 隐藏桌面宠物后，可从系统托盘选择“恢复桌面宠物”。
- “开机启动”默认关闭，可在右键菜单中切换；该设置仅写入当前 Windows 用户的启动项。
- 退出请使用托盘或右键菜单中的“退出 TodoCheck”。

## v1 范围

v1 只内置 `chicken_default` 小鸡宠物，支持任务新增、编辑、完成、删除撤销、日历查看、桌面位置记忆、完成庆祝、托盘恢复和当前用户开机启动。应用完全离线运行，不包含账号、云同步、多人协作或其他宠物包。

## 开发验证

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m compileall -q main.py app tests
```
