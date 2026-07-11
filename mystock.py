# -*- coding: utf-8 -*-
"""
A股历史行情分析 - Dash Web 应用
功能：股票K线图、成交量、可自定义均线、MACD指标
数据源：baostock
支持多股票获取与切换
"""
import os
import datetime
from datetime import timedelta
from dateutil.relativedelta import relativedelta

import dash
from dash import dcc, html, Input, Output, State, ALL, callback_context, no_update
import dash_bootstrap_components as dbc
from dash import dash_table
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import baostock as bs

# ==================== 初始化 ====================
os.makedirs("data", exist_ok=True)

app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.FLATLY, dbc.icons.BOOTSTRAP],
    suppress_callback_exceptions=True,
    url_base_pathname=os.environ.get("URL_BASE_PATHNAME", "/"),
)
server = app.server

# ==================== 常量 ====================
FREQ_MAP = {
    "日线": "d",
    "周线": "w",
    "月线": "m",
    "5分钟": "5",
    "15分钟": "15",
    "30分钟": "30",
    "60分钟": "60",
}

ADJUST_MAP = {
    "不复权": "3",
    "前复权": "2",
    "后复权": "1",
}

DEFAULT_MA = [5, 10, 20, 60]
DEFAULT_MACD = {"fast": 12, "slow": 26, "signal": 9}

# ==================== 工具函数 ====================
def complete_stock_code(code: str) -> str:
    """将简写代码补全为 baostock 格式 sh.xxxxxx 或 sz.xxxxxx"""
    code = code.strip()
    if "." in code:
        return code
    if len(code) == 6 and code.isdigit():
        if code.startswith("6"):
            return f"sh.{code}"
        else:
            return f"sz.{code}"
    return code


def fetch_stock_data(code, freq, adjust_flag, start_date, end_date):
    """调用 baostock 获取数据，并缓存到 CSV。返回 (DataFrame, None) 或 (None, 错误信息)"""
    cache_key = f"{code}_{freq}_{adjust_flag}_{start_date}_{end_date}"
    safe_key = cache_key.replace(".", "_").replace("/", "_").replace("\\", "_")
    cache_file = f"data/{safe_key}.csv"

    if os.path.exists(cache_file):
        df = pd.read_csv(cache_file)
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"])
        return df, None

    lg = bs.login()
    if lg.error_code != '0':
        bs.logout()
        return None, f"baostock 登录失败: {lg.error_msg}"

    rs = bs.query_history_k_data_plus(
        code,
        "date,open,high,low,close,volume,amount,turn",
        start_date=start_date, end_date=end_date,
        frequency=freq, adjustflag=adjust_flag,
    )

    if rs is None or rs.error_code != '0':
        bs.logout()
        if rs is None:
            return None, "数据查询失败：请检查股票代码、日期范围或频率参数是否正确。"
        return None, f"数据查询失败: {rs.error_msg}"

    data = []
    while (rs.error_code == '0') & rs.next():
        data.append(rs.get_row_data())
    bs.logout()

    if not data:
        return None, "日期范围内无数据，请检查股票代码、日期范围和复权选项。"

    df = pd.DataFrame(data, columns=["date", "open", "high", "low", "close", "volume", "amount", "turn"])
    df["date"] = pd.to_datetime(df["date"])
    numeric_cols = ["open", "high", "low", "close", "volume", "amount", "turn"]
    df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors="coerce")
    df.sort_values("date", inplace=True)
    df.reset_index(drop=True, inplace=True)
    df.to_csv(cache_file, index=False)
    return df, None


def read_cached_data(cache_key_info):
    """从缓存文件读取已获取的股票数据"""
    code = cache_key_info["code"]
    freq = cache_key_info["freq"]
    adjust = cache_key_info["adjust"]
    start = cache_key_info["start"]
    end = cache_key_info["end"]
    cache_key = f"{code}_{freq}_{adjust}_{start}_{end}"
    safe_key = cache_key.replace(".", "_").replace("/", "_").replace("\\", "_")
    cache_file = f"data/{safe_key}.csv"
    if os.path.exists(cache_file):
        df = pd.read_csv(cache_file)
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"])
        return df
    return None


