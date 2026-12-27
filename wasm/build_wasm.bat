@echo off
echo =======================================================
echo      ABDPro008 - Compilacion WebAssembly (WASM)
echo =======================================================

where emcmake >nul 2>&1
if not errorlevel 1 goto :EMSDK_OK

if exist "D:\desarrollos\emsdk\emsdk_env.bat" call "D:\desarrollos\emsdk\emsdk_env.bat"
if defined EMSDK if exist "%EMSDK%\emsdk_env.bat" call "%EMSDK%\emsdk_env.bat"
if exist "C:\emsdk\emsdk_env.bat" call "C:\emsdk\emsdk_env.bat"

where emcmake >nul 2>&1
if not errorlevel 1 goto :EMSDK_OK

echo [ERROR] Emscripten SDK (emcmake) no encontrado.
exit /b 1

:EMSDK_OK
cd /d "%~dp0"
if not exist build_wasm mkdir build_wasm

echo [1/3] Configurando CMake con Emscripten (Ninja)...
call emcmake cmake -G Ninja -S . -B build_wasm -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS_RELEASE="-O2 -DNDEBUG"
if errorlevel 1 goto :ERROR

echo [2/3] Compilando modulo abdpro008_dsp...
cmake --build build_wasm --target abdpro008_dsp
if errorlevel 1 goto :ERROR

echo [3/3] Copiando abdpro008_dsp.wasm y pro008Worklet.js a WebUI/public/wasm/ y WebUI/dist/wasm/...
if not exist ..\WebUI\public\wasm mkdir ..\WebUI\public\wasm
copy /Y build_wasm\abdpro008_dsp.wasm ..\WebUI\public\wasm\abdpro008_dsp.wasm >nul
if errorlevel 1 goto :ERROR
if exist ..\WebUI\src\wasm\pro008Worklet.js copy /Y ..\WebUI\src\wasm\pro008Worklet.js ..\WebUI\public\wasm\pro008Worklet.js >nul
if not exist ..\WebUI\dist\wasm mkdir ..\WebUI\dist\wasm
copy /Y build_wasm\abdpro008_dsp.wasm ..\WebUI\dist\wasm\abdpro008_dsp.wasm >nul
if exist ..\WebUI\src\wasm\pro008Worklet.js copy /Y ..\WebUI\src\wasm\pro008Worklet.js ..\WebUI\dist\wasm\pro008Worklet.js >nul

echo =======================================================
echo  Compilacion WebAssembly ABDPro008 finalizada!
echo =======================================================
exit /b 0

:ERROR
cd ..
echo [ERROR] Fallo en la compilacion WASM de ABDPro008.
exit /b 1
