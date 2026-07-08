import baostock as bs
import pandas as pd

# 1. 定义函数（放在脚本顶部）
def get_stock_qfq_baostock(symbol, start_date, end_date):
    """
    symbol: 纯数字代码，如 '000001'
    start_date/end_date: 'YYYY-MM-DD'
    返回前复权日K线的 DataFrame
    """
    # 登录baostock
    lg = bs.login()
    if lg.error_code != '0':
        print(f"登录失败: {lg.error_msg}")
        return None

    # 组装代码：深市加 sz.，沪市加 sh.
    if symbol.startswith(('0', '3')):
        full_code = f"sz.{symbol}"
    elif symbol.startswith('6'):
        full_code = f"sh.{symbol}"
    else:
        print("代码格式错误")
        bs.logout()
        return None

    # 查询前复权日K线（adjustflag='2' 为前复权）
    rs = bs.query_history_k_data_plus(
        full_code,
        "date,open,high,low,close,volume,amount,turn,pctChg",
        start_date=start_date, end_date=end_date,
        frequency="d", adjustflag="2"
    )

    if rs.error_code != '0':
        print(f"查询失败: {rs.error_msg}")
        bs.logout()
        return None

    # 逐行读取结果
    data_list = []
    while (rs.error_code == '0') & rs.next():
        data_list.append(rs.get_row_data())

    bs.logout()

    if not data_list:
        print("无数据返回")
        return None

    # 转为DataFrame
    df = pd.DataFrame(data_list, columns=rs.fields)

    # 数值列类型转换
    numeric_cols = ["open","high","low","close","volume","amount","turn","pctChg"]
    df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors="coerce")
    df["date"] = pd.to_datetime(df["date"])
    df.sort_values("date", inplace=True)
    df.reset_index(drop=True, inplace=True)

    return df


# 2. 主程序调用
if __name__ == "__main__":
    STOCK = "000001"          # 平安银行
    START = "2026-01-01"
    END   = "2026-07-04"

    print(f"正在获取 {STOCK} {START} 至 {END} 前复权日线...")
    df = get_stock_qfq_baostock(STOCK, START, END)

    if df is not None:
        # 保存
        df.to_csv("000001_qfq_baostock.csv", index=False, encoding="utf-8-sig")
        print(f"成功！共 {len(df)} 行，日期：{df['date'].min().date()} 至 {df['date'].max().date()}")
        print(df.head())
    else:
        print("获取失败。")