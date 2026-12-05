"""Pipeline completo de análisis de un video (usado por la app y por la línea de comandos)."""
import json
import shutil
import subprocess
import time
from collections import Counter, defaultdict, deque
from dataclasses import asdict, dataclass, field
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from . import visualizacion as viz
from .cancha import Cancha, Homografia
from .equipos import NOMBRES, OTRO, ClasificadorEquipos
from .metricas import resumen_todos

CLASE_PERSONA = 0   # clases COCO
CLASE_PELOTA = 32


class Cancelado(Exception):
    pass


@dataclass
class Opciones:
    modelo: str = "yolo11s.pt"
    tracker: str = "bytetrack.yaml"
    imgsz: int = 1280
    conf: float = 0.25
    saltar: int = 1
    inicio: float = 0.0
    duracion: float | None = None
    resaltar: list = field(default_factory=list)
    muestras_equipos: int = 40
    generar_video: bool = True
    dispositivo: str | None = None


def _sin_aviso(_msg):
    pass


def analizar(video, salida, calibracion=None, opciones=None, progreso=None, mensaje=None,
             cancelar=None):
    """Analiza `video` y deja los resultados en la carpeta `salida`.

    progreso(fraccion 0..1), mensaje(texto) y cancelar() -> bool son opcionales.
    Devuelve el dict de meta.json.
    """
    op = opciones or Opciones()
    progreso = progreso or (lambda f: None)
    mensaje = mensaje or _sin_aviso
    cancelar = cancelar or (lambda: False)
    from ultralytics import YOLO  # import diferido: es pesado
    if op.dispositivo is None:
        import torch
        if not torch.cuda.is_available() and getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
            op.dispositivo = "mps"  # Mac con chip Apple

    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    resaltar = {int(x) for x in op.resaltar}

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise RuntimeError(f"No se pudo abrir el video: {video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    ancho_v = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    alto_v = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    f_ini = min(int(op.inicio * fps), max(0, total - 1))
    f_fin = total if not op.duracion else min(total, f_ini + int(op.duracion * fps))
    mensaje(f"Video {ancho_v}x{alto_v} a {fps:.1f} fps, frames {f_ini}..{f_fin} de {total}")

    homografia, cancha = None, Cancha()
    if calibracion:
        homografia = Homografia.desde_json(calibracion)
        cancha = Cancha(homografia.largo, homografia.ancho)
        mensaje(f"Calibración cargada (error medio {homografia.error_reproyeccion():.2f} m)")
    else:
        mensaje("Sin calibración: no habrá distancias ni velocidades en metros")

    # ---------------------------------------------------------------- equipos
    mensaje("Aprendiendo colores de los equipos…")
    modelo_det = YOLO(op.modelo)
    clasif = ClasificadorEquipos()
    muestras = []
    n_muestras = min(op.muestras_equipos, max(1, f_fin - f_ini))
    for k, i in enumerate(np.linspace(f_ini, f_fin - 1, n_muestras)):
        if cancelar():
            raise Cancelado()
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
        ok, frame = cap.read()
        if not ok:
            continue
        r = modelo_det.predict(frame, classes=[CLASE_PERSONA], conf=max(op.conf, 0.4),
                               imgsz=op.imgsz, device=op.dispositivo, verbose=False)[0]
        for box in r.boxes.xyxy.cpu().numpy():
            muestras.append(clasif.extraer(frame, box))
        progreso(0.05 * (k + 1) / n_muestras)
    if clasif.ajustar(muestras):
        mensaje(f"Equipos aprendidos con {sum(m is not None for m in muestras)} recortes")
    else:
        mensaje("No hubo suficientes jugadores para separar equipos")
    colores = {**clasif.colores_bgr(), OTRO: viz.COLOR_OTRO}
    del modelo_det

    # ------------------------------------------------------ detección + tracking
    mensaje("Detectando y siguiendo jugadores…")
    modelo = YOLO(op.modelo)
    ruta_tmp = salida / "_video_tmp.mp4"
    escritor = None
    if op.generar_video:
        escritor = cv2.VideoWriter(str(ruta_tmp), cv2.VideoWriter_fourcc(*"mp4v"),
                                   fps / op.saltar, (ancho_v, alto_v))
    base_mini, a_px = cancha.minimapa_base()

    votos = defaultdict(Counter)
    mejores_recortes = {}             # id -> (puntaje, recorte)
    estela = deque(maxlen=int(3 * fps / op.saltar))
    registros = []
    cap.set(cv2.CAP_PROP_POS_FRAMES, f_ini)
    n, t0, procesados = f_ini, time.time(), 0
    a_procesar = max(1, (f_fin - f_ini) // op.saltar)

    try:
        while n < f_fin:
            if cancelar():
                raise Cancelado()
            ok, frame = cap.read()
            if not ok:
                break
            if (n - f_ini) % op.saltar:
                n += 1
                continue
            t = n / fps
            limpio = frame.copy()
            r = modelo.track(frame, persist=True, tracker=op.tracker,
                             classes=[CLASE_PERSONA, CLASE_PELOTA], conf=op.conf,
                             imgsz=op.imgsz, device=op.dispositivo, verbose=False)[0]
            b = r.boxes
            hay = len(b) > 0
            xyxy = b.xyxy.cpu().numpy() if hay else np.empty((0, 4))
            clases = b.cls.cpu().numpy().astype(int) if hay else np.empty(0, int)
            confs = b.conf.cpu().numpy() if hay else np.empty(0)
            ids = b.id.cpu().numpy().astype(int) if (hay and b.id is not None) else np.full(len(xyxy), -1)

            pies = (np.column_stack([(xyxy[:, 0] + xyxy[:, 2]) / 2, xyxy[:, 3]])
                    if len(xyxy) else np.empty((0, 2)))
            en_cancha = (homografia.a_cancha(pies) if homografia is not None
                         else np.full((len(pies), 2), np.nan))

            jugadores_mini, pelota_mini = [], None
            idx_pelota = [i for i in range(len(clases)) if clases[i] == CLASE_PELOTA]
            if idx_pelota:
                i = max(idx_pelota, key=lambda k: confs[k])
                cx, cy = (xyxy[i, 0] + xyxy[i, 2]) / 2, (xyxy[i, 1] + xyxy[i, 3]) / 2
                pm = homografia.a_cancha([(cx, cy)])[0] if homografia is not None else (np.nan, np.nan)
                registros.append(dict(frame=n, t=round(t, 3), id=-1, clase="pelota", equipo=None,
                                      conf=round(float(confs[i]), 3), x1=xyxy[i, 0], y1=xyxy[i, 1],
                                      x2=xyxy[i, 2], y2=xyxy[i, 3], px=cx, py=cy,
                                      x_m=pm[0], y_m=pm[1]))
                if homografia is not None:
                    pelota_mini = tuple(pm)
                if escritor:
                    viz.dibujar_pelota(frame, xyxy[i])

            for i in range(len(clases)):
                if clases[i] != CLASE_PERSONA or ids[i] < 0:
                    continue
                tid = int(ids[i])
                pred = clasif.predecir(clasif.extraer(limpio, xyxy[i])) if clasif.listo else None
                if pred is not None:
                    votos[tid][pred] += 1
                equipo = votos[tid].most_common(1)[0][0] if votos[tid] else None
                color = colores.get(equipo, viz.COLOR_SIN_EQUIPO)
                xm, ym = en_cancha[i]
                registros.append(dict(frame=n, t=round(t, 3), id=tid, clase="jugador",
                                      equipo=NOMBRES.get(equipo) if equipo is not None else None,
                                      conf=round(float(confs[i]), 3),
                                      x1=xyxy[i, 0], y1=xyxy[i, 1], x2=xyxy[i, 2], y2=xyxy[i, 3],
                                      px=pies[i, 0], py=pies[i, 1], x_m=xm, y_m=ym))
                _guardar_recorte(mejores_recortes, tid, limpio, xyxy[i], confs[i])
                es_resaltado = tid in resaltar
                if es_resaltado:
                    estela.append((int(pies[i, 0]), int(pies[i, 1])))
                if escritor:
                    viz.dibujar_jugador(frame, xyxy[i], tid, color, es_resaltado)
                if homografia is not None:
                    jugadores_mini.append((xm, ym, color, es_resaltado))

            if escritor:
                if resaltar:
                    viz.dibujar_estela(frame, list(estela))
                if homografia is not None:
                    viz.superponer(frame, viz.dibujar_minimapa(base_mini, a_px, jugadores_mini, pelota_mini))
                leyenda = {f"Equipo {NOMBRES[k]}": c for k, c in colores.items() if k != OTRO}
                if clasif.listo:
                    leyenda["Otros (arbitro/arquero)"] = viz.COLOR_OTRO
                viz.leyenda(frame, leyenda, n, t)
                escritor.write(frame)

            procesados += 1
            progreso(0.05 + 0.85 * min(1.0, procesados / a_procesar))
            if procesados % 100 == 0:
                vel = procesados / (time.time() - t0)
                mensaje(f"Frame {n}/{f_fin} ({vel:.1f} frames/s, faltan ~"
                        f"{(a_procesar - procesados) / max(vel, 1e-6) / 60:.1f} min)")
            n += 1
    finally:
        cap.release()
        if escritor:
            escritor.release()

    # ----------------------------------------------------------------- guardar
    mensaje("Guardando resultados…")
    df = pd.DataFrame(registros)
    if df.empty:
        raise RuntimeError("No se detectó nada en el video. Prueba con un modelo más grande o más calidad.")
    df.to_csv(salida / "posiciones.csv", index=False, float_format="%.3f")

    carpeta_min = salida / "miniaturas"
    carpeta_min.mkdir(exist_ok=True)
    for tid, (_, recorte) in mejores_recortes.items():
        cv2.imwrite(str(carpeta_min / f"{tid}.jpg"), recorte, [cv2.IMWRITE_JPEG_QUALITY, 85])

    if homografia is not None:
        resumen_todos(df, cancha.largo, cancha.ancho).to_csv(salida / "resumen_jugadores.csv", index=False)
    else:
        _resumen_sin_metros(df).to_csv(salida / "resumen_jugadores.csv", index=False)

    if escritor:
        mensaje("Preparando el video para verlo en el navegador…")
        progreso(0.92)
        _convertir_para_web(ruta_tmp, salida / "video_anotado.mp4")

    meta = {
        "video": str(video), "fps": fps, "saltar": op.saltar,
        "largo": cancha.largo, "ancho": cancha.ancho,
        "calibrado": homografia is not None,
        "colores_equipos_bgr": {NOMBRES[k]: list(v) for k, v in colores.items()},
        "opciones": asdict(op),
    }
    (salida / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    progreso(1.0)
    return meta


def _guardar_recorte(mejores, tid, frame, box, conf):
    x1, y1, x2, y2 = [int(v) for v in box]
    h, w = y2 - y1, x2 - x1
    puntaje = h * w * float(conf)
    if tid in mejores and mejores[tid][0] >= puntaje:
        return
    m = int(0.15 * h)
    H, W = frame.shape[:2]
    recorte = frame[max(0, y1 - m):min(H, y2 + m), max(0, x1 - m):min(W, x2 + m)]
    if recorte.size == 0:
        return
    escala = 160 / recorte.shape[0]
    recorte = cv2.resize(recorte, None, fx=escala, fy=escala,
                         interpolation=cv2.INTER_CUBIC if escala > 1 else cv2.INTER_AREA)
    mejores[tid] = (puntaje, recorte)


def _resumen_sin_metros(df):
    filas = []
    for tid, g in df[df["clase"] == "jugador"].groupby("id"):
        eq = g["equipo"].dropna()
        filas.append({"id": int(tid), "equipo": eq.mode().iloc[0] if not eq.empty else "?",
                      "tiempo_seguido_s": round(float(g["t"].max() - g["t"].min()), 1)})
    return pd.DataFrame(filas).sort_values("tiempo_seguido_s", ascending=False)


def ruta_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def _convertir_para_web(origen, destino):
    """Convierte a H.264 para que se reproduzca en navegadores y teléfonos."""
    exe = ruta_ffmpeg()
    if exe:
        r = subprocess.run([exe, "-y", "-loglevel", "error", "-i", str(origen), "-c:v", "libx264",
                            "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p",
                            "-movflags", "+faststart", str(destino)], capture_output=True)
        if r.returncode == 0:
            Path(origen).unlink(missing_ok=True)
            return
    shutil.move(str(origen), str(destino))  # sin ffmpeg: queda en mp4v (se puede descargar)