# ==================== 布局 ====================
app.layout = dbc.Container(
    [
        dbc.Row(dbc.Col(html.H2("A股历史行情分析", className="text-center my-3"))),
        html.Hr(),

        # ---- 输入与控制区 ----
        dbc.Card(
            dbc.CardBody(
                [
                    dbc.Row(
                        [
                            dbc.Col(
                                [
                                    dbc.Label("股票代码", className="fw-bold"),
                                    dbc.Input(id="stock-code", placeholder="如：600000 或 000001", value="600000", type="text", debounce=False),
                                ], width=12, lg=2,
                            ),
                            dbc.Col(
                                [
                                    dbc.Label("数据周期", className="fw-bold"),
                                    dcc.Dropdown(id="freq-select", options=[{"label": k, "value": k} for k in FREQ_MAP], value="日线", clearable=False),
                                ], width=6, lg=2,
                            ),
                            dbc.Col(
                                [
                                    dbc.Label("复权方式", className="fw-bold"),
                                    dcc.Dropdown(id="adjust-select", options=[{"label": k, "value": k} for k in ADJUST_MAP], value="前复权", clearable=False),
                                ], width=6, lg=2,
                            ),
                            dbc.Col(
                                [
                                    dbc.Label("开始日期", className="fw-bold"),
                                    dcc.DatePickerSingle(id="date-start", date=datetime.date.today() - timedelta(days=365), display_format="YYYY-MM-DD", style={"width": "100%"}),
                                ], width=6, lg=2,
                            ),
                            dbc.Col(
                                [
                                    dbc.Label("结束日期", className="fw-bold"),
                                    dcc.DatePickerSingle(id="date-end", date=datetime.date.today(), display_format="YYYY-MM-DD", style={"width": "100%"}),
                                ], width=6, lg=2,
                            ),
                            dbc.Col(
                                [
                                    dbc.Label("快捷选择", className="fw-bold"),
                                    dbc.ButtonGroup([
                                        dbc.Button("1月", id="btn-1m", size="sm", color="secondary", className="me-1"),
                                        dbc.Button("3月", id="btn-3m", size="sm", color="secondary", className="me-1"),
                                        dbc.Button("6月", id="btn-6m", size="sm", color="secondary", className="me-1"),
                                        dbc.Button("1年", id="btn-1y", size="sm", color="secondary", className="me-1"),
                                        dbc.Button("2年", id="btn-2y", size="sm", color="secondary"),
                                    ]),
                                ], width=12, lg=2,
                            ),
                        ],
                        className="g-2 align-items-end",
                    ),
                    dbc.Row(
                        dbc.Col(
                            dbc.Button("获取数据", id="fetch-btn", color="primary", className="mt-3 w-100"),
                        ),
                    ),
                ]
            ),
            className="mb-3",
        ),

        # ---- 状态信息 ----
        dbc.Row(dbc.Col(html.Div(id="fetch-status", className="mb-2"))),

        # ---- 已获取股票列表 + 操作按钮 ----
        dbc.Card(
            dbc.CardBody([
                dbc.Row([
                    dbc.Col(html.H5("已获取的股票数据", className="mb-0"), width="auto"),
                    dbc.Col(dbc.Button("清除全部", id="clear-all-btn", color="danger", size="sm", outline=True), width="auto"),
                    dbc.Col(html.Span(id="stock-count-badge"), width="auto"),
                ], className="align-items-center mb-2"),
                html.Div(id="stock-list-container", children=html.P("暂无数据，请先获取股票数据。", className="text-muted")),
            ]),
            className="mb-3",
            id="stock-list-card",
        ),

        dcc.Download(id="download-csv"),

        # ---- 参数设置区域 ----
        html.Div(
            id="param-area",
            style={"display": "none"},
            children=[
                html.Hr(),
                dbc.Card(
                    dbc.CardBody([
                        dbc.Row([
                            # 均线设置
                            dbc.Col([
                                html.H5("移动平均线 (MA) 设置", className="mb-2"),
                                dbc.Row([
                                    dbc.Col(dbc.Input(id="ma-input", type="number", placeholder="周期数值", min=1, size="sm"), width="auto"),
                                    dbc.Col(dbc.Button("添加均线", id="add-ma-btn", color="primary", size="sm"), width="auto"),
                                    dbc.Col(dbc.Button("恢复默认", id="reset-ma-btn", color="secondary", size="sm", outline=True), width="auto"),
                                ], className="g-2 align-items-center mb-3"),
                                html.Div(id="ma-list"),
                            ], width=12, lg=6),
                            # MACD 参数
                            dbc.Col([
                                html.H5("MACD 参数", className="mb-2"),
                                dbc.Row([
                                    dbc.Col([dbc.Label("快线 (fast)", className="small"), dbc.Input(id="macd-fast", type="number", value=DEFAULT_MACD["fast"], min=1, size="sm")], width=4),
                                    dbc.Col([dbc.Label("慢线 (slow)", className="small"), dbc.Input(id="macd-slow", type="number", value=DEFAULT_MACD["slow"], min=1, size="sm")], width=4),
                                    dbc.Col([dbc.Label("信号线 (signal)", className="small"), dbc.Input(id="macd-signal", type="number", value=DEFAULT_MACD["signal"], min=1, size="sm")], width=4),
                                ], className="g-2"),
                                html.P("后续扩展：KDJ、RSI 等指标（预留入口）", className="text-muted small mt-2 mb-0"),
                            ], width=12, lg=6),
                        ]),
                    ]),
                    className="mb-3",
                ),
            ],
        ),

        # ---- 图表区域 ----
        dbc.Row(dbc.Col(dcc.Loading(dcc.Graph(id="chart-area", style={"display": "none"}), type="circle"))),

        # ---- 存储 ----
        dcc.Store(id="ma-store", data=DEFAULT_MA.copy()),
        dcc.Store(id="stock-registry", data=[]),   # 已获取的股票元信息列表
        dcc.Store(id="selected-stock-key", data=None),  # 当前选中的股票 key
    ],
    fluid=True,
)


