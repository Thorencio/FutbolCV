"""Herramienta interactiva para calibrar la cancha (necesaria para medir en metros).

Abre un frame del video. Haces clic sobre puntos reconocibles de la cancha
(esquinas, intersecciones de líneas del área, centro...) y en la terminal indicas
a qué punto real corresponde cada uno. Con 4 o más puntos se calcula la
homografía y se muestra la cancha proyectada encima para verificarla.

Funciona para cámaras FIJAS (o casi fijas). Si la cámara se mueve, la
calibración solo vale para el encuadre donde se hizo.

Uso:
    python calibrar_cancha.py --video partido.mp4 --segundo 10

Teclas en la ventana:
    clic izquierdo  agregar punto
    z               deshacer el último punto
    Enter / q       terminar (con 4 o más puntos)
    Esc             cancelar
"""
import argparse
import json
import sys

import cv2
import numpy as np

from futbol.cancha import Cancha, Homografia

VENTANA = "Calibracion - clic en puntos de la cancha (Enter para terminar)"


def leer_argumentos():
    p = argparse.ArgumentParser(description="Calibración de la cancha")
    p.add_argument("--video", required=True)
    p.add_argument("--segundo", type=float, default=0.0, help="Momento del video a usar")
    p.add_argument("--salida", default="calibracion.json")
    p.add_argument("--largo", type=float, default=105.0, help="Largo de la cancha en metros")
    p.add_argument("--ancho", type=float, default=68.0, help="Ancho de la cancha en metros")
    return p.parse_args()


def pedir_coordenadas(referencias):
    while True:
        r = input("  ¿Qué punto es? (número de la lista, 'X Y' en metros, o Enter para descartar): ").strip()
        if not r:
            return None, None
        partes = r.replace(",", " ").split()
        try:
            if len(partes) == 1:
                nombre, xy = referencias[int(partes[0]) - 1]
                return nombre, list(xy)
            if len(partes) == 2:
                return "manual", [float(partes[0]), float(partes[1])]
        except (ValueError, IndexError):
            pass
        print("  Entrada no válida, intenta de nuevo.")


def main():
    args = leer_argumentos()
    cancha = Cancha(args.largo, args.ancho)
    referencias = cancha.puntos_referencia()

    cap = cv2.VideoCapture(args.video)
    cap.set(cv2.CAP_PROP_POS_MSEC, args.segundo * 1000)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        sys.exit("No se pudo leer el frame del video.")

    escala = min(1.0, 1500 / frame.shape[1])
    print(f"\nCancha de {args.largo} x {args.ancho} m. Origen (0,0) = esquina superior izquierda")
    print("(X a lo largo, de arco a arco; Y a lo ancho, de banda a banda).\n")
    print("Puntos de referencia:")
    for i, (nombre, (x, y)) in enumerate(referencias, 1):
        print(f"  {i:2d}. {nombre:55s} ({x:6.2f}, {y:6.2f})")
    print("\nHaz clic en la ventana sobre un punto que reconozcas. Usa al menos 4,")
    print("idealmente 6+ repartidos por la zona visible y sin que 3 queden en línea recta.\n")

    puntos = []          # dicts: nombre, imagen, cancha
    clic = []

    def al_hacer_clic(evento, x, y, *_):
        if evento == cv2.EVENT_LBUTTONDOWN:
            clic.append((x / escala, y / escala))

    cv2.namedWindow(VENTANA, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(VENTANA, al_hacer_clic)

    def redibujar(pendiente=None):
        vista = frame.copy()
        for k, p in enumerate(puntos, 1):
            x, y = map(int, p["imagen"])
            cv2.circle(vista, (x, y), 6, (0, 0, 255), -1)
            cv2.putText(vista, str(k), (x + 8, y - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        if pendiente:
            cv2.circle(vista, tuple(map(int, pendiente)), 8, (0, 255, 255), 2)
        if escala != 1.0:
            vista = cv2.resize(vista, None, fx=escala, fy=escala)
        cv2.imshow(VENTANA, vista)

    redibujar()
    while True:
        tecla = cv2.waitKey(30) & 0xFF
        if clic:
            p = clic.pop(0)
            redibujar(p)
            cv2.waitKey(1)
            print(f"Punto {len(puntos) + 1} en píxeles ({p[0]:.0f}, {p[1]:.0f})")
            nombre, xy = pedir_coordenadas(referencias)
            if xy is not None:
                puntos.append({"nombre": nombre, "imagen": [float(p[0]), float(p[1])], "cancha": xy})
                print(f"  -> {nombre} {xy}  ({len(puntos)} puntos)")
            clic.clear()
            redibujar()
        elif tecla == ord("z") and puntos:
            print(f"  Se quitó: {puntos.pop()['nombre']}")
            redibujar()
        elif tecla in (13, 10, ord("q")):
            if len(puntos) >= 4:
                break
            print(f"  Faltan puntos: tienes {len(puntos)}, necesitas al menos 4.")
        elif tecla == 27:
            sys.exit("Cancelado.")

    h = Homografia([p["imagen"] for p in puntos], [p["cancha"] for p in puntos])
    print(f"\nError medio de calibración: {h.error_reproyeccion():.2f} m "
          "(bajo 1 m está bien; si es mayor, revisa los puntos).")

    verificacion = h.dibujar_lineas(frame.copy(), cancha)
    ruta_png = args.salida.rsplit(".", 1)[0] + "_verificacion.png"
    cv2.imwrite(ruta_png, verificacion)
    vista = cv2.resize(verificacion, None, fx=escala, fy=escala) if escala != 1.0 else verificacion
    cv2.imshow(VENTANA, vista)
    print("Revisa que las líneas amarillas coincidan con las de la cancha. Presiona una tecla.")
    cv2.waitKey(0)
    cv2.destroyAllWindows()

    with open(args.salida, "w", encoding="utf-8") as f:
        json.dump({"largo": args.largo, "ancho": args.ancho, "puntos": puntos}, f,
                  indent=2, ensure_ascii=False)
    print(f"Calibración guardada en {args.salida} (verificación en {ruta_png}).")


if __name__ == "__main__":
    main()
