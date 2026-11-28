# Platform Tools 存放目录

中文 | [English](README_EN.md)

出于许可证与体积原因，本仓库**不内置** Google 官方二进制文件。

请把官方 Platform Tools 中的以下文件复制到本目录：

- `adb.exe`
- `fastboot.exe`
- `AdbWinApi.dll`
- `AdbWinUsbApi.dll`

官方下载地址：<https://developer.android.com/tools/releases/platform-tools>

打包发布时，`build.bat` 会把整个 `bin` 目录复制到 `dist/bin/`，程序运行时自动从此处读取命令工具。
