@echo off
setlocal
cd /d "%~dp0"
echo 1. Abrir plataforma de revision
echo 2. Transcribir grabaciones con la habilidad transcribir-audios
choice /C 12 /N /M "Selecciona 1 o 2: "
if errorlevel 2 (
  call "%~dp0Transcribir_SAGUAPAC.bat"
  exit /b
)
set "SAGUAPAC_PORT=8506"
set "SAGUAPAC_TRANSCRIPTION_INPUT_DIR=%USERPROFILE%\Documents\grabaciones\grabaciones Saguapac"
set "SAGUAPAC_TRANSCRIPTION_OUTPUT_DIR=%USERPROFILE%\Documents\grabaciones\Transcripcion saguapac\C_Users_%USERNAME%_Documents_grabaciones_grabaciones Saguapac"
set "SAGUAPAC_WHISPER_MODEL=large-v3"
set "SAGUAPAC_DATA_DIR=%~dp0data"
set "SAGUAPAC_DB=%~dp0data\saguapac_audit.sqlite3"
set "SAGUAPAC_AUDIO_DIR=%USERPROFILE%\Documents\grabaciones\grabaciones Saguapac"
set "HF_HOME=%~dp0model_cache"
set "HUGGINGFACE_HUB_CACHE=%~dp0model_cache\hub"
set "HF_HUB_DISABLE_TELEMETRY=1"
set "HF_HUB_DISABLE_SYMLINKS_WARNING=1"
set "HF_HUB_DISABLE_XET=1"
set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
  echo No se encuentra el entorno de Python del proyecto.
  pause
  exit /b 1
)
echo Abre http://127.0.0.1:%SAGUAPAC_PORT%/ cuando aparezca disponible.
echo Revision local con conexiones salientes bloqueadas. Importa los TXT externos desde la interfaz.
"%PYTHON%" -I -S -u "%~dp0iniciar_local.py"
pause
