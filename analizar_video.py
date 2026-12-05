"""Versión de línea de comandos del análisis (la app usa el mismo código).

    python analizar_video.py --video partido.mp4 --calibracion calibracion.json
"""
import argparse
from pathlib import Path

import pandas as pd

from futbol.pipeline import Opciones, analizar


def main():
    p = argparse.ArgumentParser(description="Análisis de video de fútbol")
    p.add_argument("--video", required=True)
    p.add_argument("--salida", default="resultados")
    p.add_argument("--calibracion")
    p.add_argument("--modelo", default="yolo11s.pt")
    p.add_argument("--tracker", default="bytetrack.yaml")
    p.add_argument("--imgsz", type=int, default=1280)
    p.add_argument("--conf", type=float, default=0.25)
    p.add_argument("--saltar", type=int, default=1)
    p.add_argument("--inicio", type=float, default=0.0)
    p.add_argument("--duracion", type=float)
    p.add_argument("--resaltar", type=str, help="ID(s) a resaltar, ej: 7 o 7,15")
    p.add_argument("--muestras-equipos", type=int, default=40)
    p.add_argument("--sin-video", action="store_true")
    p.add_argument("--dispositivo", default=None)
    a = p.parse_args()

    op = Opciones(modelo=a.modelo, tracker=a.tracker, imgsz=a.imgsz, conf=a.conf, saltar=a.saltar,
                  inicio=a.inicio, duracion=a.duracion,
                  resaltar=[int(x) for x in a.resaltar.split(",")] if a.resaltar else [],
                  muestras_equipos=a.muestras_equipos, generar_video=not a.sin_video,
                  dispositivo=a.dispositivo)
    meta = analizar(a.video, a.salida, a.calibracion, op, mensaje=print)

    tabla = pd.read_csv(Path(a.salida) / "resumen_jugadores.csv")
    if meta["calibrado"] and not tabla.empty:
        cols = ["id", "equipo", "tiempo_seguido_s", "distancia_m", "vel_max_kmh", "sprints"]
        print("\nJugadores con más distancia recorrida:")
        print(tabla[cols].head(10).to_string(index=False))
    print(f"\nListo. Resultados en {Path(a.salida).resolve()}")
    print(f"Reporte de un jugador: python reporte_jugador.py --resultados {a.salida} --id <ID>")


if __name__ == "__main__":
    main()
