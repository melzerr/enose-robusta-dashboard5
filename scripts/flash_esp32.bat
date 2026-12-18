@echo off
setlocal enabledelayedexpansion
title Flash ESP32-S3 E-Nose (Wi-Fi & ThingsBoard OTA)
color 0B

cd /d "%~dp0.."

REM Muat variabel dari .env lokal (WIFI_SSID, WIFI_PASSWORD, THINGSBOARD_TOKEN, SERIAL_PORT)
if exist ".env" (
    for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
        set "line=%%A"
        if not "!line!"=="" if not "!line:~0,1!"=="#" (
            set "%%A=%%B"
        )
    )
)

if "%SERIAL_PORT%"=="" set SERIAL_PORT=COM6

echo ===================================================================
echo   FLASH FIRMWARE ESP32-S3 (BARE-METAL NO_STD + OTA A/B)
echo ===================================================================
echo.
echo  Port Serial    : %SERIAL_PORT%
echo  Wi-Fi SSID     : %WIFI_SSID%
echo  ThingsBoard    : %THINGSBOARD_HOST%
echo.
echo  [1] Build & Flash langsung dari source esp32/ (memakai Wi-Fi .env saat ini)
echo  [2] Flash prebuilt firmware\bin\firmware_v1.2.0.bin (ThingsBoard OTA)
echo  [3] Flash prebuilt firmware\bin\firmware_v1.0.8.bin
echo  [4] Buka Serial Monitor (espflash monitor --port %SERIAL_PORT%)
echo  [5] Keluar
echo.
set /p opt="Pilih opsi [1-5] (default: 1): "

if "%opt%"=="" set opt=1
if "%opt%"=="1" goto build_flash
if "%opt%"=="2" goto flash120
if "%opt%"=="3" goto flash108
if "%opt%"=="4" goto monitor
if "%opt%"=="5" goto exit

:build_flash
echo.
echo === Mem-build dan mem-flash firmware ESP32-S3 dengan WIFI_SSID=%WIFI_SSID% ===
pushd esp32
cargo build --release
if errorlevel 1 (
    echo [ERROR] Build firmware gagal. Pastikan toolchain xtensa-esp32s3-none-elf (espup) sudah terpasang.
    popd
    goto finish
)
espflash flash --port %SERIAL_PORT% --partition-table partisi.csv --monitor target\xtensa-esp32s3-none-elf\release\esp32-coffee
popd
goto finish

:flash120
echo.
echo === Reset otadata & Flash firmware\bin\firmware_v1.2.0.bin ke %SERIAL_PORT% ===
espflash erase-region --port %SERIAL_PORT% --chip esp32s3 0xd000 0x2000
espflash write-bin --port %SERIAL_PORT% --chip esp32s3 0x10000 "firmware\bin\firmware_v1.2.0.bin"
goto finish

:flash108
echo.
echo === Reset otadata & Flash firmware\bin\firmware_v1.0.8.bin ke %SERIAL_PORT% ===
espflash erase-region --port %SERIAL_PORT% --chip esp32s3 0xd000 0x2000
espflash write-bin --port %SERIAL_PORT% --chip esp32s3 0x10000 "firmware\bin\firmware_v1.0.8.bin"
goto finish

:monitor
echo.
echo === Membuka Serial Monitor ESP32-S3 (%SERIAL_PORT%) ===
espflash monitor --port %SERIAL_PORT%
goto finish

:finish
echo.
echo Selesai!
pause
:exit
