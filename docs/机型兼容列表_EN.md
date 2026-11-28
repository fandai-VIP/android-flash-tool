# Device Compatibility List

[中文](机型兼容列表.md) | English

This tool is based on standard ADB / Fastboot protocols and should work with any Android device that offers official unlocking and Fastboot flashing. However, partition naming, unlock policies, and dynamic partition layouts vary widely between manufacturers. **For devices without vendor-specific adaptation, consult your device's community guide first.**

## Support Levels

| Level | Meaning |
| --- | --- |
| A | Standard Fastboot partition flashing; detection / backup / flashing fully usable |
| B | Detection and flashing of some partitions; backup requires a custom Recovery |
| C | Mode detection and driver guidance only; low-level flashing needs vendor tools |

## Reference List

| Brand / Series | Level | Notes |
| --- | --- | --- |
| Google Pixel (unlocked) | A | Best Fastboot support; recommended for beginners |
| OnePlus (global) | A/B | Some models require unlocking the bootloader first |
| Xiaomi / Redmi | B | Requires official unlock permission; partition names and slots vary |
| OPPO / realme | C | Most models have no official unlock; detection and guidance only |
| Samsung | C | Uses the Odin protocol, outside Fastboot scope |
| Qualcomm 9008 devices | C | Need QDL tools and vendor-authorized packages; this tool only detects the port |
| MediaTek devices | C | Need MTK flashing tools and a Preloader driver |

> This table is a general reference only and **does not guarantee a successful flash**. Always follow your device community and official firmware documentation.

## How to Find Your Device Codename

1. Enable USB debugging in the system;
2. Detect the device on the **Device & Environment** tab;
3. The **Codename** row on the card is `ro.product.device`; firmware must match it exactly.

## Adding a Compatibility Record

Pull requests with real-device test records are welcome. Include: device codename, system version, bootloader state, firmware type used, and the reason for success or failure, with a sanitized log attached.
