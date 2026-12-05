@echo off
setlocal
cd /d "%~dp0"
set "HF_HUB_DISABLE_TELEMETRY=1"
set "DO_NOT_TRACK=1"
if not exist "%~dp0.venv\Scripts\python.exe" (
  echo No se encuentra el entorno Python del proyecto.
  pause
  exit /b 1
)
"%~dp0.venv\Scripts\python.exe" -u "%~dp0procesar_encuestas.py"
if errorlevel 1 (
  echo El procesamiento no termino correctamente. Revisa los mensajes anteriores.
  pause
  exit /b 1
)
echo Procesamiento finalizado. Consulta outputs\SAGUAPAC_matriz_auditoria.xlsx
pause
