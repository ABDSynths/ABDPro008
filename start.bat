@echo off
setlocal EnableExtensions
title ABDPro008 - WebUI Dev Server

cd /d "%~dp0"

set "PORT=5345"
set "NO_BROWSER=0"
for %%A in (%*) do (
    if /i "%%~A"=="nobrowser" set "NO_BROWSER=1"
)

set "PATH=%PATH%;C:\Program Files\nodejs"

set "VITE_BIN="
if exist "node_modules\.bin\vite.cmd" set "VITE_BIN=node_modules\.bin\vite.cmd"
if not defined VITE_BIN if exist "WebUI\node_modules\.bin\vite.cmd" set "VITE_BIN=WebUI\node_modules\.bin\vite.cmd"
if not defined VITE_BIN if exist "..\node_modules\.bin\vite.cmd" set "VITE_BIN=..\node_modules\.bin\vite.cmd"
if not defined VITE_BIN (
    echo [ERROR] vite.cmd not found. Run pnpm install from the parent workspace directory.
    pause
    exit /b 1
)

echo [1/3] Cleaning up processes on port %PORT%...
for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| findstr ":%PORT% "') do (
    if not "%%a"=="0" taskkill /F /PID %%a >nul 2>&1
)
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort %PORT% -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }" >nul 2>&1

if not exist "WebUI\public\wasm\abdpro008_dsp.wasm" (
    echo [INFO] WebUI\public\wasm\abdpro008_dsp.wasm not present yet. Run build.bat or wasm\build_wasm.bat first.
)

if "%NO_BROWSER%"=="0" (
    echo [2/3] Opening http://localhost:%PORT% ...
    start "" "http://localhost:%PORT%"
) else (
    echo [2/3] nobrowser mode active.
)

echo [3/3] Starting Vite dev server on port %PORT%...
call "%VITE_BIN%" --port %PORT% --strictPort
exit /b %errorlevel%