# ==================== 回调：快捷按钮修改日期 ====================
@app.callback(
    Output("date-start", "date"),
    Output("date-end", "date"),
    Input("btn-1m", "n_clicks"),
    Input("btn-3m", "n_clicks"),
    Input("btn-6m", "n_clicks"),
    Input("btn-1y", "n_clicks"),
    Input("btn-2y", "n_clicks"),
    prevent_initial_call=True,
)
def set_date_range(n1, n3, n6, n1y, n2y):
    ctx = callback_context
    if not ctx.triggered:
        return no_update, no_update
    btn_id = ctx.triggered[0]["prop_id"].split(".")[0]
    today = datetime.date.today()
    delta_map = {
        "btn-1m": relativedelta(months=1), "btn-3m": relativedelta(months=3),
        "btn-6m": relativedelta(months=6), "btn-1y": relativedelta(years=1),
        "btn-2y": relativedelta(years=2),
    }
    if btn_id in delta_map:
        start = today - delta_map[btn_id]
        return start.isoformat(), today.isoformat()
    return no_update, no_update


# ==================== 回调：获取数据并注册到列表 ====================
@app.callback(
    Output("fetch-status", "children"),
    Output("fetch-status", "className"),
    Output("stock-registry", "data"),
    Output("selected-stock-key", "data", allow_duplicate=True),
    Input("fetch-btn", "n_clicks"),
    State("stock-code", "value"),
    State("freq-select", "value"),
    State("adjust-select", "value"),
    State("date-start", "date"),
    State("date-end", "date"),
    State("stock-registry", "data"),
    prevent_initial_call=True,
)
def add_stock(n_clicks, code, freq_label, adjust_label, start_date, end_date, registry):
    if not code or not code.strip():
        return "请输入股票代码", "text-danger fw-bold", no_update, no_update

    full_code = complete_stock_code(code.strip())

    if "." not in full_code or not full_code.replace("sh.", "").replace("sz.", "").isdigit():
        return "股票代码无效，请输入6位数字代码（如 600000 或 000001）", "text-danger fw-bold", no_update, no_update

    if freq_label not in FREQ_MAP or adjust_label not in ADJUST_MAP:
        return "请选择有效的周期和复权方式", "text-danger fw-bold", no_update, no_update

    if not start_date or not end_date:
        return "请选择开始日期和结束日期", "text-danger fw-bold", no_update, no_update

    freq = FREQ_MAP[freq_label]
    adjust = ADJUST_MAP[adjust_label]

    df, error = fetch_stock_data(full_code, freq, adjust, start_date, end_date)

    if error:
        return error, "text-danger fw-bold", no_update, no_update

    if df is None or df.empty:
        return "未获取到任何数据", "text-danger fw-bold", no_update, no_update

    # 生成股票条目的唯一 key
    stock_key = f"{full_code}_{freq}_{adjust}_{start_date}_{end_date}"
    display_label = full_code

    # 显示名称：去掉 sh./sz. 前缀
    short_code = full_code.replace("sh.", "").replace("sz.", "")

    new_entry = {
        "key": stock_key,
        "code": full_code,
        "short_code": short_code,
        "freq": freq,
        "freq_label": freq_label,
        "adjust": adjust,
        "adjust_label": adjust_label,
        "start": start_date,
        "end": end_date,
        "rows": len(df),
    }

    # 检查是否重复
    registry = list(registry)
    existed = False
    for entry in registry:
        if entry["code"] == full_code and entry["freq"] == freq and entry["adjust"] == adjust and entry["start"] == start_date and entry["end"] == end_date:
            existed = True
            new_entry = entry  # 复用已有条目
            break

    if not existed:
        registry.append(new_entry)

    msg = f"✅ {full_code} | {start_date} ~ {end_date} | 共 {new_entry['rows']} 条"
    return msg, "text-success fw-bold", registry, stock_key


