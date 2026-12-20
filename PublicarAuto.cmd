@echo off
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo Ambiente Python do projeto ausente.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -u publicar_auto.py
if errorlevel 1 pause
