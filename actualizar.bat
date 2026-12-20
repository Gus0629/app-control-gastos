@echo off
rem Recalcula con lo capturado desde el iPhone y abre el Excel del reporte (sin abrir el sitio).
cd /d "%~dp0"
python app\generar.py
if errorlevel 1 (
  echo.
  echo Hubo un error. Revisa el mensaje de arriba.
  pause
  exit /b 1
)
start "" "reporte\Reporte Gastos.xlsx"
