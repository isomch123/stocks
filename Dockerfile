# 使用完整 Python 镜像（非 slim），包含 pandas/numpy 需要的 C 运行时库
FROM python:3.11

WORKDIR /app

# 安装系统依赖 + 清理缓存减小镜像体积
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# 使用清华镜像加速 pip
RUN pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple

# 先安装 numpy/pandas（大包），再装其他依赖（利用 Docker 缓存层）
COPY requirements.txt .
RUN pip install --no-cache-dir numpy pandas && \
    pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY mystock.py .

# 创建缓存目录
RUN mkdir -p data

# 腾讯云云托管默认使用 8080 端口
ENV PORT=8080
ENV DEBUG=False

EXPOSE 8080

# 使用 shell 形式 CMD 以便 $PORT 环境变量被展开
CMD gunicorn mystock:server --bind 0.0.0.0:$PORT --timeout 120 --workers 2 --access-logfile - --error-logfile -
