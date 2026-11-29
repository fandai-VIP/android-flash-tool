# Android Flash Tool (Lossless Flash Utility)

[中文](README.md) | English

> 📚 [Quick Navigation / 快捷跳转目录](INDEX.md) — Can't find the main program? Jump directly to `src/main.py` and all docs.

> A general-purpose Windows desktop flashing utility for Android devices, built on the official ADB / Fastboot protocols. Open source, ad-free, stability first.

> ## ⚠️ Disclaimer
>
> **Flashing is risky. This software is for technical exchange only!** Improper operation may brick the device, erase the baseband, or permanently lose data.
> The author and contributors are not liable for any device damage, data loss, or indirect damages arising from use.
> Read the full [Disclaimer](docs/免责声明_EN.md) before use, and back up your important data yourself.

---

## Introduction

Many flashing tools look flashy but cut corners on safety. This project has a single design goal: **we would rather stop you than let you turn your phone into a brick.**

All dangerous operations are centralized in `SafetyGuard`: the flash button is disabled when the device codename does not match, firmware verification fails, or the battery is too low. Erase, flash, and format operations all require secondary confirmation, and high-risk partitions require typing `CONFIRM` manually.

## Features

- **Automatic device and environment detection**: Android / Recovery / Fastboot / Qualcomm 9008 (EDL); reads codename, Android version, bootloader lock state, and partition table; driver checks with links to official guides; hard block below 20% battery.
- **Multi-layer firmware verification**: supports OTA-style ZIP, partition IMG, and Qualcomm MBN; parses the device declared by the firmware; MD5 / SHA256 integrity checks with optional official checksum comparison; flashing disabled on failure.
- **Lossless backup and restore**: archives named `model_timestamp`; full or custom partition selection; manifest with hash re-verification; beginner mode forces backup of EFS, baseband, and other critical partitions.
- **Dual-mode flashing engine**: the beginner wizard exposes only safe options; advanced mode supports single-partition flashing, custom Recovery, and Magisk.
- **Atomic writes and resume**: verification after every partition, immediate pause with a saved checkpoint on failure, then resume or roll back.
- **Rescue and helper tools**: one-click reboot modes, cache wipe, format Data (typed confirmation), rescue-guide index, and diagnostic log export.
- **Bilingual UI**: Chinese by default; the **Language** drop-down in the toolbar switches to English instantly. The preference is saved to the config and restored on next launch. The confirmation token follows the language (Chinese `确认执行` / English `CONFIRM`), and safety rules never relax.
- **Android Material You home screen**: no iOS icons or dynamic island; Android status bar, task pill, self-drawn adaptive icons and a Material You wallpaper. Task progress is visible on every page.
- **One-Tap Android Flash**: pick a target from Android 1 to the latest (Android 17). The tool checks installed version, bootloader state, battery and firmware-declared model, then verifies, backs up and flashes automatically.

## UI Preview

```
┌──────────────────────────────────────────────────────────────────┐
│ ⚠ Disclaimer: flashing is risky...                              │
│ Mode: [Beginner v]   Language: [English v]   [Rescan Device]     │
│ ┌ Device Status ───────────────────────────────────────────────┐ │
│ │ State: Fastboot  Model: Pixel 7  Codename: panther  Battery:76%│
│ └──────────────────────────────────────────────────────────────┘ │
│ [Device][Firmware][Backup][Flash][Rescue][Log]                   │
│ Flash tab: plan table + safety hints + progress + Start/Resume   │
└──────────────────────────────────────────────────────────────────┘
```

See the [User Guide](docs/使用教程_EN.md) for screenshots and the full workflow.

## Downloads

- Source: `git clone https://github.com/fandai-VIP/android-flash-tool.git`
- Stable exe: the **Releases** page on the right side of the repository (built automatically from tags).
- Official Platform Tools: <https://developer.android.com/tools/releases/platform-tools>

> This repository does not bundle Google's official binaries. Download them yourself and place them in `bin/`.

## Quick Start

```bat
git clone https://github.com/fandai-VIP/android-flash-tool.git
cd android-flash-tool
pip install -r requirements.txt
python -m src.main
```

Build a single-file exe:

```bat
build.bat
```

See the [User Guide](docs/使用教程_EN.md) for details, and [FAQ](docs/常见问题_EN.md) if a flash fails.

## Safety Rules

1. Every erase or flash operation requires at least one secondary confirmation.
2. Flashing is disabled by default when the device does not match, verification fails, or the battery is low.
3. Formatting Data or rewriting the partition table requires typing `CONFIRM`.
4. System partitions are never modified silently without telling the user.

These rules live in `src/core/safety.py` and must not be bypassed by contributors.

## Project Structure

```
android-flash-tool/
├── src/                  # Application source
│   ├── ui/               # PyQt5 UI layer
│   ├── core/             # ADB/Fastboot wrappers, flash engine, backup, safety gate
│   └── utils/            # Hashing, logging, config, driver detection
├── bin/                  # Official Platform Tools go here (not distributed)
├── docs/                 # User guide, FAQ, compatibility list
├── .github/workflows/    # CI and release automation
├── .github/ISSUE_TEMPLATE/
├── README.md / README_EN.md
├── LICENSE
├── requirements.txt
├── build.bat
└── CONTRIBUTING.md / CONTRIBUTING_EN.md
```

## How to Use

1. Download the official Platform Tools and copy `adb.exe`, `fastboot.exe`, and the DLLs into `bin/`.
2. Enable USB debugging on the phone and connect it; authorize the connection on first attach.
3. Detect the device on the **Device** tab; charge first if the battery is below 20%.
4. Pick firmware on the **Firmware** tab; enter the official SHA256 if you have one.
5. Beginners: **Tools → Beginner Wizard**. Advanced users can choose partitions on the Backup tab.
6. Build a plan on the **Flash** tab, confirm each item, and start. On failure, use **Resume** or roll back the backup.

## Disclaimer

This project is provided "as is", without any express or implied warranty. Flashing is a high-risk operation; **you accept all consequences**. Full text: [docs/免责声明_EN.md](docs/免责声明_EN.md).

## Contributing

Issues and pull requests are welcome. Please read [CONTRIBUTING_EN.md](CONTRIBUTING_EN.md), follow PEP8, and include real-device test records. Bug reports must include device model, system version, and the full error log.

## Tool Matrix

- Android flashing tool: this repository
- iOS official-firmware tool: [iOS-Flash-Tool](https://github.com/fandai-VIP/iOS-Flash-Tool)

## License

Released under the [MIT License](LICENSE).