# ==================== 回调：渲染股票列表 ====================
@app.callback(
    Output("stock-list-container", "children"),
    Output("stock-count-badge", "children"),
    Output("param-area", "style"),
    Output("selected-stock-key", "data", allow_duplicate=True),
    Input("stock-registry", "data"),
    Input({"type": "stock-item", "index": ALL}, "n_clicks"),
    Input("clear-all-btn", "n_clicks"),
    State("stock-registry", "data"),
    prevent_initial_call=True,
)
def render_stock_list(registry, stock_clicks, clear_clicks, registry_state):
    ctx = callback_context
    if not ctx.triggered:
        return no_update, no_update, no_update, no_update

    trigger_prop = ctx.triggered[0]["prop_id"]

    # 清除全部
    if "clear-all-btn" in trigger_prop:
        return html.P("暂无数据，请先获取股票数据。", className="text-muted"), "", {"display": "none"}, None

    # 点击某个股票 → 选中它
    if "stock-item" in trigger_prop:
        # 找出是哪个被点击了
        triggered_id = ctx.triggered[0]["prop_id"]
        if triggered_id and triggered_id != "stock-registry.data" and triggered_id != "clear-all-btn.n_clicks":
            # 解析 pattern-matching ID
            try:
                triggered_dict = eval(triggered_id.split(".")[0])
                idx = triggered_dict["index"]
                registry = list(registry_state) if registry_state else []
                if 0 <= idx < len(registry):
                    selected_key = registry[idx]["key"]
                else:
                    selected_key = None
            except:
                selected_key = None
        else:
            selected_key = None
    else:
        selected_key = None

    # 如果 registry 为空
    registry = list(registry_state) if registry_state else []
    if not registry:
        return html.P("暂无数据，请先获取股票数据。", className="text-muted"), "", {"display": "none"}, None

    # 渲染列表
    items = []
    for idx, entry in enumerate(registry):
        items.append(
            dbc.Card(
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            html.Strong(entry["short_code"], className="me-2"),
                            dbc.Badge(entry["freq_label"], color="info", className="me-1"),
                            dbc.Badge(entry["adjust_label"], color="secondary", className="me-2"),
                        ], width="auto"),
                        dbc.Col([
                            html.Span(f"{entry['start']} ~ {entry['end']}", className="text-muted small me-2"),
                            html.Span(f"{entry['rows']} 条", className="text-muted small"),
                        ], width="auto"),
                        dbc.Col([
                            dbc.Button("查看图表", id={"type": "stock-item", "index": idx}, color="outline-primary", size="sm"),
                            dbc.Button("下载CSV", id={"type": "download-stock", "index": idx}, color="outline-success", size="sm", className="ms-1"),
                        ], width="auto", className="ms-auto"),
                    ], className="align-items-center"),
                ]),
                className="mb-2",
            )
        )

    count_badge = dbc.Badge(f"共 {len(registry)} 只股票", color="primary", className="ms-2")

    return html.Div(items), count_badge, {"display": "block"}, selected_key


