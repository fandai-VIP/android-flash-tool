@echo off
chcp 65001 >nul
setlocal

echo [1/3] Installing dependencies...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 goto :fail

echo [2/3] Building single-file exe...
python -m PyInstaller --onefile --noconsole --clean --name AndroidFlashTool -m src.main
if errorlevel 1 goto :fail

echo [3/3] Copying platform-tools directory...
if not exist dist\bin mkdir dist\bin
xcopy /E /I /Y bin dist\bin >nul

echo.
echo Build succeeded: dist\AndroidFlashTool.exe
echo Remember to put official adb.exe / fastboot.exe into dist\bin before distribution.
exit /b 0

:fail
echo.
echo Build FAILED. See the error output above.
exit /b 1
