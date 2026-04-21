@echo off
chcp 65001 >nul
echo 正在检查PyInstaller是否已安装...
python -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo PyInstaller未安装，正在安装...
    python -m pip install pyinstaller
)

echo.
echo 开始打包GeoModel项目为exe文件...
echo 这可能需要几分钟时间，请耐心等待...
echo.

python build_exe.py

echo.
echo 打包完成！按任意键退出...
pause >nul

