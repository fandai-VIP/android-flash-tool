# 贡献指南

中文 | [English](CONTRIBUTING_EN.md)

感谢你愿意让这个工具更安全一点。这里的每一行代码都可能影响别人的手机，请谨慎。

## 开发环境

- Windows 10/11 + Python 3.10+
- `pip install -r requirements.txt`
- `python -m src.main` 启动

## 提交流程

1. Fork 仓库，创建分支：`feature/xxx`、`fix/xxx`、`docs/xxx`。
2. 遵守 PEP8：4 空格缩进，行宽建议不超过 120，注释说明「为什么」而不只是「做什么」。
3. 新功能必须附带：使用场景说明、安全影响分析、真实设备或模拟测试记录。
4. 本地执行 `python -m compileall -q src` 与 `flake8 src --max-line-length=120 --extend-ignore=E501,W503`。
5. 提交 PR，描述改动范围与验证方式。

## 不可触碰的红线

- 不得绕过 `src/core/safety.py` 的二次确认。
- 不得在用户未确认的情况下执行 `erase`、`format`、`flash`。
- 不得静默上传日志、设备信息或固件到任何服务器。
- 不得把非官方或修改过的 Platform Tools 二进制提交到仓库。

## Issue 规范

- Bug 反馈：使用 Bug 模板，务必填写设备型号、系统版本、刷机模式、完整错误日志。
- 功能建议：使用建议模板，说明真实使用场景与替代方案。
- 涉及变砖的 Issue 请第一时间停止继续刷机，并导出诊断日志。

## 行为准则

尊重每一位贡献者。不要提交含有恶意代码、广告、遥测或闭源依赖的补丁。

## 许可证

提交即表示你同意自己的贡献以 MIT 许可证发布。
