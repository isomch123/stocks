FROM python:3.11-slim

WORKDIR /app

# 使用清华镜像加速 pip
RUN pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY mystock.py .

# 创建缓存目录
RUN mkdir -p data

# 腾讯云云托管默认使用 8080 端口
ENV PORT=8080
ENV DEBUG=False

EXPOSE 8080

CMD ["gunicorn", "mystock:server", "--bind", "0.0.0.0:8080", "--timeout", "120", "--workers", "2", "--access-logfile", "-", "--error-logfile", "-"]