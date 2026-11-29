"""轻量级中英双语支持。

设计目标：
1. 默认中文（zh-CN），可切换英文（en-US）；语言偏好写入 Config 持久化。
2. 翻译表以中文原文作为键，未收录的文本原样显示，避免改一处漏一处导致界面缺失。
3. 与核心层解耦：核心层只产出中文文本，界面在展示前统一走 tr() 翻译。
"""

from __future__ import annotations

from typing import Dict, Optional

LANG_ZH = "zh-CN"
LANG_EN = "en-US"
SUPPORTED_LANGUAGES = ((LANG_ZH, "中文"), (LANG_EN, "English"))

# 英文翻译表。键为界面中出现的中文原文；缺失的键原样返回中文。
TRANSLATIONS: Dict[str, str] = {
    # 通用
    "Android Flash Tool - 无损刷机工具": "Android Flash Tool - Lossless Flash Utility",
    "Android Flash Tool": "Android Flash Tool",
    "无损刷机工具": "Lossless Flash Utility",
    "工具": "Tools",
    "日志": "Log",
    "就绪": "Ready",
    "未知": "Unknown",
    "浏览…": "Browse…",
    "确认执行": "CONFIRM",
    "是": "Yes",
    "否": "No",
    "确定": "OK",
    "取消": "Cancel",
    "中文": "Chinese",
    "English": "English",
    "语言": "Language",

    # 免责声明
    "免责声明": "Disclaimer",
    "刷机有风险，操作不当可能导致设备变砖或数据永久丢失。\n\n"
    "本软件仅用于技术交流，作者不对任何设备损坏或数据丢失承担责任。\n"
    "使用前请完整阅读 README.md 中的免责声明，并自行备份重要数据。":
        "Flashing is risky. Improper operation may brick your device or cause permanent data loss.\n\n"
        "This software is for technical exchange only. The author is not liable for any device damage "
        "or data loss.\nPlease read the full disclaimer in README.md and back up important data before use.",
    "⚠ 免责声明：刷机有风险！本软件仅作技术交流，作者不承担设备损坏与数据丢失责任。"
    "操作前请完整备份并阅读文档。":
        "⚠ Disclaimer: Flashing is risky! This software is for technical exchange only; the author "
        "is not liable for device damage or data loss. Back up and read the docs before proceeding.",

    # 主界面
    "工作模式：": "Work mode:",
    "新手引导模式": "Beginner guided mode",
    "高级模式": "Advanced mode",
    "重新检测设备": "Re-detect device",
    "设备与环境": "Device & Environment",
    "固件校验": "Firmware Verification",
    "备份与还原": "Backup & Restore",
    "刷机": "Flash",
    "救砖与工具": "Rescue & Tools",
    "新手引导向导": "Beginner Wizard",

    # 设备页
    "设备状态与模式切换": "Device Status & Mode Switch",
    "重启开机": "Reboot to System",
    "进入 Recovery": "Enter Recovery",
    "进入 Fastboot": "Enter Fastboot",
    "进入 9008(EDL)": "Enter 9008 (EDL)",
    "检测并修复驱动": "Detect & Fix Drivers",
    "ADB 驱动说明": "ADB Driver Guide",
    "高通驱动说明": "Qualcomm Driver Guide",
    "联发科驱动说明": "MediaTek Driver Guide",
    "提示：电量低于 20% 会强制禁止刷机；检测不到的设备请确认 USB 数据线、"
    "USB 调试开关与厂商驱动。EDL 模式需要高通 HS-USB QDLoader 驱动。":
        "Tip: Flashing is blocked when battery is below 20%. If no device is detected, check the USB "
        "cable, USB debugging and OEM drivers. EDL mode requires the Qualcomm HS-USB QDLoader driver.",

    # 固件页
    "选择固件": "Select Firmware",
    "选择卡刷 ZIP / 分区 IMG / 高通 MBN": "Select OTA ZIP / partition IMG / Qualcomm MBN",
    "固件文件 (*.zip *.img *.mbn)": "Firmware files (*.zip *.img *.mbn)",
    "官方 SHA256（可选）：": "Official SHA256 (optional):",
    "留空则读取固件同目录的 .sha256 / .md5 文件":
        "Leave empty to use the .sha256 / .md5 file next to the firmware",
    "校验固件": "Verify Firmware",
    "校验结果、机型匹配信息与警告会显示在这里。":
        "Verification results, model match info and warnings appear here.",
    "固件校验": "Firmware Verification",
    "请先选择固件文件": "Please select a firmware file first",
    "请先检测设备，以便校验机型匹配": "Please detect the device first to verify model matching",
    "正在校验固件…": "Verifying firmware…",
    "文件：": "File: ",
    "格式：": "Format: ",
    " | 大小：": " | Size: ",
    " 字节": " bytes",
    "声明机型：": "Declared model: ",
    "校验来源：": "Hash source: ",
    "未知": "Unknown",
    "[错误] ": "[Error] ",
    "[警告] ": "[Warning] ",
    "结论：": "Result: ",
    "通过": "Passed",
    "未通过，禁止刷机": "Failed - flashing blocked",
    "未通过": "Failed",
    "固件校验完成": "Firmware verification complete",

    # 备份页
    "备份关键分区": "Back Up Critical Partitions",
    "备份全部分区": "Back Up All Partitions",
    "校验所选备份": "Verify Selected Backup",
    "用所选备份回滚": "Restore from Selected Backup",
    "刷新列表": "Refresh List",
    "关键分区（EFS / 基带 / NV 等）一旦丢失通常无法软件修复。"
    "新手模式下未完成备份将禁止刷机。":
        "Critical partitions (EFS / modem / NV, etc.) usually cannot be repaired by software once lost. "
        "Flashing is blocked in beginner mode until a backup is made.",
    "备份": "Backup",
    "当前设备没有可备份的分区，或尚未检测到设备":
        "No backup-able partitions found, or no device detected",
    "备份完成": "Backup Complete",
    "备份目录：": "Backup directory: ",
    "已备份 ": " partitions backed up: ",
    " 个分区": "",
    "备份失败": "Backup Failed",
    "校验备份": "Verify Backup",
    "请先选择一个备份目录": "Please select a backup directory first",
    "备份完整，可用于还原。": "Backup is intact and ready for restore.",
    "回滚": "Restore",
    "备份目录：": "Backup directory: ",
    "回滚备份到设备": "Restore backup to device",
    "回滚完成": "Restore complete",
    "回滚失败，请查看日志": "Restore failed, see log",

    # 刷机页
    "生成刷机计划": "Build Flash Plan",
    "开始刷机": "Start Flashing",
    "断点续刷": "Resume Flash",
    "回滚备份": "Restore Backup",
    "分区": "Partition",
    "镜像": "Image",
    "风险": "Risk",
    "状态": "Status",
    "安全检查通过，可以开始刷机。请再次确认电量与固件来源。":
        "Safety checks passed. You may start flashing. Please re-check battery level and firmware source.",
    "刷机已禁用：": "Flashing disabled: ",
    "提醒：": "Note: ",
    "刷机计划": "Flash Plan",
    "请先完成固件校验": "Please verify the firmware first",
    "高风险": "High risk",
    "常规": "Normal",
    "待执行": "Pending",
    "进行中": "In progress",
    "已完成": "Done",
    "失败": "Failed",
    "请先生成刷机计划": "Please build a flash plan first",
    "即将按顺序刷写 ": "About to flash ",
    " 个分区，确认继续？": " partitions in order. Continue?",
    "正在刷写 ": "Flashing ",
    "刷机完成，建议重启设备并验证系统状态": "Flash complete. Reboot and verify the system.",
    "所有分区刷写成功，请手动重启设备。": "All partitions flashed successfully. Please reboot manually.",
    "刷机失败，已保留检查点": "Flash failed. Checkpoint preserved.",
    "刷机已暂停": "Flashing Paused",

    # 工具页
    "清除缓存": "Wipe Cache",
    "格式化 Data": "Format Data",
    "下载 Platform Tools": "Download Platform Tools",
    "救砖教程索引：请阅读 docs/使用教程.md 与 docs/常见问题.md；"
    "不同机型的线刷流程差异较大，务必以机型社区教程为准。":
        "Rescue guide index: see docs/使用教程.md and docs/常见问题.md. Fastboot procedures vary "
        "greatly by device - always follow your device community guide.",
    "将清除设备缓存分区，可能导致首次开机变慢。":
        "This will wipe the cache partition and may slow down the first boot.",
    "设备内部存储与所有应用数据将被永久删除，且无法恢复。":
        "Internal storage and all app data will be permanently deleted and cannot be recovered.",
    "请先将设备重启到 Fastboot 模式后重试": "Please reboot to Fastboot mode first and retry",
    "缓存已清除": "Cache wiped",
    "已发送清除缓存指令": "Cache wipe command sent",
    "Data 分区已格式化": "Data partition formatted",

    # 对话框与状态
    "操作失败": "Operation Failed",
    "环境检测": "Environment Check",
    "重启设备": "Reboot Device",
    "确定要把设备重启到「": "Reboot device to ",
    "」模式吗？": " mode?",
    "已发送重启指令：": "Reboot command sent: ",
    "正在检测设备…": "Detecting device…",
    "设备已连接": "Device connected",
    "未检测到设备，请检查连接与驱动": "No device detected. Check connection and drivers",

    # 设备卡片 / 控件
    "设备状态": "Device Status",
    "连接状态": "Connection",
    "设备号": "Serial",
    "机型": "Model",
    "代号": "Codename",
    "安卓版本": "Android Version",
    "BL 锁状态": "Bootloader",
    "电量": "Battery",
    "分区数量": "Partitions",
    "已锁定": "Locked",
    "已解锁": "Unlocked",
    "（充电中）": " (charging)",
    "开机模式 (ADB)": "System mode (ADB)",
    "高通 9008 (EDL)": "Qualcomm 9008 (EDL)",
    "未连接": "Not connected",
    "运行日志会显示在这里，导出诊断包可提交到 GitHub Issue。":
        "Runtime logs appear here. Export a diagnostic bundle for GitHub Issues.",
    "清空显示": "Clear",
    "导出诊断包…": "Export Diagnostics…",
    "导出诊断包": "Export Diagnostics",
    "Zip 文件 (*.zip)": "Zip files (*.zip)",
    "诊断包已导出：": "Diagnostics exported: ",
    "诊断包导出失败：": "Diagnostics export failed: ",

    # 新手向导
    "新手刷机引导": "Beginner Flash Wizard",
    "第 1 步：阅读免责声明": "Step 1: Read the Disclaimer",
    "刷机有风险，操作不当可能导致设备变砖或数据永久丢失。\n\n"
    "本软件仅用于技术交流，作者不对设备损坏与数据丢失承担责任。\n"
    "请确认你已自行备份重要资料，并了解机型对应的刷机流程。":
        "Flashing is risky. Improper operation may brick your device or cause permanent data loss.\n\n"
        "This software is for technical exchange only. The author is not liable for any device damage "
        "or data loss.\nPlease confirm you have backed up important data and understand your device's "
        "flashing procedure.",
    "我已阅读并理解上述免责声明": "I have read and understand the disclaimer above",
    "第 2 步：检测设备": "Step 2: Detect Device",
    "重新检测": "Re-detect",
    "请将设备连接到电脑，并根据提示进入对应模式。":
        "Connect your device to the PC and enter the requested mode.",
    "检测失败：": "Detection failed: ",
    "状态：": "Status: ",
    "型号：": "Model: ",
    "代号：": "Codename: ",
    "电量：": "Battery: ",
    "第 3 步：选择并校验固件": "Step 3: Select & Verify Firmware",
    "选择官方或可信来源的卡刷 ZIP / IMG": "Select an OTA ZIP / IMG from an official or trusted source",
    "固件 (*.zip *.img *.mbn)": "Firmware (*.zip *.img *.mbn)",
    "请先连接设备并选择固件": "Please connect the device and select firmware first",
    "校验异常：": "Verification error: ",
    "第 4 步：备份关键分区": "Step 4: Back Up Critical Partitions",
    "立即备份关键分区": "Back Up Critical Partitions Now",
    "EFS、基带等分区无法软件修复，刷机前必须备份。":
        "EFS, modem and similar partitions cannot be repaired by software - back them up before flashing.",
    "未检测到可备份的关键分区；若设备已 root，请回主界面执行全分区备份。":
        "No critical partitions detected. If rooted, return to the main window for a full backup.",
    "备份异常：": "Backup error: ",
    "备份完成：": "Backup complete: ",
    "第 5 步：最终确认": "Step 5: Final Confirmation",
    "在此输入：确认执行": "Type: CONFIRM",
    "接下来将进入 Fastboot 模式并按计划刷机。刷写过程中请勿断开 USB。\n"
    "请输入「确认执行」以继续：":
        "The device will enter Fastboot mode and be flashed per the plan. Do not disconnect USB.\n"
        "Type CONFIRM to continue:",

    # 安全门控（会直接显示在界面上）
    "未检测到设备": "No device detected",
    "尚未选择并校验固件": "No firmware selected or verified yet",
    "固件未通过完整性校验，新手模式禁止刷机":
        "Firmware integrity check failed - flashing blocked in beginner mode",
    "固件未通过完整性校验，请确认来源可靠":
        "Firmware integrity check failed - please confirm the source is trustworthy",
    "电量不足：当前 ": "Battery too low: current ",
    "%，低于安全阈值 ": "%, below safety threshold ",
    "电量偏低（": "Battery low (",
    "%），建议充电后再刷机": "%) - charge before flashing",
    "无法读取电量，请确认设备电量充足": "Battery level unavailable - please ensure sufficient charge",
    "MBN 固件仅允许在 9008(EDL) 模式下刷写":
        "MBN firmware can only be flashed in 9008 (EDL) mode",
    "设备处于 9008 模式，普通 ADB/Fastboot 固件无法刷写":
        "Device is in 9008 mode; regular ADB/Fastboot firmware cannot be flashed",
    "新手模式必须先备份关键分区：": "Beginner mode requires a critical-partition backup first: ",
    "Bootloader 处于锁定状态，卡刷包可能无法刷入":
        "Bootloader is locked; the OTA package may fail to flash",
    "高风险操作：": "High-risk operation: ",
    "此操作不可撤销，可能导致设备变砖或数据永久丢失。\n如确认继续，请在下方输入：":
        "This operation is irreversible and may brick the device or cause permanent data loss.\n"
        "To continue, type below: ",
    "危险操作确认 - ": "Confirm dangerous operation - ",
    "即将刷写分区：": "About to flash partition: ",
    "镜像文件：": "Image file: ",
    "刷写过程中请勿断开 USB 或关闭程序。确认继续吗？":
        "Do not disconnect USB or close the app during flashing. Continue?",
    "刷写确认": "Flash Confirmation",
    "刷机预检": "Flash preflight",

    # 固件校验消息
    "固件解析失败：": "Firmware parse failed: ",
    "固件校验码不匹配（": "Firmware checksum mismatch (",
    "未找到校验文件，无法验证固件完整性；建议放入同目录 .sha256 文件。":
        "No checksum file found; integrity cannot be verified. Add a .sha256 file next to the firmware.",
    "固件解压失败：": "Firmware extraction failed: ",
    "机型不匹配：设备为 ": "Model mismatch: device is ",
    "，固件为 ": ", firmware is ",
    "MBN 属于高通底层固件，仅建议在 EDL 模式下由线刷工具使用。":
        "MBN is low-level Qualcomm firmware; use it in EDL mode with a Qualcomm flash tool.",

    # 核心层消息（部分会进入弹窗或日志面板）
    "(无后缀)": "(no extension)",
    "分区刷写成功：%s": "Partition %s flashed successfully",
    "分区备份失败 %s: %s": "Backup failed for partition %s: %s",
    "分区备份完成：%s (%s bytes)": "Partition %s backed up (%s bytes)",
    "分区备份需要在开机/Recovery 模式下进行；Fastboot/EDL 不支持回读":
        "Partition backup requires system/Recovery mode; readback is not supported in Fastboot/EDL",
    "刷机前请先将设备重启到 Fastboot 模式": "Reboot the device to Fastboot mode before flashing",
    "刷机完成": "Flash Complete",
    "刷机已暂停，未刷写的分区保持原状。\n": "Flashing paused; unflashed partitions are unchanged.\n",
    "刷机计划为空，请检查固件或分区选择": "Flash plan is empty - check firmware or partition selection",
    "刷机计划完成：%s": "Flash plan finished: %s",
    "刷机计划已生成：%d 个任务，模式=%s": "Flash plan generated: %d tasks, mode=%s",
    "刷机预检：%s | 拒绝=%s": "Flash preflight: %s | blocked=%s",
    "同意": "Approved",
    "回滚在分区 %s 失败": "Restore failed at partition %s",
    "回滚要求设备处于 Fastboot 模式": "Restore requires Fastboot mode",
    "回读结果为空": "Readback returned no data",
    "固件中没有可刷写的镜像文件。": "No flashable images found in the firmware.",
    "固件完整性校验通过：%s": "Firmware integrity verified: %s",
    "固件尚未解压，无法生成刷机计划": "Firmware not extracted yet - cannot build flash plan",
    "固件已解压到 %s，共 %d 个镜像": "Firmware extracted to %s, %d images",
    "固件未声明适配机型，请确认来源可靠。": "Firmware declares no compatible model - verify the source.",
    "备份分区需要 root 权限或自定义 Recovery，请先获取权限":
        "Partition backup requires root or custom Recovery",
    "备份校验": "Backup Verification",
    "备份校验失败，拒绝回滚：%s": "Backup verification failed - restore refused: %s",
    "备份目录缺少 manifest.json": "Backup directory is missing manifest.json",
    "实际 ": "actual ",
    "工作模式切换为 %s": "Work mode changed to %s",
    "恢复检查点：%s": "Restoring checkpoint: %s",
    "拒绝": "Rejected",
    "拦截": "Blocked",
    "新手引导向导已打开": "Beginner wizard opened",
    "无": "none",
    "无法读取设备代号，请手动确认固件是否对应本机。":
        "Cannot read device codename - manually confirm firmware compatibility.",
    "未注册确认器，操作被拒绝：%s": "No confirmer registered - operation refused: %s",
    "校验文件 %s 解析失败：%s": "Checksum file %s parse failed: %s",
    "校验码不匹配": "checksum mismatch",
    "检查点已保存：%s": "Checkpoint saved: %s",
    "没有任何分区备份成功": "No partition was backed up successfully",
    "没有可备份的分区": "No backup-able partitions",
    "没有可续刷的任务": "No pending tasks to resume",
    "用户中止刷机，已保留检查点": "Flashing aborted by user; checkpoint preserved",
    "用户拒绝刷写确认": "Flash confirmation declined by user",
    "用户拒绝高风险分区确认": "High-risk partition confirmation declined by user",
    "确认回调异常：%s": "Confirmation callback error: %s",
    "确认结果：%s -> %s": "Confirmation result: %s -> %s",
    "设备必须处于 Fastboot 模式才能刷机": "Device must be in Fastboot mode to flash",
    "设备未连接": "Device not connected",
    "请检查 USB 连接后选择「续刷」，或使用备份执行回滚。":
        "Check the USB connection and resume, or restore from a backup.",
    "跳过无法识别的镜像：%s": "Skipping unrecognized image: %s",
    "还原失败：设备不在 Fastboot 模式": "Restore failed: device is not in Fastboot mode",

    # 驱动检测与环境消息
    "重启设备到 %s": "Rebooting device to %s",
    "adb 不存在": "adb not found",
    "流式命令 -> rc=%s (%.2fs)": "Stream command -> rc=%s (%.2fs)",
    "命令 %s -> rc=%s (%.2fs)": "Command %s -> rc=%s (%.2fs)",
    "命令失败：%s | %s": "Command failed: %s | %s",
    "设备检测完成：模式=%s 代号=%s 电量=%s": "Detection complete: mode=%s codename=%s battery=%s",
    "准备刷写分区 %s <- %s": "Flashing partition %s <- %s",
    "准备擦除分区 %s": "Erasing partition %s",
    "准备格式化分区 %s": "Formatting partition %s",
    "未找到 bin/adb.exe，请先把官方 Platform Tools 放入 bin 目录。":
        "bin/adb.exe not found. Put the official Platform Tools in the bin directory.",
    "ADB 正常": "ADB OK",
    "未检测到处于开机/Recovery 的设备": "No device in system/Recovery mode detected",
    "ADB 检测：%s": "ADB check: %s",
    "未找到 bin/fastboot.exe。": "bin/fastboot.exe not found.",
    "未检测到 Fastboot 设备": "No Fastboot device detected",
    "检测到 9008 端口": "9008 port detected",
    "未检测到 9008 端口": "No 9008 port detected",
    "bin 目录缺少官方 Platform Tools，请从 Google 官网下载后解压到 bin。":
        "bin/ lacks official Platform Tools. Download from Google and extract into bin/.",
    "未发现任何设备：请确认 USB 线支持数据传输、已开启 USB 调试，并安装对应驱动。":
        "No device found: use a data-capable USB cable, enable USB debugging and install drivers.",
    "设备处于 9008 模式，需安装高通 HS-USB QDLoader 驱动后才能使用线刷工具。":
        "Device is in 9008 mode. Install the Qualcomm HS-USB QDLoader driver before flashing.",
    "未知引导项：%s": "Unknown boot entry: %s",
    "串口枚举失败：%s": "Serial port enumeration failed: %s",
    "端口": "Port",
    "日志系统已初始化，目录：%s": "Logging initialized at %s",
    "诊断包已导出：%s": "Diagnostics exported: %s",
    "Android Flash Tool 诊断包。提交 Issue 前请自行检查并删除隐私信息。\n":
        "Android Flash Tool diagnostics. Review and remove private information before filing an Issue.\n",

    # Android 主屏风格
    "主屏幕": "Home Screen",
    "主屏": "Home",
    "时钟": "Clock",
    "系统状态": "System Status",
    "快捷控制": "Quick Controls",
    "检测": "Detect",
    "检测设备": "Detect Device",
    "驱动": "Drivers",
    "设备": "Device",
    "固件": "Firmware",
    "救砖": "Rescue",
    "DFU 指南": "DFU Guide",
    "向导": "Wizard",
    "Android 无损刷机模式": "Android Lossless Flash Mode",
    "未检测到设备": "No device detected",
    "等待任务": "Waiting for task",
    "准备中": "Preparing",
    "任务失败": "Task failed",
    "备份分区": "Backing up partitions",
    "正在刷机": "Flashing",
    "Bootloader 处于锁定状态，无法刷入镜像。": "Bootloader is locked; images cannot be flashed.",
    "Fastboot": "Fastboot",
    "Recovery": "Recovery",
    "一键刷 Android": "One-Tap Android Flash",
    "一键刷机": "One-Tap Flash",
    "一键刷机完成": "One-tap flash complete",
    "一键刷机完成，请手动重启设备并验证系统状态。": "One-tap flash complete. Reboot the device manually and verify the system.",
    "个分区": "partition(s)",
    "从 Android 1 到最新版选择目标系统，工具会根据设备信息判断能否刷入。请选择与该版本一致的官方固件；本工具不下载第三方 ROM。": "Choose a target from Android 1 to the latest release. The tool checks your device information before flashing. Select an official firmware matching that version; no third-party ROMs are downloaded.",
    "兼容性提示": "Compatibility note",
    "兼容性：": "Compatibility: ",
    "刷机前自动备份关键分区（推荐）": "Back up critical partitions before flashing (recommended)",
    "刷机失败，已保留检查点。": "Flashing failed; the checkpoint has been kept.",
    "即将自动检测设备并刷入 %s，过程中请勿断开 USB。": "The device will be detected and flashed to %s. Do not disconnect USB during the process.",
    "固件声明机型 %s 与检测到的 %s 不一致。": "Firmware declares model %s but the detected device is %s.",
    "固件校验失败": "Firmware verification failed",
    "备份失败，已中止一键刷机。": "Backup failed. One-tap flash aborted.",
    "安全门控拦截：": "Blocked by safety guard: ",
    "官方 SHA256（可选）": "Official SHA256 (optional)",
    "官方固件包": "Official firmware package",
    "开始一键刷机": "Start One-Tap Flash",
    "当前设备模式不支持刷机，请重启到 Fastboot 模式。": "Current device mode does not support flashing. Reboot into Fastboot mode.",
    "快捷开关": "Quick tiles",
    "我已确认电量充足": "I confirm the battery is sufficiently charged",
    "无法读取完整机型信息，请人工核对固件是否匹配。": "Full model information is unavailable. Please verify firmware compatibility manually.",
    "无法读取电量，请自行确认电量充足。": "Battery level unavailable. Please confirm the battery is sufficiently charged.",
    "未检测到设备，请先连接设备。": "No device detected. Connect the device first.",
    "未知的目标版本，请重新选择。": "Unknown target version. Please select again.",
    "电量低于 20%，请先充电后再刷机。": "Battery below 20%. Charge before flashing.",
    "目标 Android 版本": "Target Android version",
    "目标版本低于当前系统 Android %s，可能被防回滚机制阻止。": "Target is lower than the installed Android %s and may be blocked by anti-rollback.",
    "等待设备检测结果": "Waiting for device detection",
    "解析固件与校验完整性": "Parsing firmware and verifying integrity",
    "设备不兼容：": "Device incompatible: ",
    "请先确认设备电量充足": "Confirm the battery is sufficiently charged first",
    "请先选择官方固件包": "Select an official firmware package first",
    "请手动重启设备": "Reboot the device manually",
    "读取设备信息": "Reading device information",
    "跨多个大版本升级，请确认固件与当前底层版本兼容。": "Upgrading across multiple major versions. Verify firmware compatibility with the current bootloader.",
    "阶段进度": "Stage progress",
}


class I18n:
    """语言状态容器。"""

    def __init__(self, language: str = LANG_ZH) -> None:
        self.language = language if language in (LANG_ZH, LANG_EN) else LANG_ZH

    def set(self, language: str) -> None:
        self.language = language if language in (LANG_ZH, LANG_EN) else LANG_ZH

    def tr(self, text: str) -> str:
        """按当前语言翻译；英文模式下未收录的文本原样返回。"""
        if self.language == LANG_EN:
            return TRANSLATIONS.get(text, text)
        return text


_current = I18n()


def set_language(language: str) -> None:
    global _current
    _current.set(language)


def get_language() -> str:
    return _current.language


def tr(text: str) -> str:
    """当前语言的翻译入口。"""
    return _current.tr(text)


def load_from_config(config) -> None:
    """从 Config 读取语言偏好。"""
    set_language(str(config.get("language", LANG_ZH)))
