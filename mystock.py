# -*- coding: utf-8 -*-
"""
A股历史行情分析 - Dash Web 应用
功能：股票K线图、成交量、可自定义均线、MACD指标
数据源：baostock
"""
import os
import io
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

# 腾讯云等云平台反向代理可能加路径前缀，通过环境变量适配
# 注意：url_base_pathname 同时设置 routes 和 requests 前缀，不能与 requests_pathname_prefix 混用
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
    # 构建缓存文件名（含代码、周期、复权标识）
    cache_key = f"{code}_{freq}_{adjust_flag}_{start_date}_{end_date}"
    # 清理文件名中的特殊字符
    safe_key = cache_key.replace(".", "_").replace("/", "_").replace("\\", "_")
    cache_file = f"data/{safe_key}.csv"

    if os.path.exists(cache_file):
        df = pd.read_csv(cache_file)
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"])
        return df, None

    # 登录 baostock
    lg = bs.login()
    if lg.error_code != '0':
        bs.logout()
        return None, f"baostock 登录失败: {lg.error_msg}"

    # 查询数据
    rs = bs.query_history_k_data_plus(
        code,
        "date,open,high,low,close,volume,amount,turn",
        start_date=start_date,
        end_date=end_date,
        frequency=freq,
        adjustflag=adjust_flag,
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


# ==================== 布局 ====================
app.layout = dbc.Container(
    [
        # ---- 标题 ----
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
                                    dbc.Input(
                                        id="stock-code",
                                        placeholder="如：600000 或 000001",
                                        value="600000",
                                        type="text",
                                        debounce=False,
                                    ),
                                ],
                                width=12, lg=2,
                            ),
                            dbc.Col(
                                [
                                    dbc.Label("数据周期", className="fw-bold"),
                                    dcc.Dropdown(
                                        id="freq-select",
                                        options=[{"label": k, "value": k} for k in FREQ_MAP],
                                        value="日线",
                                        clearable=False,
                                    ),
                                ],
                                width=6, lg=2,
                            ),
                            dbc.Col(
                                [
                                    dbc.Label("复权方式", className="fw-bold"),
                                    dcc.Dropdown(
                                        id="adjust-select",
                                        options=[{"label": k, "value": k} for k in ADJUST_MAP],
                                        value="前复权",
                                        clearable=False,
                                    ),
                                ],
                                width=6, lg=2,
                            ),
                            dbc.Col(
                                [
                                    dbc.Label("开始日期", className="fw-bold"),
                                    dcc.DatePickerSingle(
                                        id="date-start",
                                        date=datetime.date.today() - timedelta(days=365),
                                        display_format="YYYY-MM-DD",
                                        style={"width": "100%"},
                                    ),
                                ],
                                width=6, lg=2,
                            ),
                            dbc.Col(
                                [
                                    dbc.Label("结束日期", className="fw-bold"),
                                    dcc.DatePickerSingle(
                                        id="date-end",
                                        date=datetime.date.today(),
                                        display_format="YYYY-MM-DD",
                                        style={"width": "100%"},
                                    ),
                                ],
                                width=6, lg=2,
                            ),
                            dbc.Col(
                                [
                                    dbc.Label("快捷选择", className="fw-bold"),
                                    dbc.ButtonGroup(
                                        [
                                            dbc.Button("1月", id="btn-1m", size="sm", color="secondary", className="me-1"),
                                            dbc.Button("3月", id="btn-3m", size="sm", color="secondary", className="me-1"),
                                            dbc.Button("6月", id="btn-6m", size="sm", color="secondary", className="me-1"),
                                            dbc.Button("1年", id="btn-1y", size="sm", color="secondary", className="me-1"),
                                            dbc.Button("2年", id="btn-2y", size="sm", color="secondary"),
                                        ],
                                    ),
                                ],
                                width=12, lg=2,
                            ),
                        ],
                        className="g-2 align-items-end",
                    ),
                    dbc.Row(
                        dbc.Col(
                            dbc.Button(
                                "获取数据",
                                id="fetch-btn",
                                color="primary",
                                className="mt-3 w-100",
                            ),
                        ),
                    ),
                ]
            ),
            className="mb-3",
        ),
        # ---- 状态信息 ----
        dbc.Row(dbc.Col(html.Div(id="fetch-status", className="mb-2"))),
        # ---- 数据表格 ----
        dbc.Row(dbc.Col(html.Div(id="table-container"))),
        # ---- 表格操作按钮行 ----
        dbc.Row(
            [
                dbc.Col(dbc.Button("全选", id="select-all-btn", color="info", size="sm"), width="auto"),
                dbc.Col(dbc.Button("取消全选", id="deselect-all-btn", color="info", size="sm"), width="auto"),
                dbc.Col(
                    dbc.Checklist(
                        id="use-all-check",
                        options=[{"label": " 使用全部数据", "value": "all"}],
                        value=[],
                        inline=True,
                    ),
                    width="auto",
                ),
                dbc.Col(dbc.Button("下载 CSV", id="download-btn", color="success", size="sm"), width="auto"),
                dbc.Col(dbc.Button("绘制图表", id="plot-btn", color="warning", size="sm"), width="auto"),
            ],
            className="mb-3 g-2",
            id="table-actions-row",
            style={"display": "none"},
        ),
        dcc.Download(id="download-csv"),
        # ---- 参数设置区域 ----
        html.Div(
            id="param-area",
            style={"display": "none"},
            children=[
                html.Hr(),
                dbc.Card(
                    dbc.CardBody(
                        [
                            dbc.Row(
                                [
                                    # 均线设置
                                    dbc.Col(
                                        [
                                            html.H5("移动平均线 (MA) 设置", className="mb-2"),
                                            dbc.Row(
                                                [
                                                    dbc.Col(
                                                        dbc.Input(
                                                            id="ma-input",
                                                            type="number",
                                                            placeholder="周期数值",
                                                            min=1,
                                                            size="sm",
                                                        ),
                                                        width="auto",
                                                    ),
                                                    dbc.Col(
                                                        dbc.Button(
                                                            "添加均线",
                                                            id="add-ma-btn",
                                                            color="primary",
                                                            size="sm",
                                                        ),
                                                        width="auto",
                                                    ),
                                                    dbc.Col(
                                                        dbc.Button(
                                                            "恢复默认",
                                                            id="reset-ma-btn",
                                                            color="secondary",
                                                            size="sm",
                                                            outline=True,
                                                        ),
                                                        width="auto",
                                                    ),
                                                ],
                                                                className="g-2 align-items-center mb-3",
                                                            ),
                                                            html.Div(id="ma-list"),
                                                        ],
                                                        width=12, lg=6,
                                                    ),
                                                    # MACD 参数
                                                    dbc.Col(
                                                        [
                                                            html.H5("MACD 参数", className="mb-2"),
                                                            dbc.Row(
                                                                [
                                                                    dbc.Col(
                                                                        [
                                                                            dbc.Label("快线 (fast)", className="small"),
                                                                            dbc.Input(
                                                                                id="macd-fast",
                                                                                type="number",
                                                                                value=DEFAULT_MACD["fast"],
                                                                                min=1,
                                                                                size="sm",
                                                                            ),
                                                                        ],
                                                                        width=4,
                                                                    ),
                                                                    dbc.Col(
                                                                        [
                                                                            dbc.Label("慢线 (slow)", className="small"),
                                                                            dbc.Input(
                                                                                id="macd-slow",
                                                                                type="number",
                                                                                value=DEFAULT_MACD["slow"],
                                                                                min=1,
                                                                                size="sm",
                                                                            ),
                                                                        ],
                                                                        width=4,
                                                                    ),
                                                                    dbc.Col(
                                                                        [
                                                                            dbc.Label("信号线 (signal)", className="small"),
                                                                            dbc.Input(
                                                                                id="macd-signal",
                                                                                type="number",
                                                                                value=DEFAULT_MACD["signal"],
                                                                                min=1,
                                                                                size="sm",
                                                                            ),
                                                                        ],
                                                                        width=4,
                                                                    ),
                                                                ],
                                                                className="g-2",
                                                            ),
                                                            html.P(
                                                                "后续扩展：KDJ、RSI 等指标（预留入口）",
                                                                className="text-muted small mt-2 mb-0",
                                                            ),
                                                        ],
                                                        width=12, lg=6,
                                                    ),
                                                ],
                                            ),
                                        ]
                                    ),
                                    className="mb-3",
                                ),
                            ],
                        ),
                        # ---- 图表区域 ----
                        dbc.Row(
                            dbc.Col(
                                dcc.Loading(
                                    dcc.Graph(id="chart-area", style={"display": "none"}),
                                    type="circle",
                                ),
                            ),
                        ),
                        # ---- 存储 ----
                        dcc.Store(id="ma-store", data=DEFAULT_MA.copy()),
                        dcc.Store(id="cached-data", data=None),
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
        "btn-1m": relativedelta(months=1),
        "btn-3m": relativedelta(months=3),
        "btn-6m": relativedelta(months=6),
        "btn-1y": relativedelta(years=1),
        "btn-2y": relativedelta(years=2),
    }
    if btn_id in delta_map:
        start = today - delta_map[btn_id]
        return start.isoformat(), today.isoformat()
    return no_update, no_update


