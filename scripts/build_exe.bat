@echo off
rem Rebuild the Windows onedir exe. Requires: python -m pip install pyinstaller
rem Also bundles Node + flyai CLI (found from local Node/npm install, see prepare_vendor.py).
cd /d "%~dp0.."
python scripts\prepare_vendor.py
if errorlevel 1 exit /b 1
python -m PyInstaller --noconfirm --clean --onedir --console --name Zhixing ^
  --add-data "static;static" ^
  --add-data "SYSTEM.md;." ^
  --add-data "data/cities.json;data" ^
  --add-data "data/demo_seed.json;data" ^
  --add-data "vendor;vendor" ^
  desktop.py
if errorlevel 1 exit /b 1
echo.
echo Built: dist\Zhixing\Zhixing.exe
