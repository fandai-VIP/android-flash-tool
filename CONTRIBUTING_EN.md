# Contributing Guide

[中文](CONTRIBUTING.md) | English

Thanks for helping make this tool safer. Every line of code here can affect someone's phone — please be careful.

## Development Environment

- Windows 10/11 + Python 3.10+
- `pip install -r requirements.txt`
- `python -m src.main` to launch

## Submission Workflow

1. Fork the repository and create a branch: `feature/xxx`, `fix/xxx`, or `docs/xxx`.
2. Follow PEP8: 4-space indentation, line length around 120 or less, and comments that explain *why* rather than just *what*.
3. New features must include: a use-case description, a safety-impact analysis, and test records from a real device or emulator.
4. Run `python -m compileall -q src` and `flake8 src --max-line-length=120 --extend-ignore=E501,W503` locally.
5. Open a pull request describing the scope of the change and how you verified it.

## Untouchable Rules

- Never bypass the secondary confirmation in `src/core/safety.py`.
- Never run `erase`, `format`, or `flash` without explicit user confirmation.
- Never silently upload logs, device information, or firmware to any server.
- Never commit non-official or modified Platform Tools binaries to the repository.

## Issue Guidelines

- Bug reports: use the bug template and include device model, system version, flashing mode, and the complete error log.
- Feature requests: use the suggestion template and describe a real scenario plus alternatives you considered.
- If a device is bricked, stop flashing immediately and export the diagnostic log.

## Code of Conduct

Respect every contributor. Do not submit patches containing malicious code, ads, telemetry, or closed-source dependencies.

## License

By submitting a contribution, you agree to release it under the MIT License.
