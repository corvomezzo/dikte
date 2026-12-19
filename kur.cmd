@echo off
rem Dikte kurulumu: bu dosyaya cift tikla.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\kurulum.ps1" %*
echo.
pause
