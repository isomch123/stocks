# 使用完整 Python 镜像（非 slim），包含 pandas/numpy 需要的 C 运行时库
FROM python:3.11

WORKDIR /app

# 安装系统依赖 + 清理缓存减小镜像体积
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# 安装所有 Python 依赖（默认 PyPI 源，腾讯云内网速度很快）
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY mystock.py .

# 创建缓存目录
RUN mkdir -p data

# CloudBase Run 自动注入 PORT=8080 会覆盖 ENV，健康检查却探测 80 端口
# 因此 CMD 中直接硬编码 80，不使用 $PORT 变量
ENV DEBUG=False
EXPOSE 80

CMD gunicorn mystock:server --bind 0.0.0.0:80 --timeout 120 --workers 2 --access-logfile - --error-logfile -
