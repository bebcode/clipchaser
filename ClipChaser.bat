@echo off
rem Installs what is missing, then opens ClipChaser in a window of its own. "--setup" only installs, and ends with the number
rem of the error (docs/hata-kodlari.md). "--repair" opens ClipChaser in any case. What uv says is in engine\setup.log.
setlocal
title ClipChaser
cd /d "%~dp0"
rem everything is installed inside this folder, so deleting the folder removes it
set "PARTS=%~dp0.uv"
rem updates.py tries a new version out in a folder of its own, with the downloads of the installed one
if defined CLIPCHASER_PARTS set "PARTS=%CLIPCHASER_PARTS%"
set "PATH=%PARTS%;%USERPROFILE%\.local\bin;%PATH%"
set "UV_PYTHON_INSTALL_DIR=%PARTS%\python"
set "UV_CACHE_DIR=%PARTS%\cache"
set "LOG=%~dp0engine\setup.log"
set "SAID=%~dp0engine\setup.last.log"
set "TROUBLE=%~dp0engine\setup.code"
set "CODE=404"
set "OPTIONS=%*"
if "%~1"=="--repair" set "OPTIONS="
>"%LOG%" echo ClipChaser setup, %DATE% %TIME%
if not exist engine\.venv (
  echo First start: downloading the rest. This takes a few minutes.
  echo Ilk acilis: kalan parcalar iniyor. Birkac dakika surer.
)
where uv >nul 2>nul
if not errorlevel 1 goto install

set "UV_UNMANAGED_INSTALL=%PARTS%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" >>"%LOG%" 2>&1
if errorlevel 1 set "CODE=401" & goto failed

:install
call :sync
if errorlevel 1 call :why & goto failed
where nvidia-smi >nul 2>nul
if errorlevel 1 goto complete
call :sync --extra gpu
if not errorlevel 1 goto complete
rem ClipChaser works without the 2 GB for the NVIDIA card. It says that they are missing, and offers to get them.
>"%TROUBLE%" echo 405
if "%~1"=="--setup" exit /b 405
goto open

:complete
if exist "%TROUBLE%" del "%TROUBLE%"
if "%~1"=="--setup" exit /b 0

:open
start "" engine\.venv\Scripts\pythonw.exe -m clipchaser --app %OPTIONS%
exit /b 0

:failed
>"%TROUBLE%" echo %CODE%
if "%~1"=="--setup" exit /b %CODE%
if "%~1"=="--repair" if exist engine\.venv\Scripts\pythonw.exe goto open
type "%LOG%"
echo.
echo ClipChaser could not start (CC-%CODE%). The reason is above.
echo ClipChaser acilamadi (CC-%CODE%). Nedeni yukarida.
pause
exit /b %CODE%

rem First without the network: after an update everything is here already. Then twice with it.
:sync
call :once --offline %*
if not errorlevel 1 exit /b 0
call :once %*
if not errorlevel 1 exit /b 0
ping -n 4 127.0.0.1 >nul
call :once %*
exit /b %errorlevel%

:once
>>"%LOG%" echo --- %TIME% uv sync %*
uv sync --project engine --no-dev --inexact %* >"%SAID%" 2>&1
set "RESULT=%errorlevel%"
type "%SAID%" >>"%LOG%"
exit /b %RESULT%

rem uv breaks its lines anywhere, so they are read without spaces. The texts of Windows are translated, their numbers are not.
:why
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t = (Get-Content -LiteralPath $env:SAID -Raw) -replace '[^\x21-\x7e]', ''; if ($t -match 'oserror(39|112)\)') { exit 402 }; if ($t -match 'oserror(5|32|33)\)') { exit 403 }; if ($t -match 'errorsendingrequest|dnserror|timedout|Failedto(fetch|download)|oserror1[01]\d\d\d\)') { exit 401 }; exit 404"
set "CODE=%errorlevel%"
if "%CODE%"=="1" set "CODE=404"
exit /b 0