# ==================== 回调：获取数据并展示表格 ====================
@app.callback(
    Output("table-container", "children"),
    Output("fetch-status", "children"),
    Output("fetch-status", "className"),
    Output("table-actions-row", "style"),
    Output("param-area", "style"),
    Output("cached-data", "data"),
    Input("fetch-btn", "n_clicks"),
    State("stock-code", "value"),
    State("freq-select", "value"),
    State("adjust-select", "value"),
    State("date-start", "date"),
    State("date-end", "date"),
    prevent_initial_call=True,
)
def update_table(n_clicks, code, freq_label, adjust_label, start_date, end_date):
    if not code or not code.strip():
        return (
            no_update,
            "请输入股票代码",
            "text-danger fw-bold",
            {"display": "none"},
            {"display": "none"},
            None,
        )

    full_code = complete_stock_code(code.strip())

    # 验证代码格式
    if "." not in full_code or not full_code.replace("sh.", "").replace("sz.", "").isdigit():
        return (
            no_update,
            "股票代码无效，请输入6位数字代码（如 600000 或 000001）",
            "text-danger fw-bold",
            {"display": "none"},
            {"display": "none"},
            None,
        )

    if freq_label not in FREQ_MAP or adjust_label not in ADJUST_MAP:
        return (
            no_update,
            "请选择有效的周期和复权方式",
            "text-danger fw-bold",
            {"display": "none"},
            {"display": "none"},
            None,
        )

    freq = FREQ_MAP[freq_label]
    adjust = ADJUST_MAP[adjust_label]

    if not start_date or not end_date:
        return (
            no_update,
            "请选择开始日期和结束日期",
            "text-danger fw-bold",
            {"display": "none"},
            {"display": "none"},
            None,
        )

    # baostock 要求 YYYY-MM-DD 格式，DatePicker 已返回此格式，直接使用
    df, error = fetch_stock_data(full_code, freq, adjust, start_date, end_date)

    if error:
        return (
            no_update,
            error,
            "text-danger fw-bold",
            {"display": "none"},
            {"display": "none"},
            None,
        )

    if df is None or df.empty:
        return (
            no_update,
            "未获取到任何数据",
            "text-danger fw-bold",
            {"display": "none"},
            {"display": "none"},
            None,
        )

    # 构建 DataTable
    columns = [{"name": i, "id": i} for i in df.columns]
    data_records = df.to_dict("records")

    table = dash_table.DataTable(
        id="data-table",
        columns=columns,
        data=data_records,
        row_selectable="multi",
        selected_rows=[],
        page_size=len(data_records),
        style_table={"overflowX": "auto", "maxHeight": "400px", "overflowY": "auto"},
        style_cell={
            "textAlign": "center",
            "minWidth": "80px",
            "padding": "4px 8px",
            "fontSize": "13px",
        },
        style_header={"fontWeight": "bold", "backgroundColor": "#f8f9fa"},
        style_data_conditional=[
            {"if": {"row_index": "odd"}, "backgroundColor": "#fcfcfc"},
        ],
        css=[{"selector": ".row", "rule": "margin: 0"}],
    )

    # 缓存数据（转为可JSON序列化的格式）
    cached = df.to_dict("records")
    # 转换日期为字符串
    for r in cached:
        for k, v in r.items():
            if isinstance(v, pd.Timestamp):
                r[k] = v.strftime("%Y-%m-%d")

    status_msg = f"✅ 获取成功：{full_code} | 共 {len(data_records)} 条数据 | {start_date} ~ {end_date}"

    return (
        table,
        status_msg,
        "text-success fw-bold",
        {"display": "flex"},
        {"display": "block"},
        cached,
    )


