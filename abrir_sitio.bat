@echo off
rem Abre el sitio de Control de Gastos en el navegador (http://localhost:8765).
rem Deja esta ventana abierta mientras lo usas; ciérrala para apagarlo.
title Control de Gastos
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
python app\servidor.py
if errorlevel 1 (
  echo.
  echo Hubo un error. Si dice que el puerto esta en uso, el sitio ya esta abierto: ve a http://localhost:8765
  pause
)
