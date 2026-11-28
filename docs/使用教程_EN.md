# User Guide

[中文](使用教程.md) | English

> ⚠ Flashing is risky. Before you begin, read this guide and the [Disclaimer](免责声明_EN.md) in full, and make sure important data is backed up.

## 0. Prepare the Environment

1. Install Python 3.10+ (only needed to run from source; skip if using the Release exe).
2. Download [Platform Tools](https://developer.android.com/tools/releases/platform-tools) from Google's official site.
3. Copy `adb.exe`, `fastboot.exe`, `AdbWinApi.dll`, and `AdbWinUsbApi.dll` into `bin/`.
4. Install the USB driver from your phone's manufacturer. Qualcomm 9008 mode additionally needs the HS-USB QDLoader driver.
5. Enable **Developer options → USB debugging** on the phone and tap **Allow** on first connection.

## 1. Launch the Program

```bat
python -m src.main
```

Or double-click `dist/AndroidFlashTool.exe`. A red disclaimer banner stays at the top of the home screen, and a confirmation dialog appears on first launch.

### Switching Language

The toolbar next to **Mode** has a **Language** drop-down:

- **中文**: the default language on first launch.
- **English**: switching updates the entire interface instantly — menus, buttons, hints, safety-block reasons, and log messages.

The choice is saved to the config file and restored on the next launch. Note that **the token you must type for high-risk operations changes with the language**: `确认执行` in Chinese, `CONFIRM` in English. Enter the text currently shown in the UI.

## 2. Detect the Device

Open the **Device & Environment** tab and click **Rescan Device**.

The tool detects the current mode automatically:

| Mode | Description |
| --- | --- |
| ADB | System booted normally with USB debugging authorized |
| Recovery | Custom Recovery (highest backup success rate) |
| Fastboot | Bootloader screen; recommended mode for writing partitions |
| 9008 (EDL) | Qualcomm low-level rescue mode; needs a dedicated flashing tool |

If the battery is below 20%, the flash button is forcibly disabled. If the battery level cannot be read, confirm manually that it is sufficiently charged.

## 3. Verify Firmware

Open the **Firmware Verification** tab:

1. Select an OTA-style ZIP, a partition IMG, or a Qualcomm MBN.
2. Enter the official SHA256 if you have it; otherwise the tool looks for a `.sha256` / `.md5` file in the same directory.
3. Click **Verify Firmware**.

Any of the following will disable the flash button:

- The device declared by the firmware does not match the device codename;
- The checksum does not match;
- The format cannot be recognized or the archive is corrupted.

## 4. Back Up

Open the **Backup & Restore** tab:

- **Beginners**: use **Tools → Beginner Wizard**; step 4 forces a backup of critical partitions.
- **Advanced**: click **Back Up Critical Partitions** or **Back Up All Partitions** manually.

The backup folder is named `model_timestamp` and contains `manifest.json` with SHA256 hashes. Before flashing, click **Verify Selected Backup** to confirm it can be restored.

> Reading back partitions requires root or a custom Recovery. This is not possible in Fastboot / EDL mode; the tool will say so clearly and will not pretend the backup succeeded.

## 5. Flash

### Beginner Mode

**Tools → Beginner Wizard**, then follow the pages in order: disclaimer → device → firmware → backup → type `确认执行`.

### Advanced Mode

1. Select **Advanced Mode** in the mode drop-down.
2. Reboot the device into Fastboot (the tool provides a button).
3. Click **Build Flash Plan** on the **Flash** tab.
4. Review the partition list and risk flags; high-risk partitions require typing `CONFIRM` one by one.
5. Click **Start Flashing** and confirm each dialog.

Do not disconnect USB or close the program while flashing. A checkpoint is written after every partition.

## 6. Interruption and Rollback

- After a failure or interruption, reconnect the device in Fastboot and click **Resume Flash**.
- To return to the pre-flash state, select a backup folder on the **Backup & Restore** tab, click **Roll Back with Selected Backup**, and type the confirmation text as prompted.

## 7. Export Diagnostic Logs

Open the **Log** tab → **Export Diagnostics…** and attach the generated zip to a GitHub Issue. Review and remove private information such as serial numbers and IMEIs before submitting.
