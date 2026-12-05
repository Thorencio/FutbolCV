"""Abre la app de escritorio.

    python iniciar_app.py              ventana de escritorio (o el navegador si no hay pywebview)
    python iniciar_app.py --navegador  abrir en el navegador
    python iniciar_app.py --servidor   solo servidor (por ejemplo, en un PC sin pantalla)

Mientras la app esté abierta, puedes usarla desde el teléfono conectado a la misma red WiFi:
escanea el código QR que aparece en el botón "Teléfono" de la app (o en esta terminal).
"""
import argparse
import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)


def puerto_libre(preferido):
    for p in range(preferido, preferido + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", p)) != 0:
                return p
    raise RuntimeError("No hay puertos libres")


def main():
    ap = argparse.ArgumentParser(description="Fútbol CV")
    ap.add_argument("--puerto", type=int, default=8765)
    ap.add_argument("--navegador", action="store_true", help="Abrir en el navegador en vez de una ventana")
    ap.add_argument("--servidor", action="store_true", help="Solo el servidor, sin abrir ventanas")
    args = ap.parse_args()

    import uvicorn

    from app.servidor import crear_app, url_telefono

    puerto = puerto_libre(args.puerto)
    servidor = uvicorn.Server(uvicorn.Config(crear_app(), host="0.0.0.0", port=puerto,
                                             log_level="warning"))
    hilo = threading.Thread(target=servidor.run, daemon=True)
    hilo.start()
    while not servidor.started:
        time.sleep(0.1)

    url_local = f"http://127.0.0.1:{puerto}/"
    url_tel = url_telefono(puerto)
    print("\n  ⚽ Fútbol CV está funcionando")
    print(f"  En este PC:        {url_local}")
    print(f"  Desde el teléfono: {url_tel}")
    print("  (el teléfono debe estar en la misma red WiFi que este PC)\n")
    try:
        import qrcode
        q = qrcode.QRCode(border=1)
        q.add_data(url_tel)
        q.print_ascii(invert=True)
    except Exception:
        pass

    if not args.servidor and not args.navegador:
        try:
            import webview
            webview.create_window("Fútbol CV", url_local, width=1280, height=860, min_size=(400, 600))
            webview.start()
            servidor.should_exit = True
            hilo.join(timeout=5)
            return
        except Exception as e:  # sin pywebview o sin soporte gráfico: usar el navegador
            print(f"  (No se pudo abrir la ventana de escritorio: {e}. Se usa el navegador.)")
            args.navegador = True

    if args.navegador:
        webbrowser.open(url_local)
    print("  Deja esta ventana abierta mientras uses la app. Ctrl+C para cerrar.")
    try:
        while hilo.is_alive():
            time.sleep(0.5)
    except KeyboardInterrupt:
        servidor.should_exit = True
        hilo.join(timeout=5)


if __name__ == "__main__":
    main()
