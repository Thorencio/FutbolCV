@echo off
chcp 65001 >nul
title Futbol CV
cd /d "%~dp0"
if not exist "venv\Scripts\python.exe" (
  echo.
  echo  Primera vez: preparando la app. Puede tardar varios minutos...
  echo.
  py -3 -m venv venv 2>nul || python -m venv venv
  if not exist "venv\Scripts\python.exe" (
    echo  No se encontro Python. Instalalo desde https://www.python.org/downloads/
    echo  y marca la opcion "Add python.exe to PATH". Luego vuelve a abrir este archivo.
    pause
    exit /b 1
  )
  "venv\Scripts\python.exe" -m pip install --upgrade pip
  "venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo  Hubo un error instalando las dependencias.
    pause
    exit /b 1
  )
)
"venv\Scripts\python.exe" iniciar_app.py
if errorlevel 1 pause
