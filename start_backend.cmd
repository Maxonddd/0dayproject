@echo off
rem Starts the SentinelFlow backend with every key loaded from .env
rem Usage: double-click, or run  start_backend.cmd  from any folder.

rem Always run from the project folder (where this file lives)
cd /d "%~dp0"

if not exist ".env" (
    echo [ERROR] .env not found in %CD%
    echo Create it with JWT_SECRET_KEY, EXECUTOR_API_KEY, AGENT_API_KEY,
    echo SIMULATION_API_KEY and SIMULATION_ENABLED=true
    pause
    exit /b 1
)

rem Load KEY=VALUE lines from .env (lines starting with # are skipped)
for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env") do set "%%A=%%B"

set "PORT=%~1"
if "%PORT%"=="" set "PORT=8000"

echo Starting SentinelFlow backend on http://127.0.0.1:%PORT%
echo (keys loaded from .env, request log off so the window can't freeze the server)
echo.

rem --timeout-keep-alive 30: keep idle connections open between dashboard polls
rem so they are reused instead of piling up as closed sockets on Windows
python -m uvicorn backend.api:app --port %PORT% --reload --no-access-log --timeout-keep-alive 30
