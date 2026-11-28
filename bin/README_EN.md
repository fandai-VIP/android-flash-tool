# Platform Tools Directory

[中文](README.md) | English

For licensing and size reasons, this repository **does not bundle** Google's official binaries.

Copy the following files from the official Platform Tools package into this directory:

- `adb.exe`
- `fastboot.exe`
- `AdbWinApi.dll`
- `AdbWinUsbApi.dll`

Official download: <https://developer.android.com/tools/releases/platform-tools>

When building a release, `build.bat` copies the whole `bin` directory to `dist/bin/`, and the program reads its command-line tools from there at runtime.