# ==================== 回调：均线管理 ====================
@app.callback(
    Output("ma-store", "data"),
    Output("ma-input", "value"),
    Input("add-ma-btn", "n_clicks"),
    Input("reset-ma-btn", "n_clicks"),
    Input({"type": "delete-ma", "index": ALL}, "n_clicks"),
    Input({"type": "ma-period", "index": ALL}, "value"),
    State("ma-store", "data"),
    State("ma-input", "value"),
    State({"type": "delete-ma", "index": ALL}, "id"),
    State({"type": "ma-period", "index": ALL}, "id"),
    prevent_initial_call=True,
)
def manage_ma_list(add_clicks, reset_clicks, delete_clicks, period_values, ma_list, new_ma_value, delete_ids, period_ids):
    ctx = callback_context
    if not ctx.triggered:
        return no_update, no_update

    trigger = ctx.triggered[0]["prop_id"]

    if "add-ma-btn" in trigger:
        if new_ma_value is None or new_ma_value <= 0:
            return ma_list, no_update
        if new_ma_value not in ma_list:
            ma_list = ma_list + [new_ma_value]
        return ma_list, None

    if "reset-ma-btn" in trigger:
        return DEFAULT_MA.copy(), None

    if "delete-ma" in trigger:
        for i, clicks in enumerate(delete_clicks):
            if clicks and clicks > 0:
                idx = delete_ids[i]["index"]
                if 0 <= idx < len(ma_list):
                    ma_list.pop(idx)
                break
        return ma_list, no_update

    if "ma-period" in trigger:
        new_list = []
        for v in period_values:
            if v is not None and v > 0:
                new_list.append(int(v))
        return new_list, no_update

    return no_update, no_update


# ==================== 回调：渲染均线列表 ====================
@app.callback(
    Output("ma-list", "children"),
    Input("ma-store", "data"),
)
def render_ma_list(ma_list):
    if not ma_list:
        return html.P('暂无均线，请添加或点击"恢复默认"。', className="text-muted small")

    items = []
    for idx, period in enumerate(ma_list):
        items.append(
            dbc.Row([
                dbc.Col(html.Span("MA", className="me-1 fw-bold small"), width="auto"),
                dbc.Col(dbc.Input(id={"type": "ma-period", "index": idx}, type="number", value=period, min=1, size="sm", style={"width": "75px"}), width="auto"),
                dbc.Col(dbc.Button("✕", id={"type": "delete-ma", "index": idx}, size="sm", color="danger", outline=True, className="ms-1"), width="auto"),
            ], className="mb-1 g-1 align-items-center")
        )
    return html.Div(items)


