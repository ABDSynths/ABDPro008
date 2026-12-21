@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul

set "SCRIPT=%~dp0pro800_hw_capture.py"
if not exist "%SCRIPT%" (
  echo ERROR: No se encuentra "%SCRIPT%".
  exit /b 2
)

if not "%~1"=="" (
  python "%SCRIPT%" %*
  exit /b %ERRORLEVEL%
)

set "AUDIO_IN="
set "MIDI_OUT="
set "MIDI_CH=1"
set "CH_OFFSET=0"

:MENU
echo.
echo ========================================================
echo   ABDPro008 - Captura Hardware Behringer Pro-800
echo ========================================================
echo   Audio In  : %AUDIO_IN% (vacio = predeterminado)
echo   MIDI Out  : %MIDI_OUT% (vacio = autodetectar Pro-800)
echo   Canal MIDI: %MIDI_CH%   ^|   Channel Offset: %CH_OFFSET%
echo --------------------------------------------------------
echo   [1] Listar dispositivos MIDI y Audio (--list-devices)
echo   [2] Configurar dispositivos (Audio / MIDI / Canal / Offset)
echo   [3] Calibrar ganancia (--probe)
echo   [4] Captura rapida (--suite quick: 32 tomas, ~1.4 min)
echo   [5] Captura completa (--suite all: 177 tomas, ~7.4 min)
echo   [6] Reanudar captura existente (--resume)
echo   [7] Ver plan sin hardware (--dry-run --suite all)
echo   [0] Salir
echo ========================================================
set "OPT="
set /p "OPT=Selecciona opcion: "

if "%OPT%"=="0" exit /b 0
if "%OPT%"=="1" (
  python "%SCRIPT%" --list-devices
  pause
  goto MENU
)
if "%OPT%"=="2" goto CONFIG
if "%OPT%"=="3" (
  call :BUILD_ARGS
  python "%SCRIPT%" --probe !EXTRA_ARGS!
  pause
  goto MENU
)
if "%OPT%"=="4" (
  call :BUILD_ARGS
  python "%SCRIPT%" --suite quick !EXTRA_ARGS!
  pause
  goto MENU
)
if "%OPT%"=="5" (
  call :BUILD_ARGS
  python "%SCRIPT%" --suite all !EXTRA_ARGS!
  pause
  goto MENU
)
if "%OPT%"=="6" (
  set "OUT_DIR="
  set /p "OUT_DIR=Ruta de carpeta a reanudar (ej. hw_captures\pro800_...): "
  if "!OUT_DIR!"=="" (
    echo Carpeta vacia, cancelado.
  ) else (
    call :BUILD_ARGS
    python "%SCRIPT%" --suite all --out-dir "!OUT_DIR!" --resume !EXTRA_ARGS!
  )
  pause
  goto MENU
)
if "%OPT%"=="7" (
  python "%SCRIPT%" --dry-run --suite all
  pause
  goto MENU
)
echo Opcion no valida.
goto MENU

:CONFIG
echo.
set "TMP_IN="
set /p "TMP_IN=Indice o nombre Audio In (Enter para mantener '%AUDIO_IN%', '-' para limpiar): "
if "%TMP_IN%"=="-" (set "AUDIO_IN=") else if not "%TMP_IN%"=="" set "AUDIO_IN=%TMP_IN%"

set "TMP_MIDI="
set /p "TMP_MIDI=Indice o nombre MIDI Out (Enter para mantener '%MIDI_OUT%', '-' para auto): "
if "%TMP_MIDI%"=="-" (set "MIDI_OUT=") else if not "%TMP_MIDI%"=="" set "MIDI_OUT=%TMP_MIDI%"

set "TMP_CH="
set /p "TMP_CH=Canal MIDI 1..16 [%MIDI_CH%]: "
if not "%TMP_CH%"=="" set "MIDI_CH=%TMP_CH%"

set "TMP_OFF="
set /p "TMP_OFF=Channel Offset 0..N [%CH_OFFSET%]: "
if not "%TMP_OFF%"=="" set "CH_OFFSET=%TMP_OFF%"
goto MENU

:BUILD_ARGS
set "EXTRA_ARGS=--midi-channel %MIDI_CH% --channel-offset %CH_OFFSET%"
if not "%AUDIO_IN%"=="" set "EXTRA_ARGS=!EXTRA_ARGS! --audio-in "%AUDIO_IN%""
if not "%MIDI_OUT%"=="" set "EXTRA_ARGS=!EXTRA_ARGS! --midi-out "%MIDI_OUT%""
exit /b 0
