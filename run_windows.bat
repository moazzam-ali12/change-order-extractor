@echo off
setlocal
cd /d "%~dp0"
title Change-order extractor
set PYTHONUTF8=1
set PYTHONPATH=src
chcp 65001 >nul

if exist .venv\Scripts\python.exe goto packages
echo [1/4] First-time setup. This can take a few minutes...
where py >nul 2>nul && (py -3 -m venv .venv) || (python -m venv .venv)
if not exist .venv\Scripts\python.exe (
  echo Setup failed: Python could not create .venv> last_run.txt
  goto end
)
:packages
set PY=.venv\Scripts\python.exe
%PY% -m pip install -q --disable-pip-version-check -r requirements-dev.txt > last_run.txt 2>&1
if errorlevel 1 goto end

echo [2/4] Running the automated tests...
echo === TESTS ===>> last_run.txt
%PY% -m pytest -q tests >> last_run.txt 2>&1

if not exist .env copy .env.example .env >nul
findstr /R /C:"^LLM_API_KEY=." .env >nul && goto run
echo.
echo Notepad will open. Put your API key after LLM_API_KEY= then save and close it.
start /wait notepad .env
findstr /R /C:"^LLM_API_KEY=." .env >nul && goto run
echo === NO API KEY YET ===>> last_run.txt
goto end

:run
rem Anthropic keys start with sk-ant- and need Anthropic's address.
findstr /R /C:"^LLM_API_KEY=sk-ant-" .env >nul && set LLM_BASE_URL=https://api.anthropic.com/v1
echo [3/4] Extracting the sample documents. This can take several minutes...
echo === SAMPLES ===>> last_run.txt
%PY% -m co_extract.batch samples outputs >> last_run.txt 2>&1
echo === FIXTURES ===>> last_run.txt
%PY% -m co_extract.batch tests\fixtures outputs\fixtures >> last_run.txt 2>&1
echo [4/4] Comparing with the answer key...
echo === EVALUATION ===>> last_run.txt
%PY% eval\evaluate.py >> last_run.txt 2>&1

:end
echo.
type last_run.txt
echo.
echo === FINISHED ===
echo === FINISHED ===>> last_run.txt
pause
