@echo off
setlocal
title ClipChaser
cd /d "%~dp0"
set "PATH=%~dp0.uv;%USERPROFILE%\.local\bin;%PATH%"
rem everything is installed inside this folder, so deleting the folder removes it
set "UV_PYTHON_INSTALL_DIR=%~dp0.uv\python"
set "UV_CACHE_DIR=%~dp0.uv\cache"
if not exist engine\.venv (
  echo First start: downloading the rest. This takes a few minutes.
  echo Ilk acilis: kalan parcalar iniyor. Birkac dakika surer.
)
where uv >nul 2>nul
if not errorlevel 1 goto start

set "UV_UNMANAGED_INSTALL=%~dp0.uv"
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
if errorlevel 1 goto failed

:start
echo Keep this window open while you use ClipChaser. / ClipChaser acikken bu pencereyi kapatma.
set "GPU="
where nvidia-smi >nul 2>nul
if not errorlevel 1 set "GPU=--extra gpu"
uv run --project engine --no-dev %GPU% clipchaser %*
if errorlevel 1 goto failed
exit /b 0

:failed
echo.
echo ClipChaser could not start. The reason is above.
pause
exit /b 1
