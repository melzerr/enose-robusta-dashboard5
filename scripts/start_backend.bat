@echo off
title Electronic Nose Robusta - Backend & Web Dashboard
color 0A

cd /d "%~dp0.."

echo ===================================================================
echo   ELECTRONIC NOSE ROBUSTA - BACKEND SERVER (Port 3000)
echo ===================================================================
echo.
echo Direktori Proyek: %CD%
echo Dashboard Web   : http://localhost:3000  (platform\dasbor\)
echo Konfigurasi     : .env (Wi-Fi & ThingsBoard OTA)
echo.

if not exist ".env" (
    echo [PERINGATAN] File .env belum ditemukan! Salin .env.contoh menjadi .env terlebih dahulu.
    echo.
)

start "" /b cmd /c "timeout /t 2 /nobreak >nul & start http://localhost:3000"

if exist "target\release\enose-backend.exe" (
    echo Menjalankan target\release\enose-backend.exe ...
    target\release\enose-backend.exe
) else (
    echo Menjalankan backend via Cargo dari root workspace...
    cargo run --manifest-path Cargo.toml --release
)

pause