# ==================== 回调：全选 / 取消全选 ====================
@app.callback(
    Output("data-table", "selected_rows"),
    Input("select-all-btn", "n_clicks"),
    Input("deselect-all-btn", "n_clicks"),
    State("data-table", "data"),
    prevent_initial_call=True,
)
def select_deselect_all(select_clicks, deselect_clicks, table_data):
    ctx = callback_context
    if not ctx.triggered or table_data is None:
        return no_update
    btn_id = ctx.triggered[0]["prop_id"].split(".")[0]
    if btn_id == "select-all-btn":
        return list(range(len(table_data)))
    elif btn_id == "deselect-all-btn":
        return []
    return no_update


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
def manage_ma_list(
    add_clicks, reset_clicks, delete_clicks, period_values,
    ma_list, new_ma_value, delete_ids, period_ids,
):
    ctx = callback_context
    if not ctx.triggered:
        return no_update, no_update

    trigger = ctx.triggered[0]["prop_id"]

    # 添加均线
    if "add-ma-btn" in trigger:
        if new_ma_value is None or new_ma_value <= 0:
            return ma_list, no_update
        if new_ma_value not in ma_list:
            ma_list = ma_list + [new_ma_value]
        return ma_list, None

    # 恢复默认
    if "reset-ma-btn" in trigger:
        return DEFAULT_MA.copy(), None

    # 删除均线
    if "delete-ma" in trigger:
        for i, clicks in enumerate(delete_clicks):
            if clicks and clicks > 0:
                idx = delete_ids[i]["index"]
                if 0 <= idx < len(ma_list):
                    ma_list.pop(idx)
                break
        return ma_list, no_update

    # 编辑均线周期
    if "ma-period" in trigger:
        # 从所有输入框重建列表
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
            dbc.Row(
                [
                    dbc.Col(html.Span("MA", className="me-1 fw-bold small"), width="auto"),
                    dbc.Col(
                        dbc.Input(
                            id={"type": "ma-period", "index": idx},
                            type="number",
                            value=period,
                            min=1,
                            size="sm",
                            style={"width": "75px"},
                        ),
                        width="auto",
                    ),
                    dbc.Col(
                        dbc.Button(
                            "✕",
                            id={"type": "delete-ma", "index": idx},
                            size="sm",
                            color="danger",
                            outline=True,
                            className="ms-1",
                        ),
                        width="auto",
                    ),
                ],
                className="mb-1 g-1 align-items-center",
            )
        )
    return html.Div(items)


