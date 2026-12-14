@echo off
setlocal enabledelayedexpansion

echo ======================================================================
echo FocusStudyAgent - Full Stack Orchestration Launcher
echo ======================================================================

set REPO_ROOT=%~dp0..
set PYTHON_VENV=%REPO_ROOT%\python_backend\.venv\Scripts\python.exe
set NODE_EXE=C:\Users\ADMIN\AppData\Local\Microsoft\WinGet\Packages\OpenJS.NodeJS.LTS_Microsoft.Winget.Source_8wekyb3d8bbwe\node-v24.20.0-win-x64\node.exe
set NPM_CMD=C:\Users\ADMIN\AppData\Local\Microsoft\WinGet\Packages\OpenJS.NodeJS.LTS_Microsoft.Winget.Source_8wekyb3d8bbwe\node-v24.20.0-win-x64\npm.cmd

rem Check Python virtualenv
if not exist "%PYTHON_VENV%" (
    echo [ERROR] Python virtual environment not found at %PYTHON_VENV%
    echo Please run setup first.
    exit /b 1
)

rem Check Node.js binary
if not exist "%NODE_EXE%" (
    rem Fallback to PATH node
    where node >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Node.js not found in PATH or standard WinGet location.
        exit /b 1
    ) else (
        set NODE_EXE=node
    )
)

echo [1/2] Starting Python FastAPI Backend on http://127.0.0.1:8000 ...
start "FocusStudyAgent - Python Backend" /D "%REPO_ROOT%\python_backend" "%PYTHON_VENV%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --log-level info

rem Give backend a moment to initialize
timeout /t 3 /nobreak >nul

echo [2/2] Starting Node.js Express Gateway on http://127.0.0.1:3000 ...
start "FocusStudyAgent - Node.js Gateway" /D "%REPO_ROOT%\node_server" "%NODE_EXE%" src/server.js

echo.
echo ======================================================================
echo FocusStudyAgent services are running:
echo   - Web Dashboard / UI:    http://localhost:3000
echo   - Node.js API Gateway:   http://localhost:3000/api
echo   - Python AI Core:        http://127.0.0.1:8000
echo   - Interactive API Docs:  http://127.0.0.1:8000/docs
echo ======================================================================
echo Press any key to stop all background server windows.
pause >nul

echo Stopping services...
taskkill /FI "WINDOWTITLE eq FocusStudyAgent - Python Backend*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq FocusStudyAgent - Node.js Gateway*" /F >nul 2>&1
echo Services stopped.
