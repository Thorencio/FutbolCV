#!/bin/bash
# Mac: doble clic. Linux: ejecutar ./"Abrir Futbol CV.command" en una terminal.
cd "$(dirname "$0")"
if [ ! -x venv/bin/python ]; then
  echo "Primera vez: preparando la app. Puede tardar varios minutos..."
  python3 -m venv venv || { echo "Instala Python 3 desde https://www.python.org/downloads/"; read -r; exit 1; }
  venv/bin/python -m pip install --upgrade pip
  venv/bin/python -m pip install -r requirements.txt || { echo "Error instalando dependencias"; read -r; exit 1; }
fi
venv/bin/python iniciar_app.py
