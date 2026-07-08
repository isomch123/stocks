#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
A股前复权日线数据获取 + K线/MACD可视化 - Web 版
使用 Python 内置模块 + TradingView Lightweight Charts
启动后浏览器访问: http://localhost:8080
"""

import http.server
import json
import urllib.parse
import os
import glob

import baostock as bs
import pandas as pd


# ---------- baostock 数据获取函数 ----------
def get_stock_qfq_baostock(symbol, start_date, end_date):
    """返回前复权日线 DataFrame，失败返回 None"""
    lg = bs.login()
    if lg.error_code != '0':
        raise Exception(f"登录失败: {lg.error_msg}")

    if symbol.startswith(('0', '3')):
        full_code = f"sz.{symbol}"
    elif symbol.startswith('6'):
        full_code = f"sh.{symbol}"
    else:
        bs.logout()
        raise ValueError("股票代码必须以 0、3 或 6 开头")

    rs = bs.query_history_k_data_plus(
        full_code,
        "date,open,high,low,close,volume,amount,turn,pctChg",
        start_date=start_date, end_date=end_date,
        frequency="d", adjustflag="2"
    )

    if rs.error_code != '0':
        bs.logout()
        raise Exception(f"查询失败: {rs.error_msg}")

    data_list = []
    while (rs.error_code == '0') & rs.next():
        data_list.append(rs.get_row_data())
    bs.logout()

    if not data_list:
        return None

    df = pd.DataFrame(data_list, columns=rs.fields)
    numeric_cols = ["open", "high", "low", "close", "volume", "amount", "turn", "pctChg"]
    df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors="coerce")
    df["date"] = pd.to_datetime(df["date"])
    df.sort_values("date", inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df


# ---------- HTML 页面模板 ----------
HTML_PAGE = r"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>A股日线 K线图 + MACD</title>
    <script src="https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js"></script>
    <style>
        :root {
            --bg: #0f172a;
            --card: #1e293b;
            --border: #334155;
            --text: #e2e8f0;
            --text-muted: #94a3b8;
            --accent: #3b82f6;
            --accent-hover: #2563eb;
            --green: #22c55e;
            --red: #ef4444;
            --orange: #f59e0b;
            --blue: #3b82f6;
            --radius: 10px;
            --shadow: 0 4px 24px rgba(0, 0, 0, 0.3);
        }

        * { margin: 0; padding: 0; box-sizing: border-box; }

        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC',
                'Microsoft YaHei', sans-serif;
            background: var(--bg);
            color: var(--text);
            height: 100vh;
            display: flex;
            overflow: hidden;
        }

        /* ===== 左侧面板 ===== */
        .sidebar {
            width: 340px;
            min-width: 340px;
            background: var(--card);
            border-right: 1px solid var(--border);
            padding: 20px;
            display: flex;
            flex-direction: column;
            gap: 16px;
            overflow-y: auto;
            z-index: 10;
        }

        .sidebar h1 {
            font-size: 18px;
            font-weight: 700;
            text-align: center;
            letter-spacing: 0.5px;
        }
        .sidebar .subtitle {
            text-align: center;
            font-size: 12px;
            color: var(--text-muted);
            margin-top: -10px;
            margin-bottom: 4px;
        }

        .section-title {
            font-size: 12px;
            font-weight: 600;
            color: var(--text-muted);
            text-transform: uppercase;
            letter-spacing: 1px;
            padding: 6px 0;
            border-bottom: 1px solid var(--border);
            margin-bottom: 2px;
        }

        .form-group {
            display: flex;
            flex-direction: column;
            gap: 4px;
        }

        .form-group label {
            font-size: 12px;
            font-weight: 600;
            color: var(--text-muted);
        }

        .form-group input, .form-group select {
            width: 100%;
            padding: 9px 12px;
            font-size: 14px;
            background: #0f172a;
            border: 1px solid var(--border);
            border-radius: 7px;
            color: var(--text);
            outline: none;
            transition: border-color 0.2s, box-shadow 0.2s;
        }

        .form-group input:focus, .form-group select:focus {
            border-color: var(--accent);
            box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.15);
        }

        .quick-codes {
            display: flex;
            gap: 6px;
            flex-wrap: wrap;
        }

        .quick-code {
            font-size: 11px;
            padding: 3px 8px;
            border-radius: 12px;
            background: rgba(59, 130, 246, 0.1);
            border: 1px solid rgba(59, 130, 246, 0.25);
            color: var(--accent);
            cursor: pointer;
            transition: all 0.15s;
        }
        .quick-code:hover {
            background: rgba(59, 130, 246, 0.2);
            border-color: var(--accent);
        }

        .btn {
            width: 100%;
            padding: 10px;
            font-size: 14px;
            font-weight: 600;
            color: #fff;
            background: var(--accent);
            border: none;
            border-radius: 7px;
            cursor: pointer;
            transition: all 0.2s;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
            letter-spacing: 0.5px;
        }
        .btn:hover {
            background: var(--accent-hover);
            transform: translateY(-1px);
            box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);
        }
        .btn:disabled {
            opacity: 0.5;
            cursor: not-allowed;
            transform: none;
            box-shadow: none;
        }

        .spinner {
            width: 16px; height: 16px;
            border: 2px solid rgba(255,255,255,0.3);
            border-top-color: #fff;
            border-radius: 50%;
            animation: spin 0.7s linear infinite;
            display: none;
        }
        .btn.loading .spinner { display: inline-block; }
        .btn.loading .btn-text { display: none; }

        @keyframes spin { to { transform: rotate(360deg); } }

        .status {
            padding: 10px 12px;
            border-radius: 6px;
            font-size: 12px;
            line-height: 1.5;
            display: none;
            animation: fadeIn 0.3s ease;
        }
        .status.success { display: block; background: rgba(34,197,94,0.1); border: 1px solid rgba(34,197,94,0.3); color: var(--green); }
        .status.error   { display: block; background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.3); color: var(--red); }
        .status.info    { display: block; background: rgba(59,130,246,0.1); border: 1px solid rgba(59,130,246,0.3); color: var(--blue); }
        .status.warn    { display: block; background: rgba(245,158,11,0.1); border: 1px solid rgba(245,158,11,0.3); color: var(--orange); }

        @keyframes fadeIn { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: translateY(0); } }

        /* ===== 右侧图表区 ===== */
        .chart-area {
            flex: 1;
            display: flex;
            flex-direction: column;
            background: var(--bg);
            min-width: 0;
        }

        .chart-header {
            padding: 10px 20px;
            background: var(--card);
            border-bottom: 1px solid var(--border);
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-shrink: 0;
        }

        .chart-header .stock-info {
            font-size: 16px;
            font-weight: 700;
            letter-spacing: 0.5px;
        }
        .chart-header .stock-info span {
            font-size: 12px;
            color: var(--text-muted);
            font-weight: 400;
        }
        .chart-header .chart-legend {
            display: flex;
            gap: 18px;
            font-size: 12px;
        }
        .legend-item {
            display: flex;
            align-items: center;
            gap: 5px;
        }
        .legend-dot {
            width: 8px; height: 8px;
            border-radius: 50%;
        }

        .chart-container {
            flex: 1;
            display: flex;
            flex-direction: column;
            min-height: 0;
        }

        #kline_chart {
            flex: 7;
            min-height: 0;
            position: relative;
        }
        #macd_chart {
            flex: 3;
            min-height: 0;
            position: relative;
            border-top: 1px solid var(--border);
        }

        .no-data-hint {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            color: var(--text-muted);
            font-size: 16px;
            pointer-events: none;
            text-align: center;
            line-height: 1.8;
        }

        .macd-label {
            position: absolute;
            top: 6px;
            left: 12px;
            font-size: 11px;
            color: var(--text-muted);
            font-weight: 600;
            z-index: 10;
            pointer-events: none;
        }
    </style>
</head>
<body>
    <!-- ==================== 左侧面板 ==================== -->
    <div class="sidebar">
        <h1>📈 A股日线数据</h1>
        <p class="subtitle">BaoStock · 前复权行情</p>

        <!-- 数据获取 -->
        <div class="section-title">📥 获取新数据</div>

        <div class="form-group">
            <label>股票代码</label>
            <input type="text" id="code" placeholder="如：000001" value="000001" maxlength="6">
            <div class="quick-codes">
                <span class="quick-code" onclick="setCode('000001')">000001 平安</span>
                <span class="quick-code" onclick="setCode('600519')">600519 茅台</span>
                <span class="quick-code" onclick="setCode('601899')">601899 紫金</span>
                <span class="quick-code" onclick="setCode('300750')">300750 宁德</span>
            </div>
        </div>

        <div class="form-group">
            <label>开始日期</label>
            <input type="date" id="start_date" value="2025-01-01">
        </div>

        <div class="form-group">
            <label>结束日期</label>
            <input type="date" id="end_date" value="2026-07-01">
        </div>

        <button class="btn" id="fetchBtn" onclick="fetchData()">
            <span class="btn-text">获取数据</span>
            <span class="spinner"></span>
        </button>

        <div class="status" id="status"></div>

        <!-- 历史文件 -->
        <div class="section-title">📂 历史数据文件</div>
        <div class="form-group">
            <select id="fileSelect" onchange="onFileSelect()">
                <option value="">-- 选择一个CSV文件 --</option>
            </select>
        </div>
        <button class="btn" onclick="loadSelectedFile()" style="background:#4f46e5;">
            <span class="btn-text">加载选中文件</span>
        </button>
    </div>

    <!-- ==================== 右侧图表区 ==================== -->
    <div class="chart-area">
        <div class="chart-header">
            <div class="stock-info" id="stockInfo">
                📊 选择数据文件以查看K线图
                <span></span>
            </div>
            <div class="chart-legend">
                <div class="legend-item">
                    <div class="legend-dot" style="background:#fbbf24;"></div> DIFF
                </div>
                <div class="legend-item">
                    <div class="legend-dot" style="background:#60a5fa;"></div> DEA
                </div>
                <div class="legend-item">
                    <div class="legend-dot" style="background:#22c55e;"></div> MACD柱
                </div>
            </div>
        </div>
        <div class="chart-container">
            <div id="kline_chart">
                <div class="no-data-hint" id="klineHint">📋<br>请先选择左侧的历史数据文件<br>或获取新的股票数据</div>
            </div>
            <div id="macd_chart">
                <div class="macd-label">MACD (12, 26, 9)</div>
            </div>
        </div>
    </div>

    <script>
        // ==================== TradingView Charts 初始化 ====================

        // K线图
        const klineContainer = document.getElementById('kline_chart');
        const klineChart = LightweightCharts.createChart(klineContainer, {
            layout: {
                background: { type: 'solid', color: '#0f172a' },
                textColor: '#94a3b8',
            },
            grid: {
                vertLines: { color: 'rgba(51, 65, 85, 0.3)' },
                horzLines: { color: 'rgba(51, 65, 85, 0.3)' },
            },
            crosshair: {
                mode: LightweightCharts.CrosshairMode.Normal,
                vertLine: { color: '#6366f1', style: 3, labelBackgroundColor: '#6366f1' },
                horzLine: { color: '#6366f1', style: 3, labelBackgroundColor: '#6366f1' },
            },
            rightPriceScale: {
                borderColor: '#334155',
                scaleMargins: { top: 0.05, bottom: 0.2 },
            },
            timeScale: {
                borderColor: '#334155',
                timeVisible: true,
                secondsVisible: false,
            },
            handleScroll: { vertTouchDrag: false },
        });

        const candlestickSeries = klineChart.addCandlestickSeries({
            upColor: '#22c55e',
            downColor: '#ef4444',
            borderDownColor: '#ef4444',
            borderUpColor: '#22c55e',
            wickDownColor: '#ef4444',
            wickUpColor: '#22c55e',
        });

        const volumeSeries = klineChart.addHistogramSeries({
            color: 'rgba(59, 130, 246, 0.35)',
            priceFormat: { type: 'volume' },
            priceScaleId: '',
        });
        volumeSeries.priceScale().applyOptions({
            scaleMargins: { top: 0.8, bottom: 0 },
        });

        // MACD图
        const macdContainer = document.getElementById('macd_chart');
        const macdChart = LightweightCharts.createChart(macdContainer, {
            layout: {
                background: { type: 'solid', color: '#0f172a' },
                textColor: '#94a3b8',
            },
            grid: {
                vertLines: { color: 'rgba(51, 65, 85, 0.3)' },
                horzLines: { color: 'rgba(51, 65, 85, 0.3)' },
            },
            crosshair: {
                mode: LightweightCharts.CrosshairMode.Normal,
                vertLine: { color: '#6366f1', style: 3, labelBackgroundColor: '#6366f1' },
                horzLine: { color: '#6366f1', style: 3, labelBackgroundColor: '#6366f1' },
            },
            rightPriceScale: { borderColor: '#334155' },
            timeScale: { borderColor: '#334155', timeVisible: true, secondsVisible: false },
            handleScroll: { vertTouchDrag: false },
        });

        const diffSeries = macdChart.addLineSeries({
            color: '#fbbf24',
            lineWidth: 1.5,
        });
        const deaSeries = macdChart.addLineSeries({
            color: '#60a5fa',
            lineWidth: 1.5,
        });
        const macdHistSeries = macdChart.addHistogramSeries({
            color: '#22c55e',
        });

        // 同步两个图表的横轴
        klineChart.timeScale().subscribeVisibleTimeRangeChange(() => {
            const visibleRange = klineChart.timeScale().getVisibleRange();
            if (visibleRange) {
                macdChart.timeScale().setVisibleRange(visibleRange);
            }
        });
        macdChart.timeScale().subscribeVisibleTimeRangeChange(() => {
            const visibleRange = macdChart.timeScale().getVisibleRange();
            if (visibleRange) {
                klineChart.timeScale().setVisibleRange(visibleRange);
            }
        });

        // 响应式大小调整
        function resizeCharts() {
            klineChart.applyOptions({ width: klineContainer.clientWidth, height: klineContainer.clientHeight });
            macdChart.applyOptions({ width: macdContainer.clientWidth, height: macdContainer.clientHeight });
        }
        window.addEventListener('resize', resizeCharts);
        resizeCharts();

        // ==================== MACD 计算 ====================
        function calcEMA(data, period) {
            const k = 2 / (period + 1);
            const result = new Array(data.length);
            let ema = data[0];
            result[0] = ema;
            for (let i = 1; i < data.length; i++) {
                ema = data[i] * k + ema * (1 - k);
                result[i] = ema;
            }
            return result;
        }

        function calcMACD(closes) {
            const ema12 = calcEMA(closes, 12);
            const ema26 = calcEMA(closes, 26);
            const diff = ema12.map((v, i) => v - ema26[i]);
            const dea = calcEMA(diff, 9);
            const macd = diff.map((v, i) => 2 * (v - dea[i]));
            return { diff, dea, macd };
        }

        // ==================== 渲染图表 ====================
        function renderCharts(rawData) {
            // rawData: [{date, open, high, low, close, volume}, ...]
            const closes = rawData.map(d => d.close);
            const { diff, dea, macd } = calcMACD(closes);

            const candleData = rawData.map(d => ({
                time: d.date,
                open: d.open,
                high: d.high,
                low: d.low,
                close: d.close,
            }));

            const volumeData = rawData.map((d, i) => ({
                time: d.date,
                value: d.volume,
                color: rawData[i].close >= rawData[i].open
                    ? 'rgba(34, 197, 94, 0.35)'
                    : 'rgba(239, 68, 68, 0.35)',
            }));

            const diffData = rawData.map((d, i) => ({ time: d.date, value: diff[i] }));
            const deaData = rawData.map((d, i) => ({ time: d.date, value: dea[i] }));
            const macdHistData = rawData.map((d, i) => ({
                time: d.date,
                value: macd[i],
                color: macd[i] >= 0 ? 'rgba(34, 197, 94, 0.6)' : 'rgba(239, 68, 68, 0.6)',
            }));

            candlestickSeries.setData(candleData);
            volumeSeries.setData(volumeData);
            diffSeries.setData(diffData);
            deaSeries.setData(deaData);
            macdHistSeries.setData(macdHistData);

            klineChart.timeScale().fitContent();
            macdChart.timeScale().fitContent();

            document.getElementById('klineHint').style.display = 'none';
        }

        // ==================== 文件操作 ====================
        async function loadFileList() {
            try {
                const resp = await fetch('/api/files');
                const data = await resp.json();
                const select = document.getElementById('fileSelect');
                // 清空并重建选项
                select.innerHTML = '<option value="">-- 选择一个CSV文件 --</option>';
                if (data.success && data.files.length > 0) {
                    data.files.forEach(f => {
                        const opt = document.createElement('option');
                        opt.value = f;
                        opt.textContent = f;
                        select.appendChild(opt);
                    });
                }
            } catch (e) {
                console.error('加载文件列表失败:', e);
            }
        }

        function onFileSelect() {
            const val = document.getElementById('fileSelect').value;
            if (val) {
                loadFileData(val);
            }
        }

        async function loadSelectedFile() {
            const val = document.getElementById('fileSelect').value;
            if (!val) {
                showStatus('请先选择一个文件', 'warn');
                return;
            }
            await loadFileData(val);
        }

        async function loadFileData(filename) {
            const statusDiv = document.getElementById('status');
            statusDiv.className = 'status info';
            statusDiv.style.display = 'block';
            statusDiv.textContent = '⏳ 正在加载 ' + filename + ' ...';

            try {
                const resp = await fetch('/api/data?file=' + encodeURIComponent(filename));
                const result = await resp.json();
                if (result.success) {
                    renderCharts(result.data);
                    // 更新标题
                    const recordCount = result.data.length;
                    const dateRange = result.data[0].date + ' ~ ' + result.data[result.data.length - 1].date;
                    document.getElementById('stockInfo').innerHTML =
                        '📊 ' + filename + ' <span>(' + recordCount + '条 | ' + dateRange + ')</span>';
                    showStatus('✅ 已加载：' + filename + '（共 ' + recordCount + ' 条）', 'success');
                } else {
                    showStatus('❌ ' + result.message, 'error');
                }
            } catch (e) {
                showStatus('❌ 加载失败: ' + e.message, 'error');
            }
        }

        // ==================== 数据获取 ====================
        function setCode(code) {
            document.getElementById('code').value = code;
        }

        async function fetchData() {
            const btn = document.getElementById('fetchBtn');
            const statusDiv = document.getElementById('status');
            const code = document.getElementById('code').value.trim();
            const startDate = document.getElementById('start_date').value;
            const endDate = document.getElementById('end_date').value;

            if (!code || !startDate || !endDate) {
                showStatus('请填写完整的股票代码和日期范围', 'warn');
                return;
            }
            if (!/^\d{6}$/.test(code)) {
                showStatus('股票代码格式错误，请输入6位数字', 'warn');
                return;
            }

            btn.classList.add('loading');
            btn.disabled = true;
            statusDiv.className = 'status info';
            statusDiv.style.display = 'block';
            statusDiv.textContent = '⏳ 正在从 BaoStock 获取数据，请稍候...';

            try {
                const params = new URLSearchParams({ code, start_date: startDate, end_date: endDate });
                const resp = await fetch('/api/fetch?' + params.toString());
                const data = await resp.json();

                if (data.success) {
                    showStatus(
                        '✅ 数据获取成功！<br>📊 共 <b>' + data.count + '</b> 条记录<br>💾 已保存至：<b>' + data.filename + '</b>',
                        'success'
                    );
                    // 刷新文件列表并自动加载新文件
                    await loadFileList();
                    document.getElementById('fileSelect').value = data.filename;
                    await loadFileData(data.filename);
                } else {
                    showStatus('❌ ' + data.message, 'error');
                }
            } catch (err) {
                showStatus('❌ 网络请求失败：' + err.message, 'error');
            } finally {
                btn.classList.remove('loading');
                btn.disabled = false;
            }
        }

        function showStatus(msg, type) {
            const statusDiv = document.getElementById('status');
            statusDiv.className = 'status ' + type;
            statusDiv.style.display = 'block';
            statusDiv.innerHTML = msg;
        }

        // 回车提交
        document.addEventListener('keydown', function (e) {
            if (e.key === 'Enter' && document.activeElement === document.getElementById('code')) {
                fetchData();
            }
        });

        // 页面加载时列出文件
        loadFileList();
    </script>
</body>
</html>
"""


