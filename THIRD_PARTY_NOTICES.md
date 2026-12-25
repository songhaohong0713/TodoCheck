# Third-party notices / 第三方组件声明

TodoCheck itself is proprietary (see `LICENSE`). The release builds
include the following third-party components, each under its own
license. The full license texts are in the `licenses/` folder shipped
with TodoCheck.

TodoCheck 本身的许可见 `LICENSE`。发布的安装包中包含以下第三方组件，
它们分别遵循各自的许可证，完整许可文本位于随程序附带的 `licenses/` 目录。

| Component | Version | License | License text | Source |
|---|---|---|---|---|
| Qt for Python (PySide6, shiboken6) | 6.11.1 | LGPL-3.0-only | `licenses/LGPL-3.0.txt`, `licenses/GPL-3.0.txt` | https://code.qt.io/cgit/pyside/pyside-setup.git/ , https://pypi.org/project/PySide6/6.11.1/ |
| Qt libraries (QtCore, QtGui, QtWidgets, QtNetwork, platform plugins) | 6.11.1 (bundled with PySide6) | LGPL-3.0-only | `licenses/LGPL-3.0.txt`, `licenses/GPL-3.0.txt` | https://download.qt.io/official_releases/qt/ , https://code.qt.io/ |
| Ark Pixel Font (12px proportional, zh_CN) | 2026.07.01 | SIL Open Font License 1.1 | `licenses/ArkPixelFont-OFL.txt` | https://github.com/TakWolf/ark-pixel-font |
| Python runtime and standard library | 3.12 / 3.13 | PSF License Agreement (includes notices for bundled libraries such as OpenSSL, zlib, libffi, expat, SQLite) | `licenses/Python-PSF.txt` | https://www.python.org/ |
| PyInstaller bootloader | 6.22.3 | GPL-2.0-or-later with the PyInstaller bootloader exception, which permits distributing the bootloader with programs under any license | `licenses/PyInstaller-COPYING.txt` | https://github.com/pyinstaller/pyinstaller |

## Qt / PySide6 (LGPL-3.0)

TodoCheck uses Qt and PySide6 under the GNU Lesser General Public
License version 3. They are not modified. They are dynamically linked
and shipped as separate library files inside the application folder
(`_internal/PySide6` on Windows, `TodoCheck.app/Contents/Frameworks` on
macOS), so you can replace them with your own compatible build of the
same version. The corresponding source code is available from the
links above; on request the author will also provide it.

TodoCheck 以 LGPL-3.0 使用 Qt 与 PySide6，未做修改。这些库以独立的
动态库文件形式随程序分发，用户可以用自行构建的同版本兼容库替换它们。
对应的源代码可从上表链接获取。

## Ark Pixel Font (OFL-1.1)

The font is bundled unmodified as `ark-pixel-12px-proportional-zh_cn.ttf`.
Copyright information and the full license are in
`licenses/ArkPixelFont-OFL.txt` (also at
`app/resources/fonts/LICENSE-OFL`).
