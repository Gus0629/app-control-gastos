@echo off
rem Recalcula el reporte con lo capturado desde el iPhone y lo abre.
cd /d "%~dp0"
python app\generar.py
if errorlevel 1 (
  echo.
  echo Hubo un error. Revisa el mensaje de arriba.
  pause
  exit /b 1
)
start "" "reporte\index.html"