# ---------- HTTP 请求处理器 ----------
class StockHTTPRequestHandler(http.server.BaseHTTPRequestHandler):
    """处理 HTTP 请求：首页 HTML + API 接口"""

    def log_message(self, format, *args):
        print(f"[{self.log_date_time_string()}] {args[0]}")

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, html, status=200):
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        # 首页
        if parsed.path == "/" or parsed.path == "/index.html":
            self.send_html(HTML_PAGE)
            return

        # API: 列出所有 CSV 文件
        if parsed.path == "/api/files":
            csv_files = sorted(glob.glob("*_qfq_*.csv"))
            self.send_json({"success": True, "files": csv_files})
            return

        # API: 读取指定 CSV 文件数据
        if parsed.path == "/api/data":
            params = urllib.parse.parse_qs(parsed.query)
            filename = params.get("file", [""])[0].strip()

            if not filename:
                self.send_json({"success": False, "message": "缺少文件名参数"})
                return

            # 安全检查：只允许读取当前目录的 CSV 文件
            if ".." in filename or "/" in filename or "\\" in filename:
                self.send_json({"success": False, "message": "非法的文件名"})
                return

            if not os.path.exists(filename):
                self.send_json({"success": False, "message": f"文件不存在: {filename}"})
                return

            try:
                df = pd.read_csv(filename)
                records = df.to_dict(orient="records")
                # 将 date 转为字符串，数值保持浮点
                for r in records:
                    for k in r:
                        if pd.isna(r[k]):
                            r[k] = None
                        elif isinstance(r[k], pd.Timestamp):
                            r[k] = r[k].strftime("%Y-%m-%d")
                        elif isinstance(r[k], (int, float)):
                            r[k] = float(r[k]) if not isinstance(r[k], bool) else r[k]
                self.send_json({"success": True, "data": records})
            except Exception as e:
                self.send_json({"success": False, "message": f"读取文件失败: {e}"})
            return

        # API: 获取股票数据
        if parsed.path == "/api/fetch":
            params = urllib.parse.parse_qs(parsed.query)
            code = params.get("code", [""])[0].strip()
            start_date = params.get("start_date", [""])[0].strip()
            end_date = params.get("end_date", [""])[0].strip()

            if not code or not start_date or not end_date:
                self.send_json({"success": False, "message": "参数不完整"})
                return

            try:
                df = get_stock_qfq_baostock(code, start_date, end_date)
            except Exception as e:
                self.send_json({"success": False, "message": str(e)})
                return

            if df is None or df.empty:
                self.send_json({"success": False, "message": "未获取到任何数据，请检查代码或日期范围"})
                return

            filename = f"{code}_qfq_{start_date}_{end_date}.csv"
            try:
                df.to_csv(filename, index=False, encoding="utf-8-sig")
            except Exception as e:
                self.send_json({"success": False, "message": f"保存文件失败: {e}"})
                return

            self.send_json({
                "success": True,
                "count": len(df),
                "filename": filename,
                "message": f"成功获取 {len(df)} 条记录"
            })
            return

        # 404
        self.send_json({"success": False, "message": "404 Not Found"}, status=404)

    def do_POST(self):
        self.send_json({"success": False, "message": "Method Not Allowed"}, status=405)


def main():
    host = "localhost"
    port = 8080

    server = http.server.HTTPServer((host, port), StockHTTPRequestHandler)
    print("=" * 60)
    print("  📈 A股日线 K线图 + MACD 可视化 (Web版)")
    print("=" * 60)
    print(f"  服务地址: http://{host}:{port}")
    print(f"  按 Ctrl+C 停止服务")
    print("=" * 60)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务器已停止。")
        server.server_close()


if __name__ == "__main__":
    main()