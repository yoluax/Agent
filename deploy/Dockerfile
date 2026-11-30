# AIGCagent 后端容器镜像（仅标准库 Python，适合腾讯云 CloudBase 云托管 / 任意容器）
FROM python:3.12-slim

# 时区（可选）
ENV TZ=Asia/Shanghai

WORKDIR /app
# 复制后端与智能体规则文件（agent.py 会读取仓库根目录的 agent.md）
COPY backend /app/backend
COPY agent.md /app/agent.md

ENV AGENT_HOST=0.0.0.0
# 云托管默认监听端口是 80，这里与之一致；如你在控制台改成 8787 再同步改这里。
ENV AGENT_PORT=80
ENV PYTHONUNBUFFERED=1

EXPOSE 80
WORKDIR /app/backend

# 注意：SQLite 数据在 /app/backend/data，容器重启会丢，正式环境请挂载持久化存储卷，
# 或用 AGENT_DB_PATH 指向持久化目录。
CMD ["python", "server.py"]
