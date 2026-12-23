@echo off
setlocal
cd /d "%~dp0"
title Try one change order
set PYTHONUTF8=1
set PYTHONPATH=src
chcp 65001 >nul

if not exist .venv\Scripts\python.exe (
  echo Please run run_windows.bat once first.
  goto end
)
if "%~1"=="" (
  echo Drag a PDF or .txt file and drop it onto try_one_file.bat
  goto end
)
findstr /R /C:"^LLM_API_KEY=sk-ant-" .env >nul 2>nul && set LLM_BASE_URL=https://api.anthropic.com/v1

echo Reading "%~nx1". This usually takes under a minute...
echo.
.venv\Scripts\python.exe -m co_extract "%~f1"
echo.
echo Lines starting with "review:" say why a person should check it.

:end
echo.
pause
