# TodoCheck 桌面待办宠物

TodoCheck 是一个面向 Windows 的本地桌面待办工具。小鸡宠物常驻桌面，点击即可打开今日任务面板；数据只保存在本机 SQLite 数据库中，不需要安装、配置或连接外部数据库。

## 系统要求

- Windows 10 或 Windows 11
- macOS 13（Ventura）或更高版本，Apple 芯片（安装包）；从源码运行同样需要 macOS 13+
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

## macOS（试用）

macOS 目前可以从源码运行，尚未提供安装包。需要 Python 3.10 或更高版本；macOS 自带的 `python3` 是 3.9，不能使用，请先安装 Python 3.12（`brew install python@3.12` 或从 python.org 下载）。然后在项目目录打开“终端”：

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

之后双击 `start.command` 启动（首次可能需要在“系统设置 → 隐私与安全性”中允许运行）。TodoCheck 以菜单栏应用运行：不显示程序坞图标，点击菜单栏的小鸡图标打开菜单。数据、日志和开机启动的位置见下文。

## 数据、迁移与备份

数据库、设置和日志都放在同一个数据目录：

| 系统 | 数据目录 |
|---|---|
| Windows | `%LOCALAPPDATA%\TodoCheck` |
| macOS | `~/Library/Application Support/TodoCheck` |
| Linux | `$XDG_DATA_HOME/TodoCheck`，未设置时为 `~/.todocheck` |

数据库文件为数据目录下的 `todo.db`，无需任何数据库配置。升级时，如新位置尚无数据库，TodoCheck 会从旧位置复制数据（旧文件保留不动）：Windows 为旧版 `%LOCALAPPDATA%\DailyTodo`，macOS / Linux 为早期版本使用的 `~/.todocheck`；设置文件同样会复制。若数据库损坏，原文件会在同一目录重命名为带时间戳的 `todo.corrupt-*.db` 备份，并通过托盘消息告知备份位置。

数据库结构带版本号。新版本首次打开旧数据库时，会先在同一目录生成 `todo.backup-v<旧版本>-<时间>.db` 备份再升级（保留最近 3 份）。

建议备份时先退出 TodoCheck，再复制 `todo.db`。恢复时也应先退出应用，然后用备份文件替换该文件。

## 日志与问题反馈

运行日志位于数据目录下的 `logs/todocheck.log`（Windows：`%LOCALAPPDATA%\TodoCheck\logs`，macOS：`~/Library/Application Support/TodoCheck/logs`），按 1 MB 滚动，保留 3 份。程序出现未处理的错误时会记录到日志并弹出托盘提示。

**反馈问题**：在托盘菜单或小鸡右键菜单选择“反馈问题…”，会在浏览器中打开本项目的 GitHub 问题表单（已自动填写版本和系统信息，不含个人信息），同时打开日志目录，把 `todocheck.log` 拖进表单即可。提交需要 GitHub 账号。

## 使用说明

- 默认面板显示今天的任务，以及之前日期的“历史任务”：所有未完成的，和今天刚完成的（当天保留显示，次日起不再出现）。
- 历史未完成任务悬停时可以“移到今天”，或点 X 删除（5 秒内可撤销）。
- 小鸡的红点和完成庆祝只看**今天**的任务：今天的任务全部完成即庆祝，不受历史任务影响。
- 历史日期只读，未来日期不可选择。
- 点击小鸡打开或收起任务面板；右键小鸡或托盘图标可使用相关菜单。
- 隐藏桌面宠物后，可从系统托盘选择“恢复桌面宠物”。
- “开机启动”默认关闭，可在右键菜单中切换，只对当前用户生效：Windows 写入当前用户的启动项（`HKCU\...\Run`），macOS 写入 `~/Library/LaunchAgents/app.todocheck.TodoCheck.plist`。如果移动了项目目录或重建了虚拟环境，下次启动时启动项会自动更新为新路径；取消勾选会删除该启动项。
- 退出请使用托盘或右键菜单中的“退出 TodoCheck”。
- 同一用户只会运行一个 TodoCheck；重复启动会唤起已在运行的实例并打开今日面板。
- **检查更新**：启动约 15 秒后及之后每天一次，读取 GitHub 上本项目的最新 Release；有新版本时托盘提示一次，菜单中出现“下载新版本”。这是应用唯一的联网请求，只读取版本号，不上传任何数据，也不会自动下载安装。可在托盘菜单取消勾选“自动检查更新”。

## 打包与发布

安装包由 GitHub Actions 的 `Build` 工作流生成（`.github/workflows/build.yml`）：

- **Windows**：`TodoCheck-<版本>-windows-setup.exe`，安装到当前用户目录，无需管理员权限；卸载会移除程序和开机启动项，保留 `%LOCALAPPDATA%\TodoCheck` 中的任务数据。
- **macOS**：`TodoCheck-<版本>-macos-arm64.dmg`（Apple 芯片，macOS 13+），打开后把 TodoCheck 拖到“应用程序”。安装包未签名，首次打开需在“系统设置 → 隐私与安全性”中点“仍要打开”。
  - **卸载**：建议先在菜单中取消“开机启动”，再把 TodoCheck 拖到废纸篓。如果直接删除，开机启动项会在下次登录时发现程序已不存在并自动清理掉自己。任务数据保留在 `~/Library/Application Support/TodoCheck`，需要时可手动删除。

发布新版本：

1. 修改 `app/version.py` 中的 `__version__`（例如 `0.3.0`）并合并到主分支。
2. 推送同名标签：`git tag v0.3.0 && git push origin v0.3.0`。
3. 工作流会构建两个安装包、对打包后的程序做启动冒烟测试，并创建 GitHub Release。标签与 `__version__` 不一致时构建会失败。

本地打包：`pip install -r requirements-dev.txt` 后执行 `pyinstaller packaging/todocheck.spec --noconfirm`，产物在 `dist/`。

## 开发与测试

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest
```

GitHub Actions 会在 Windows、macOS、Linux 上运行同一套测试。

## v1 范围

v1 只内置 `chicken_default` 小鸡宠物，支持任务新增、编辑、完成、删除撤销、日历查看、桌面位置记忆、完成庆祝、托盘恢复和当前用户开机启动。任务数据只保存在本机，不包含账号、云同步、多人协作或其他宠物包。

## 许可

TodoCheck 的源代码、像素美术素材和文档版权归 songhaohong0713 所有，保留所有权利；任何人都可以免费下载和使用官方发布的安装包。详见 [`LICENSE`](LICENSE)。

安装包中包含的第三方组件（Qt / PySide6、Ark Pixel 字体、Python 运行时、PyInstaller 引导程序）分别遵循各自的许可证，见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) 和 `licenses/` 目录；这些文件也随 Windows 安装目录和 macOS 安装镜像一起分发。
