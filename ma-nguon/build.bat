@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Dang build [K2D CHECK] (cap nhat app .exe va ban zip sach)...
python build.py
if errorlevel 1 (
    echo.
    echo [LOI] Build that bai! Vui long kiem tra lai Python / PyInstaller.
    pause
    exit /b 1
)
echo.
echo Build thanh cong!
exit /b 0
