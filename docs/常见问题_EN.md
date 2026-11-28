# FAQ

[中文](常见问题.md) | English

## Device Not Detected

1. Try a different USB cable that supports data transfer (many cables only charge).
2. Prefer a rear USB port on the motherboard and avoid USB hubs.
3. When the phone prompts **Allow USB debugging**, tap Allow and check **Always allow**.
4. Click **Detect and Repair Drivers** on the **Device & Environment** tab to see official driver guidance.
5. If Windows Device Manager shows a yellow exclamation mark, reinstall the ADB / vendor driver.

## "bin/adb.exe Not Found"

Platform Tools were not placed in `bin/`. Follow `bin/README_EN.md`. The Release exe also needs the official tools under `dist/bin/`.

## Blocked by Low Battery

The safety threshold is 20% by default. This is a hard rule that cannot be skipped — charge the device and try again. Battery level cannot be read in Fastboot mode, so confirm manually that it is charged.

## Firmware Device Mismatch

The `board` / `pre-device` declared by the firmware does not match the device codename. Download firmware that strictly matches your device codename; do not force-flash it and hope for the best.

## Checksum Mismatch

- Confirm the download completed; re-download if necessary;
- Confirm the checksum file has the same name as the firmware and comes from the same source;
- Do not mix checksums from different versions.

The flash button stays disabled on verification failure. This is a protection mechanism, not a bug.

## Backup Failed: Root Required

Partition read-back depends on root or a custom Recovery. Connect under a custom Recovery first, or obtain root and retry. Fastboot / EDL mode does not support read-back.

## What If Flashing Fails Midway?

1. Keep the device connected and enter Fastboot;
2. Click **Resume Flash**;
3. If it keeps failing, stop and export the diagnostic log to file an Issue;
4. If you have a usable backup, use **Roll Back with Selected Backup** to return to the pre-flash state.

## Can 9008 (EDL) Mode Be Flashed?

The tool can detect the 9008 port and guide you to the right driver, but MBN flashing requires a vendor-authorized tool and the matching package. This tool does not bypass vendor authentication and never performs unconfirmed low-level writes.

## Why Does Formatting Data Require Typing Text?

It is the last lock against accidental taps. The operation permanently erases all user data, so it only continues after you manually type `CONFIRM`.

## Are Logs Uploaded?

No. All logs stay local, and exporting a zip requires you to choose the path manually. Review private information before filing an Issue.