# ==================== 回调：绘制图表（选中股票时触发） ====================
@app.callback(
    Output("chart-area", "figure"),
    Output("chart-area", "style"),
    Input("selected-stock-key", "data"),
    State("stock-registry", "data"),
    State("ma-store", "data"),
    State("macd-fast", "value"),
    State("macd-slow", "value"),
    State("macd-signal", "value"),
    prevent_initial_call=True,
)
def plot_chart(selected_key, registry, ma_periods, macd_fast, macd_slow, macd_signal):
    if not selected_key or not registry:
        return go.Figure(), {"display": "none"}

    # 找到选中的股票条目
    target_entry = None
    for entry in registry:
        if entry["key"] == selected_key:
            target_entry = entry
            break

    if target_entry is None:
        return go.Figure(), {"display": "none"}

    # 读取缓存数据
    df = read_cached_data(target_entry)
    if df is None or df.empty:
        return go.Figure(), {"display": "none"}

    plot_df = df.sort_values("date").reset_index(drop=True)

    for col in ["open", "high", "low", "close", "volume"]:
        if col in plot_df.columns:
            plot_df[col] = pd.to_numeric(plot_df[col], errors="coerce")

    # 参数验证
    if macd_fast is None or macd_fast <= 0:
        macd_fast = DEFAULT_MACD["fast"]
    if macd_slow is None or macd_slow <= 0:
        macd_slow = DEFAULT_MACD["slow"]
    if macd_signal is None or macd_signal <= 0:
        macd_signal = DEFAULT_MACD["signal"]
    if macd_fast >= macd_slow:
        macd_fast, macd_slow = DEFAULT_MACD["fast"], DEFAULT_MACD["slow"]

    if not ma_periods:
        ma_periods = []

    fig = make_subplots(
        rows=2, cols=1,
        vertical_spacing=0.06,
        row_heights=[0.65, 0.35],
        subplot_titles=(f"{target_entry['short_code']} K线图 & 成交量", "MACD"),
        specs=[[{"secondary_y": True}], [{"secondary_y": False}]],
        shared_xaxes=False,
    )

    # K线
    fig.add_trace(
        go.Candlestick(
            x=plot_df["date"], open=plot_df["open"], high=plot_df["high"],
            low=plot_df["low"], close=plot_df["close"], name="K线",
            increasing_line_color="#ef4444", decreasing_line_color="#22c55e",
            increasing_fillcolor="#ef4444", decreasing_fillcolor="#22c55e",
            showlegend=True,
        ),
        row=1, col=1, secondary_y=False,
    )

    # 成交量
    vol_colors = [
        "#ef4444" if plot_df["close"].iloc[i] >= plot_df["open"].iloc[i] else "#22c55e"
        for i in range(len(plot_df))
    ]
    fig.add_trace(
        go.Bar(x=plot_df["date"], y=plot_df["volume"], name="成交量",
               marker_color=vol_colors, opacity=0.30, showlegend=True),
        row=1, col=1, secondary_y=True,
    )

    # 均线
    ma_colors = ["#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22"]
    for i, ma in enumerate(ma_periods):
        if ma and ma > 0:
            col_name = f"MA{ma}"
            plot_df[col_name] = plot_df["close"].rolling(window=int(ma)).mean()
            fig.add_trace(
                go.Scatter(x=plot_df["date"], y=plot_df[col_name], mode="lines",
                           name=f"MA{ma}", line=dict(width=1.3, color=ma_colors[i % len(ma_colors)]), showlegend=True),
                row=1, col=1, secondary_y=False,
            )

    # MACD
    close = plot_df["close"].astype(float)
    ema_fast = close.ewm(span=int(macd_fast), adjust=False).mean()
    ema_slow = close.ewm(span=int(macd_slow), adjust=False).mean()
    dif = ema_fast - ema_slow
    dea = dif.ewm(span=int(macd_signal), adjust=False).mean()
    macd_bar = 2 * (dif - dea)

    fig.add_trace(go.Scatter(x=plot_df["date"], y=dif, mode="lines", name="DIF", line=dict(color="#3b82f6", width=1.2), showlegend=True), row=2, col=1, secondary_y=False)
    fig.add_trace(go.Scatter(x=plot_df["date"], y=dea, mode="lines", name="DEA", line=dict(color="#f59e0b", width=1.2), showlegend=True), row=2, col=1, secondary_y=False)
    macd_colors_bar = ["#ef4444" if v >= 0 else "#22c55e" for v in macd_bar]
    fig.add_trace(go.Bar(x=plot_df["date"], y=macd_bar, name="MACD柱", marker_color=macd_colors_bar, opacity=0.6, showlegend=True), row=2, col=1, secondary_y=False)

    fig.update_layout(
        title=f"{target_entry['short_code']} 行情图",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=11)),
        template="plotly_white", height=750,
        margin=dict(l=60, r=60, t=60, b=40),
    )

    fig.update_yaxes(title_text="价格", row=1, col=1, secondary_y=False)
    fig.update_yaxes(title_text="成交量", row=1, col=1, secondary_y=True, showgrid=False)
    fig.update_yaxes(title_text="MACD", row=2, col=1, secondary_y=False, showgrid=True)

    fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])], row=1, col=1)
    fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])], row=2, col=1)
    fig.update_xaxes(rangeslider_visible=False, row=1, col=1)

    return fig, {"display": "block"}


# ==================== 回调：CSV 下载 ====================
@app.callback(
    Output("download-csv", "data"),
    Input({"type": "download-stock", "index": ALL}, "n_clicks"),
    State("stock-registry", "data"),
    State({"type": "download-stock", "index": ALL}, "id"),
    prevent_initial_call=True,
)
def download_csv(download_clicks, registry, download_ids):
    ctx = callback_context
    if not ctx.triggered:
        return no_update

    for i, clicks in enumerate(download_clicks):
        if clicks and clicks > 0:
            idx = download_ids[i]["index"]
            if 0 <= idx < len(registry):
                entry = registry[idx]
                df = read_cached_data(entry)
                if df is not None:
                    filename = f"{entry['short_code']}_{entry['freq_label']}_{entry['adjust_label']}.csv"
                    return dcc.send_data_frame(df.to_csv, filename, index=False, encoding="utf-8-sig")
            break
    return no_update


# ==================== 主程序 ====================
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8050))
    debug = os.environ.get("DEBUG", "True").lower() == "true"
    app.run(debug=debug, host="0.0.0.0", port=port)