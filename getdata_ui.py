import tkinter as tk
from tkinter import messagebox, ttk
import baostock as bs
import pandas as pd
import threading

# ---------- baostock 数据获取函数 ----------
def get_stock_qfq_baostock(symbol, start_date, end_date):
    """返回前复权日线 DataFrame，失败返回 None"""
    lg = bs.login()
    if lg.error_code != '0':
        raise Exception(f"登录失败: {lg.error_msg}")

    # 拼接代码（sz 或 sh）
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
        frequency="d", adjustflag="2"   # 2=前复权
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
    numeric_cols = ["open","high","low","close","volume","amount","turn","pctChg"]
    df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors="coerce")
    df["date"] = pd.to_datetime(df["date"])
    df.sort_values("date", inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df


# ---------- GUI 应用程序 ----------
class StockApp:
    def __init__(self, root):
        self.root = root
        self.root.title("A股前复权日线下载器")
        self.root.geometry("420x280")
        self.root.resizable(False, False)

        # 股票代码
        ttk.Label(root, text="股票代码:").grid(row=0, column=0, padx=10, pady=10, sticky="e")
        self.code_entry = ttk.Entry(root, width=12)
        self.code_entry.grid(row=0, column=1, padx=10, pady=10, sticky="w")
        self.code_entry.insert(0, "000001")  # 默认平安银行

        # 开始日期
        ttk.Label(root, text="开始日期:").grid(row=1, column=0, padx=10, pady=10, sticky="e")
        self.start_entry = ttk.Entry(root, width=12)
        self.start_entry.grid(row=1, column=1, padx=10, pady=10, sticky="w")
        self.start_entry.insert(0, "2025-01-01")

        # 结束日期
        ttk.Label(root, text="结束日期:").grid(row=2, column=0, padx=10, pady=10, sticky="e")
        self.end_entry = ttk.Entry(root, width=12)
        self.end_entry.grid(row=2, column=1, padx=10, pady=10, sticky="w")
        self.end_entry.insert(0, "2026-07-01")

        # 获取按钮
        self.btn = ttk.Button(root, text="获取数据", command=self.start_task)
        self.btn.grid(row=3, column=0, columnspan=2, pady=15)

        # 进度条（获取数据时显示）
        self.progress = ttk.Progressbar(root, mode="indeterminate")
        self.progress.grid(row=4, column=0, columnspan=2, padx=20, pady=5, sticky="ew")

        # 状态标签
        self.status = ttk.Label(root, text="就绪", foreground="gray")
        self.status.grid(row=5, column=0, columnspan=2, pady=5)

    def start_task(self):
        """在新线程中执行数据获取，避免界面卡死"""
        self.btn["state"] = "disabled"
        self.progress.start()
        self.status.config(text="正在获取数据，请稍候...", foreground="blue")
        thread = threading.Thread(target=self.fetch_data)
        thread.daemon = True
        thread.start()

    def fetch_data(self):
        code = self.code_entry.get().strip()
        start = self.start_entry.get().strip()
        end = self.end_entry.get().strip()

        # 简单格式校验
        if not code or not start or not end:
            self.show_result("请填写完整信息！", "red")
            return

        try:
            df = get_stock_qfq_baostock(code, start, end)
        except Exception as e:
            self.show_result(f"错误: {e}", "red")
            return

        if df is None or df.empty:
            self.show_result("未获取到任何数据，请检查代码或日期范围。", "orange")
            return

        # 保存 CSV
        filename = f"{code}_qfq_{start}_{end}.csv"
        try:
            df.to_csv(filename, index=False, encoding="utf-8-sig")
        except Exception as e:
            self.show_result(f"保存文件失败: {e}", "red")
            return

        # 成功提示
        msg = f"成功！共获取 {len(df)} 条记录\n已保存至: {filename}"
        self.show_result(msg, "green")

    def show_result(self, msg, color):
        """在主线程更新界面"""
        self.root.after(0, self._update_ui, msg, color)

    def _update_ui(self, msg, color):
        self.progress.stop()
        self.btn["state"] = "normal"
        self.status.config(text=msg, foreground=color)
        if color == "green":
            messagebox.showinfo("完成", msg)


# ---------- 启动 ----------
if __name__ == "__main__":
    root = tk.Tk()
    app = StockApp(root)
    root.mainloop()