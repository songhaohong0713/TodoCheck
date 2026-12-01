# TodoCheck 桌面待办宠物

TodoCheck 是一个面向 Windows 的本地桌面待办工具。小鸡宠物常驻桌面，点击即可打开今日任务面板；数据只保存在本机 SQLite 数据库中，不需要安装、配置或连接外部数据库。

## 系统要求

- Windows 10 或 Windows 11
- Python 3.10 或更高版本
- 运行依赖仅为经过验收的 `PySide6==6.11.1`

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

数据库结构带版本号。新版本首次打开旧数据库时，会先在同一目录生成 `todo.backup-v<旧版本>-<时间>.db` 备份再升级（保留最近 3 份）。

建议备份时先退出 TodoCheck，再复制 `todo.db`。恢复时也应先退出应用，然后用备份文件替换该文件。

## 日志与问题反馈

运行日志位于 `%LOCALAPPDATA%\TodoCheck\logs\todocheck.log`（按 1 MB 滚动，保留 3 份）。程序出现未处理的错误时会记录到日志并弹出托盘提示。反馈问题时，可从托盘菜单选择“打开日志目录”，附上日志文件。

## 使用说明

- 默认面板显示今天的任务，以及之前日期的“历史任务”：所有未完成的，和今天刚完成的（当天保留显示，次日起不再出现）。
- 历史未完成任务悬停时可以“今”（移到今天）或“弃”（放弃，可撤销）。放弃的任务不再出现在今日面板和日历标记中，但仍会在原日期的当日视图中以删除线显示。
- 小鸡的红点和完成庆祝只看**今天**的任务：今天的任务全部完成即庆祝，不受历史任务影响。
- 历史日期只读，未来日期不可选择。
- 点击小鸡打开或收起任务面板；右键小鸡或托盘图标可使用相关菜单。
- 隐藏桌面宠物后，可从系统托盘选择“恢复桌面宠物”。
- “开机启动”默认关闭，可在右键菜单中切换；该设置仅写入当前 Windows 用户的启动项。
- 退出请使用托盘或右键菜单中的“退出 TodoCheck”。
- 同一用户只会运行一个 TodoCheck；重复启动会唤起已在运行的实例并打开今日面板。

## 开发与测试

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest
```

GitHub Actions 会在 Windows、macOS、Linux 上运行同一套测试。macOS 目前可以运行（数据位于 `~/Library/Application Support/TodoCheck`，开机启动使用 LaunchAgent），但尚未作为正式支持平台打包发布。

## v1 范围

v1 只内置 `chicken_default` 小鸡宠物，支持任务新增、编辑、完成、删除撤销、日历查看、桌面位置记忆、完成庆祝、托盘恢复和当前用户开机启动。应用完全离线运行，不包含账号、云同步、多人协作或其他宠物包。
