FROM python:3.12-slim

ENV TZ=Asia/Shanghai
ENV PYTHONUNBUFFERED=1
ENV AGENT_HOST=0.0.0.0
ENV AGENT_PORT=80

WORKDIR /app
COPY backend /app/backend
COPY agent.md /app/agent.md

EXPOSE 80
WORKDIR /app/backend

CMD ["python", "server.py"]
