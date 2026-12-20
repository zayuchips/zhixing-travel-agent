@echo off
rem Rebuild the Windows onedir exe. Requires: python -m pip install pyinstaller
cd /d "%~dp0.."
python -m PyInstaller --noconfirm --clean --onedir --console --name Zhixing ^
  --add-data "static;static" ^
  --add-data "SYSTEM.md;." ^
  --add-data "data/cities.json;data" ^
  --add-data "data/demo_seed.json;data" ^
  desktop.py
if errorlevel 1 exit /b 1
echo.
echo Built: dist\Zhixing\Zhixing.exe
