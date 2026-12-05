@echo off
setlocal
"%~dp0.venv\Scripts\python.exe" -I -S -u "%~dp0Continuar_Transcripciones.py" %*
exit /b %errorlevel%
