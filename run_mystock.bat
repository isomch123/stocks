@echo off
cd /d E:\gcht\STOCKS
call C:\ProgramData\anaconda3\Scripts\activate.bat stock_ai
echo ===== 检查依赖 =====
python -c "import dash; print('dash OK:', dash.__version__)" 2>&1
python -c "import dash_bootstrap_components; print('dbc OK')" 2>&1
python -c "import plotly; print('plotly OK')" 2>&1
python -c "import baostock; print('baostock OK')" 2>&1
echo ===== 依赖检查完毕 =====
if %ERRORLEVEL% NEQ 0 (
    echo 正在安装依赖...
    pip install dash dash-bootstrap-components plotly baostock python-dateutil
)
echo ===== 启动 mystock.py =====
python mystock.py
pause