@echo off
setlocal
cd /d "%~dp0\.."

powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'http://127.0.0.1:8787/health' -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
if not errorlevel 1 (
  echo 智能体服务已经在运行：http://127.0.0.1:8787
  pause
  exit /b 0
)

echo 正在启动本地智能体服务……
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" (
  "%LocalAppData%\Programs\Python\Python312\python.exe" backend\server.py
) else (
  py -3 backend\server.py
)

if errorlevel 1 (
  echo 智能体服务已退出。请检查 backend\.env 配置和上方错误信息。
  pause
)