# ==================== 回调：绘制图表 ====================
@app.callback(
    Output("chart-area", "figure"),
    Output("chart-area", "style"),
    Input("plot-btn", "n_clicks"),
    State("data-table", "data"),
    State("data-table", "selected_rows"),
    State("use-all-check", "value"),
    State("ma-store", "data"),
    State("macd-fast", "value"),
    State("macd-slow", "value"),
    State("macd-signal", "value"),
    State("stock-code", "value"),
    prevent_initial_call=True,
)
def plot_chart(
    n_clicks, table_data, selected_rows, use_all,
    ma_periods, macd_fast, macd_slow, macd_signal, stock_code,
):
    if table_data is None or len(table_data) == 0:
        return go.Figure(), {"display": "none"}

    df = pd.DataFrame(table_data)
    df["date"] = pd.to_datetime(df["date"])

    # 根据选取过滤数据
    if "all" in (use_all or []) or not selected_rows or len(selected_rows) == 0:
        plot_df = df.copy()
    else:
        plot_df = df.iloc[selected_rows].copy()

    if plot_df.empty:
        return go.Figure(), {"display": "none"}

    # 排序
    plot_df = plot_df.sort_values("date").reset_index(drop=True)

    # 确保数值列正确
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

    # 创建子图：K线+成交量（上），MACD（下）
    # 使用 specs 明确指定第1行有副y轴，避免 shared_xaxes 造成的冲突
    fig = make_subplots(
        rows=2, cols=1,
        vertical_spacing=0.06,
        row_heights=[0.65, 0.35],
        subplot_titles=("K线图 & 成交量", "MACD"),
        specs=[[{"secondary_y": True}], [{"secondary_y": False}]],
        shared_xaxes=False,
    )

    # ---- 第1行：K线图（左轴） ----
    fig.add_trace(
        go.Candlestick(
            x=plot_df["date"],
            open=plot_df["open"],
            high=plot_df["high"],
            low=plot_df["low"],
            close=plot_df["close"],
            name="K线",
            increasing_line_color="#ef4444",
            decreasing_line_color="#22c55e",
            increasing_fillcolor="#ef4444",
            decreasing_fillcolor="#22c55e",
            showlegend=True,
        ),
        row=1, col=1, secondary_y=False,
    )

    # 成交量柱状图（第1行副右轴）
    vol_colors = [
        "#ef4444" if plot_df["close"].iloc[i] >= plot_df["open"].iloc[i] else "#22c55e"
        for i in range(len(plot_df))
    ]
    fig.add_trace(
        go.Bar(
            x=plot_df["date"],
            y=plot_df["volume"],
            name="成交量",
            marker_color=vol_colors,
            opacity=0.30,
            showlegend=True,
        ),
        row=1, col=1, secondary_y=True,
    )

    # 移动平均线（第1行左轴）
    ma_colors = ["#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22"]
    for i, ma in enumerate(ma_periods):
        if ma and ma > 0:
            ma_col_name = f"MA{ma}"
            plot_df[ma_col_name] = plot_df["close"].rolling(window=int(ma)).mean()
            color = ma_colors[i % len(ma_colors)]
            fig.add_trace(
                go.Scatter(
                    x=plot_df["date"],
                    y=plot_df[ma_col_name],
                    mode="lines",
                    name=f"MA{ma}",
                    line=dict(width=1.3, color=color),
                    showlegend=True,
                ),
                row=1, col=1, secondary_y=False,
            )

    # ---- 第2行：MACD 图 ----
    close = plot_df["close"].astype(float)
    ema_fast = close.ewm(span=int(macd_fast), adjust=False).mean()
    ema_slow = close.ewm(span=int(macd_slow), adjust=False).mean()
    dif = ema_fast - ema_slow
    dea = dif.ewm(span=int(macd_signal), adjust=False).mean()
    macd_bar = 2 * (dif - dea)

    fig.add_trace(
        go.Scatter(
            x=plot_df["date"], y=dif, mode="lines",
            name="DIF", line=dict(color="#3b82f6", width=1.2),
            showlegend=True,
        ),
        row=2, col=1, secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=plot_df["date"], y=dea, mode="lines",
            name="DEA", line=dict(color="#f59e0b", width=1.2),
            showlegend=True,
        ),
        row=2, col=1, secondary_y=False,
    )
    macd_colors_bar = ["#ef4444" if v >= 0 else "#22c55e" for v in macd_bar]
    fig.add_trace(
        go.Bar(
            x=plot_df["date"], y=macd_bar,
            name="MACD柱", marker_color=macd_colors_bar, opacity=0.6,
            showlegend=True,
        ),
        row=2, col=1, secondary_y=False,
    )

    # ---- 布局设置 ----
    title_code = stock_code or ""
    fig.update_layout(
        title=f"{title_code} 行情图",
        hovermode="x unified",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            font=dict(size=11),
        ),
        template="plotly_white",
        height=750,
        margin=dict(l=60, r=60, t=60, b=40),
    )

    # ---- 坐标轴 ----
    # 第1行 y 轴
    fig.update_yaxes(title_text="价格", row=1, col=1, secondary_y=False)
    fig.update_yaxes(title_text="成交量", row=1, col=1, secondary_y=True, showgrid=False)
    # 第2行 y 轴
    fig.update_yaxes(title_text="MACD", row=2, col=1, secondary_y=False, showgrid=True)

    # ---- 去掉非交易日空隙（隐藏周末） ----
    fig.update_xaxes(
        rangebreaks=[dict(bounds=["sat", "mon"])],
        row=1, col=1,
    )
    fig.update_xaxes(
        rangebreaks=[dict(bounds=["sat", "mon"])],
        row=2, col=1,
    )
    # 第1行去掉 rangeslider
    fig.update_xaxes(rangeslider_visible=False, row=1, col=1)

    return fig, {"display": "block"}


# ==================== 回调：CSV 下载 ====================
@app.callback(
    Output("download-csv", "data"),
    Input("download-btn", "n_clicks"),
    State("data-table", "data"),
    State("stock-code", "value"),
    State("freq-select", "value"),
    prevent_initial_call=True,
)
def download_csv(n_clicks, table_data, code, freq_label):
    if not table_data:
        return no_update
    df = pd.DataFrame(table_data)
    safe_code = (code or "stock").strip().replace(".", "_")
    safe_freq = (freq_label or "data").replace("/", "_")
    filename = f"{safe_code}_{safe_freq}_data.csv"
    return dcc.send_data_frame(df.to_csv, filename, index=False, encoding="utf-8-sig")


# ==================== 主程序 ====================
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8050))
    debug = os.environ.get("DEBUG", "True").lower() == "true"
    app.run(debug=debug, host="0.0.0.0", port=port)
