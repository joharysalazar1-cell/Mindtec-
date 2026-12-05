@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>&1
if errorlevel 1 (
  echo No se encuentra Python en PATH.
  pause
  exit /b 1
)
python -u "%~dp0transcribir_lote.py"
set "SAGUAPAC_RESULT=%errorlevel%"
if not "%SAGUAPAC_RESULT%"=="0" (
  echo Revisa el error anterior. No se confirma el lote como completado.
)
pause
exit /b %SAGUAPAC_RESULT%
