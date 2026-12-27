@echo off
setlocal enabledelayedexpansion

echo ========================================
echo   ABDPro008 - Build (0%% JUCE / WebUI)
echo ========================================
echo.

cd /d "%~dp0"

set "NO_PAUSE=0"
if /i "%~1"=="nopause" set "NO_PAUSE=1"

set "PATH=%PATH%;C:\Program Files\nodejs"

where cmake >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] cmake not found in PATH
    goto :fail
)

where node >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] node not found in PATH
    goto :fail
)

if exist "Source\State\parameters_schema.json" (
    echo [0/4] Checking Parameter Registry codegen sync...
    node "..\ABDShared\Scripts\registry\cli.mjs" --input Source\State\parameters_schema.json --cpp Source\Generated\ParameterRegistry.gen.h --js WebUI\src\contracts\registry.gen.js --namespace ABDPro008::Registry --check
    if !ERRORLEVEL! neq 0 goto :fail
)

if exist "wasm\build_wasm.bat" (
    echo [1/4] Building WASM DSP module...
    call wasm\build_wasm.bat
    cd /d "%~dp0"
    if %errorlevel% neq 0 (
        echo [ERROR] WASM build failed
        goto :fail
    )
) else (
    echo [1/4] wasm\build_wasm.bat not present, skipping.
)

echo [2/4] Building WebUI bundle...
if exist "node_modules\.bin\vite.cmd" (
    call node_modules\.bin\vite.cmd build --config WebUI\vite.config.js
) else if exist "WebUI\node_modules\.bin\vite.cmd" (
    call WebUI\node_modules\.bin\vite.cmd build --config WebUI\vite.config.js
) else (
    call ..\node_modules\.bin\vite.cmd build --config WebUI\vite.config.js
)
if %errorlevel% neq 0 (
    echo [ERROR] Vite build failed
    goto :fail
)

echo [3/4] Packing embedded WebUI resources...
node ..\ABDShared\Scripts\webui\build_webui.mjs --dist WebUI\dist --out Source\Plugin
if %errorlevel% neq 0 (
    echo [ERROR] build_webui.mjs failed
    goto :fail
)

echo [4/4] Configuring and building native targets (PluginWrapper)...
taskkill /F /IM ABDPro008.exe >nul 2>&1

if not exist "build-dry\CMakeCache.txt" (
    cmake -S dry -B build-dry -G "Visual Studio 18 2026" -A x64
) else (
    cmake -S dry -B build-dry
)
if %errorlevel% neq 0 (
    echo [ERROR] CMake configure failed
    goto :fail
)

cmake --build build-dry --config Release --parallel 2
if %errorlevel% neq 0 (
    echo [ERROR] Native build failed
    goto :fail
)

ctest --test-dir build-dry -C Release --output-on-failure
if %errorlevel% neq 0 (
    echo [ERROR] CTest failed
    goto :fail
)

node ..\ABDShared\Scripts\webui\verify_embedded_bundle.mjs --binary "build-dry\Release\ABDPro008.exe" --require index.html --require assets/
if %errorlevel% neq 0 (
    echo [ERROR] Embedded bundle verification failed
    goto :fail
)

echo.
echo ========================================
echo   Build completed successfully!
echo ========================================
echo.
if "%NO_PAUSE%"=="0" pause
exit /b 0

:fail
echo.
echo ========================================
echo   Build FAILED!
echo ========================================
if "%NO_PAUSE%"=="0" pause
exit /b 1
