@echo off
rem Dikte sunucusunu gorunur pencerede calistirir (sorun ararken). Normalde Baslat menusundeki "Dikte" yeter.
cd /d "%~dp0"
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
uv run --no-dev python -m server.main %*
pause
