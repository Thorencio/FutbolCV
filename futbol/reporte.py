"""Reporte de un jugador: métricas + gráficos (usado por la app y por la línea de comandos)."""
import json
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402

from .cancha import Cancha  # noqa: E402
from .metricas import UMBRAL_ALTA_INTENSIDAD, UMBRAL_SPRINT, resumen, trayectoria  # noqa: E402

ETIQUETAS = {
    "tiempo_seguido_s": "Tiempo seguido (s)",
    "distancia_m": "Distancia recorrida (m)",
    "distancia_por_min_m": "Distancia por minuto (m)",
    "vel_media_kmh": "Velocidad media (km/h)",
    "vel_max_kmh": "Velocidad máxima (km/h)",
    "distancia_alta_intensidad_m": "Distancia a alta intensidad >19,8 km/h (m)",
    "sprints": "Sprints (>25,2 km/h, ≥1 s)",
    "distancia_sprint_m": "Distancia en sprint (m)",
    "posicion_media_x_m": "Posición media X (m)",
    "posicion_media_y_m": "Posición media Y (m)",
}


class ErrorReporte(Exception):
    pass


def generar_reporte(carpeta, ids, nombre=None):
    """Crea la carpeta reporte_<nombre> con resumen.json y gráficos. Devuelve (resumen, carpeta)."""
    carpeta = Path(carpeta)
    meta = json.loads((carpeta / "meta.json").read_text(encoding="utf-8"))
    if not meta.get("calibrado"):
        raise ErrorReporte("Este análisis se hizo sin calibrar la cancha, así que no hay medidas en "
                           "metros. Calibra el video y vuelve a analizarlo.")
    df = pd.read_csv(carpeta / "posiciones.csv")
    ids = [int(x) for x in ids]
    nombre = nombre or f"jugador_{'_'.join(map(str, ids))}"
    cancha = Cancha(meta["largo"], meta["ancho"])

    tray = trayectoria(df, ids, cancha.largo, cancha.ancho)
    if len(tray) < 5:
        raise ErrorReporte(f"No hay suficientes datos del jugador {ids}.")

    r = resumen(tray)
    eq = df[(df["clase"] == "jugador") & df["id"].isin(ids)]["equipo"].dropna()
    r = {"jugador": nombre, "ids": ids, "equipo": eq.mode().iloc[0] if not eq.empty else None, **r}

    salida = carpeta / ("reporte_" + "".join(c if c.isalnum() or c in "-_" else "_" for c in nombre))
    salida.mkdir(exist_ok=True)
    (salida / "resumen.json").write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    mapa_calor(tray, cancha, f"Mapa de calor - {nombre}", salida / "mapa_calor.png")
    recorrido(tray, cancha, f"Recorrido - {nombre}", salida / "recorrido.png")
    grafico_velocidad(tray, f"Velocidad - {nombre}", salida / "velocidad.png")
    return r, salida


def dibujar_cancha(ax, cancha):
    ax.set_facecolor("#3c8c3c")
    for linea in cancha.lineas():
        ax.plot(linea[:, 0], linea[:, 1], color="white", lw=1.2, zorder=2)
    ax.set_xlim(-3, cancha.largo + 3)
    ax.set_ylim(cancha.ancho + 3, -3)   # Y hacia abajo, igual que el minimapa
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])


def mapa_calor(tray, cancha, titulo, ruta):
    res = 0.5  # metros por celda
    bins = [int(cancha.largo / res), int(cancha.ancho / res)]
    pesos = tray["dt"].replace(0, tray["dt"].median() or 0.04)
    H, _, _ = np.histogram2d(tray["x"], tray["y"], bins=bins,
                             range=[[0, cancha.largo], [0, cancha.ancho]], weights=pesos)
    H = cv2.GaussianBlur(H.T.astype(np.float32), (0, 0), sigmaX=4 / res)
    H = np.ma.masked_less(H, H.max() * 0.01)
    fig, ax = plt.subplots(figsize=(10, 6.8))
    dibujar_cancha(ax, cancha)
    ax.imshow(H, extent=[0, cancha.largo, cancha.ancho, 0], cmap="hot", alpha=0.75,
              zorder=1, interpolation="bilinear")
    ax.scatter([tray["x"].mean()], [tray["y"].mean()], s=120, c="cyan",
               edgecolors="black", zorder=3, label="Posición media")
    ax.legend(loc="upper right")
    ax.set_title(titulo)
    fig.tight_layout()
    fig.savefig(ruta, dpi=110)
    plt.close(fig)


def recorrido(tray, cancha, titulo, ruta):
    fig, ax = plt.subplots(figsize=(10, 6.8))
    dibujar_cancha(ax, cancha)
    pts = tray[["x", "y"]].to_numpy()
    seg = np.stack([pts[:-1], pts[1:]], axis=1)
    validos = tray["dt"].to_numpy()[1:] > 0
    vel = (tray["vel"].fillna(0).to_numpy()[1:] * 3.6)[validos]
    lc = LineCollection(seg[validos], cmap="plasma", norm=plt.Normalize(0, 30), lw=2, zorder=3)
    lc.set_array(vel)
    ax.add_collection(lc)
    fig.colorbar(lc, ax=ax, label="km/h", shrink=0.8)
    ax.set_title(titulo)
    fig.tight_layout()
    fig.savefig(ruta, dpi=110)
    plt.close(fig)


def grafico_velocidad(tray, titulo, ruta):
    fig, ax = plt.subplots(figsize=(11, 4))
    v = tray["vel"] * 3.6
    ax.plot(tray["t"], v, color="#1f5fbf", lw=1.2)
    ax.axhline(UMBRAL_ALTA_INTENSIDAD * 3.6, color="orange", ls="--", lw=1, label="Alta intensidad (19,8 km/h)")
    ax.axhline(UMBRAL_SPRINT * 3.6, color="red", ls="--", lw=1, label="Sprint (25,2 km/h)")
    ax.set_xlabel("Tiempo del video (s)")
    ax.set_ylabel("Velocidad (km/h)")
    vmax = float(np.nanmax(v)) if v.notna().any() else 0.0
    ax.set_ylim(0, max(32, vmax + 2))
    ax.grid(alpha=0.3)
    ax.legend(loc="upper right")
    ax.set_title(titulo)
    fig.tight_layout()
    fig.savefig(ruta, dpi=110)
    plt.close(fig)
