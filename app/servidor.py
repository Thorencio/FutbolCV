"""Servidor de la app: API + interfaz web. Se usa desde el PC y desde el teléfono (misma red WiFi)."""
import json
import queue
import re
import secrets
import shutil
import socket
import threading
import time
import traceback
from datetime import datetime
from io import BytesIO
from pathlib import Path

import cv2
import pandas as pd
from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from futbol.cancha import Cancha, Homografia
from futbol.pipeline import Cancelado, Opciones, analizar
from futbol.reporte import ETIQUETAS, ErrorReporte, generar_reporte

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"
VIDEOS = DATOS / "videos"
CALIBRACIONES = DATOS / "calibraciones"
ANALISIS = DATOS / "analisis"
MODELOS = DATOS / "modelos"
WEB = Path(__file__).resolve().parent / "web"
for d in (VIDEOS, CALIBRACIONES, ANALISIS, MODELOS):
    d.mkdir(parents=True, exist_ok=True)

EXTENSIONES = {".mp4", ".mov", ".avi", ".mkv", ".m4v", ".webm"}
CALIDADES = {
    "rapida": dict(modelo="yolo11n.pt", imgsz=960, saltar=2),
    "normal": dict(modelo="yolo11s.pt", imgsz=1280, saltar=1),
    "maxima": dict(modelo="yolo11m.pt", imgsz=1920, saltar=1),
}


# --------------------------------------------------------------------- config
def _config():
    ruta = DATOS / "config.json"
    if ruta.exists():
        return json.loads(ruta.read_text(encoding="utf-8"))
    cfg = {"token": secrets.token_urlsafe(12)}
    ruta.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return cfg


CONFIG = _config()
TOKEN = CONFIG["token"]


def ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # no envía nada; solo elige la interfaz de red
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def url_telefono(puerto):
    return f"http://{ip_local()}:{puerto}/?token={TOKEN}"


# ------------------------------------------------------------------- utilidades
def _nombre_seguro(nombre):
    base = re.sub(r"[^\w.\- ]", "_", Path(nombre).name, flags=re.UNICODE).strip(" .")
    return base or "video"


def _dentro(base, nombre):
    ruta = (base / nombre).resolve()
    if base.resolve() not in ruta.parents:
        raise HTTPException(400, "Ruta no válida")
    return ruta


def _video(vid):
    ruta = _dentro(VIDEOS, vid)
    if not ruta.exists():
        raise HTTPException(404, "Video no encontrado")
    return ruta


def _info_video(ruta):
    cap = cv2.VideoCapture(str(ruta))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    n = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    info = {"id": ruta.name, "fps": round(fps, 2), "duracion": round(n / fps, 1),
            "ancho": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "alto": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "tamano_mb": round(ruta.stat().st_size / 1e6, 1),
            "calibrado": (CALIBRACIONES / f"{ruta.name}.json").exists()}
    cap.release()
    return info


# --------------------------------------------------------------- cola de trabajo
class Trabajos:
    """Ejecuta los análisis de a uno (la GPU/CPU es una sola) en un hilo aparte."""

    def __init__(self):
        self.cola = queue.Queue()
        self.cancelar = {}
        self.lock = threading.Lock()
        for d in ANALISIS.iterdir():  # análisis que quedaron a medias al cerrar la app
            e = self.leer(d.name)
            if e and e["estado"] in ("en_cola", "procesando"):
                self.actualizar(d.name, estado="interrumpido", mensaje="La app se cerró durante el análisis")
        threading.Thread(target=self._bucle, daemon=True).start()

    def leer(self, aid):
        ruta = ANALISIS / aid / "estado.json"
        if not ruta.exists():
            return None
        try:
            return json.loads(ruta.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None

    def actualizar(self, aid, **cambios):
        with self.lock:
            e = self.leer(aid) or {}
            e.update(cambios)
            ruta = ANALISIS / aid / "estado.json"
            tmp = ruta.with_suffix(".tmp")
            tmp.write_text(json.dumps(e, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(ruta)
            return e

    def encolar(self, video, opciones, calibracion):
        aid = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + re.sub(r"\W", "", Path(video).stem)[:30]
        (ANALISIS / aid).mkdir(parents=True)
        self.actualizar(aid, id=aid, video=video, opciones=opciones, calibrado=bool(calibracion),
                        calibracion=calibracion, estado="en_cola", progreso=0.0,
                        mensaje="Esperando turno…", creado=time.time())
        self.cancelar[aid] = threading.Event()
        self.cola.put(aid)
        return aid

    def _bucle(self):
        while True:
            aid = self.cola.get()
            e = self.leer(aid)
            ev = self.cancelar.get(aid)
            if not e or (ev and ev.is_set()):
                continue
            self.actualizar(aid, estado="procesando", mensaje="Cargando modelo…", inicio=time.time())
            ultimo = [0.0]

            def progreso(f, aid=aid):
                if time.time() - ultimo[0] > 0.7 or f >= 1:
                    ultimo[0] = time.time()
                    self.actualizar(aid, progreso=round(f, 4))

            try:
                op = Opciones(**{**e["opciones"], "modelo": str(MODELOS / e["opciones"]["modelo"])})
                analizar(VIDEOS / e["video"], ANALISIS / aid, e.get("calibracion"), op,
                         progreso=progreso,
                         mensaje=lambda m, aid=aid: self.actualizar(aid, mensaje=m),
                         cancelar=ev.is_set)
                self.actualizar(aid, estado="terminado", progreso=1.0, mensaje="Listo",
                                fin=time.time())
            except Cancelado:
                self.actualizar(aid, estado="cancelado", mensaje="Cancelado")
            except Exception as ex:  # noqa: BLE001
                traceback.print_exc()
                self.actualizar(aid, estado="error", mensaje=f"Error: {ex}")


trabajos = None


# --------------------------------------------------------------------- la app
app = FastAPI(title="Fútbol CV", docs_url=None, redoc_url=None)


@app.middleware("http")
async def autenticacion(request: Request, call_next):
    """Desde el mismo PC no se pide nada; desde otro equipo (teléfono) se requiere el token del QR."""
    token_url = request.query_params.get("token")
    cliente = request.client.host if request.client else ""
    local = cliente in ("127.0.0.1", "::1", "localhost", "testclient")
    autorizado = local or request.cookies.get("token") == TOKEN or token_url == TOKEN
    publico = request.url.path in ("/", "/favicon.ico") or request.url.path.startswith("/web/")
    if not autorizado and not publico:
        return JSONResponse({"detail": "Sin acceso. Escanea el código QR que muestra la app en el PC."},
                            status_code=401)
    respuesta = await call_next(request)
    if token_url == TOKEN:
        respuesta.set_cookie("token", TOKEN, max_age=365 * 24 * 3600, httponly=True, samesite="lax")
    return respuesta


@app.get("/")
def inicio():
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/web", StaticFiles(directory=WEB), name="web")


@app.get("/api/info")
def info(request: Request):
    local = request.client and request.client.host in ("127.0.0.1", "::1", "testclient")
    puerto = request.url.port or 80
    return {"local": bool(local), "url_telefono": url_telefono(puerto) if local else None,
            "etiquetas": ETIQUETAS, "calidades": list(CALIDADES)}


@app.get("/api/qr.png")
def qr(request: Request):
    if not (request.client and request.client.host in ("127.0.0.1", "::1", "testclient")):
        raise HTTPException(403)
    import qrcode
    img = qrcode.make(url_telefono(request.url.port or 80), box_size=8, border=2)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png")


# ---------------------------------------------------------------------- videos
@app.get("/api/videos")
def listar_videos():
    vids = sorted((p for p in VIDEOS.iterdir() if p.suffix.lower() in EXTENSIONES),
                  key=lambda p: p.stat().st_mtime, reverse=True)
    return [_info_video(p) for p in vids]


@app.post("/api/videos")
def subir_video(archivo: UploadFile):
    nombre = _nombre_seguro(archivo.filename or "video.mp4")
    if Path(nombre).suffix.lower() not in EXTENSIONES:
        raise HTTPException(400, f"Formato no soportado. Usa: {', '.join(sorted(EXTENSIONES))}")
    destino = VIDEOS / nombre
    k = 1
    while destino.exists():
        destino = VIDEOS / f"{Path(nombre).stem} ({k}){Path(nombre).suffix}"
        k += 1
    with open(destino, "wb") as f:
        shutil.copyfileobj(archivo.file, f, length=4 * 1024 * 1024)
    cap = cv2.VideoCapture(str(destino))
    ok = cap.isOpened() and cap.read()[0]
    cap.release()
    if not ok:
        destino.unlink(missing_ok=True)
        raise HTTPException(400, "No se pudo leer el video (¿archivo dañado o códec no soportado?)")
    return _info_video(destino)


@app.delete("/api/videos/{vid}")
def borrar_video(vid: str):
    _video(vid).unlink()
    (CALIBRACIONES / f"{vid}.json").unlink(missing_ok=True)
    (CALIBRACIONES / f"{vid}.jpg").unlink(missing_ok=True)
    return {"ok": True}


@app.get("/api/videos/{vid}/frame")
def frame_video(vid: str, t: float = 0.0, ancho: int = 0):
    cap = cv2.VideoCapture(str(_video(vid)))
    cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t) * 1000)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        raise HTTPException(400, "No se pudo leer ese momento del video")
    if 0 < ancho < frame.shape[1]:
        frame = cv2.resize(frame, (ancho, int(frame.shape[0] * ancho / frame.shape[1])),
                           interpolation=cv2.INTER_AREA)
    ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return Response(jpg.tobytes(), media_type="image/jpeg")


# ----------------------------------------------------------------- calibración
@app.get("/api/cancha/referencias")
def referencias(largo: float = 105.0, ancho: float = 68.0):
    return [{"nombre": n, "x": x, "y": y} for n, (x, y) in Cancha(largo, ancho).puntos_referencia()]


@app.get("/api/cancha/lineas")
def lineas(largo: float = 105.0, ancho: float = 68.0):
    return [l.round(2).tolist() for l in Cancha(largo, ancho).lineas()]


class Punto(BaseModel):
    nombre: str
    imagen: list[float]
    cancha: list[float]


class Calibracion(BaseModel):
    largo: float = 105.0
    ancho: float = 68.0
    segundo: float = 0.0
    puntos: list[Punto]


@app.get("/api/videos/{vid}/calibracion")
def ver_calibracion(vid: str):
    _video(vid)
    ruta = CALIBRACIONES / f"{vid}.json"
    if not ruta.exists():
        raise HTTPException(404, "Sin calibración")
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos["error_m"] = round(Homografia.desde_json(ruta).error_reproyeccion(), 2)
    return datos


@app.post("/api/videos/{vid}/calibracion")
def guardar_calibracion(vid: str, cal: Calibracion):
    ruta_video = _video(vid)
    if len(cal.puntos) < 4:
        raise HTTPException(400, "Se necesitan al menos 4 puntos")
    try:
        h = Homografia([p.imagen for p in cal.puntos], [p.cancha for p in cal.puntos])
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    datos = cal.model_dump()
    (CALIBRACIONES / f"{vid}.json").write_text(json.dumps(datos, indent=2, ensure_ascii=False),
                                               encoding="utf-8")
    cap = cv2.VideoCapture(str(ruta_video))
    cap.set(cv2.CAP_PROP_POS_MSEC, cal.segundo * 1000)
    ok, frame = cap.read()
    cap.release()
    if ok:
        h.dibujar_lineas(frame, Cancha(cal.largo, cal.ancho))
        cv2.imwrite(str(CALIBRACIONES / f"{vid}.jpg"), frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return {"ok": True, "error_m": round(h.error_reproyeccion(), 2)}


@app.get("/api/videos/{vid}/calibracion/verificacion.jpg")
def verificacion(vid: str):
    ruta = _dentro(CALIBRACIONES, f"{vid}.jpg")
    if not ruta.exists():
        raise HTTPException(404)
    return FileResponse(ruta, headers={"Cache-Control": "no-store"})


@app.delete("/api/videos/{vid}/calibracion")
def borrar_calibracion(vid: str):
    (CALIBRACIONES / f"{vid}.json").unlink(missing_ok=True)
    (CALIBRACIONES / f"{vid}.jpg").unlink(missing_ok=True)
    return {"ok": True}


# -------------------------------------------------------------------- análisis
class PedidoAnalisis(BaseModel):
    video: str
    calidad: str = "normal"
    inicio: float = 0.0
    duracion: float | None = None
    resaltar: list[int] = []


@app.post("/api/analisis")
def nuevo_analisis(p: PedidoAnalisis):
    _video(p.video)
    if p.calidad not in CALIDADES:
        raise HTTPException(400, "Calidad no válida")
    cal = CALIBRACIONES / f"{p.video}.json"
    opciones = {**CALIDADES[p.calidad], "inicio": p.inicio,
                "duracion": p.duracion or None, "resaltar": p.resaltar}
    aid = trabajos.encolar(p.video, {**opciones}, str(cal) if cal.exists() else None)
    trabajos.actualizar(aid, calidad=p.calidad)
    return trabajos.leer(aid)


@app.get("/api/analisis")
def listar_analisis():
    estados = [trabajos.leer(d.name) for d in ANALISIS.iterdir() if d.is_dir()]
    return sorted([e for e in estados if e], key=lambda e: e.get("creado", 0), reverse=True)


def _analisis(aid):
    carpeta = _dentro(ANALISIS, aid)
    e = trabajos.leer(aid) if carpeta.exists() else None
    if not e:
        raise HTTPException(404, "Análisis no encontrado")
    return carpeta, e


@app.get("/api/analisis/{aid}")
def ver_analisis(aid: str):
    return _analisis(aid)[1]


@app.post("/api/analisis/{aid}/cancelar")
def cancelar_analisis(aid: str):
    _, e = _analisis(aid)
    if aid in trabajos.cancelar:
        trabajos.cancelar[aid].set()
    if e["estado"] == "en_cola":
        trabajos.actualizar(aid, estado="cancelado", mensaje="Cancelado")
    return {"ok": True}


@app.delete("/api/analisis/{aid}")
def borrar_analisis(aid: str):
    carpeta, e = _analisis(aid)
    if e["estado"] in ("procesando", "en_cola"):
        raise HTTPException(400, "Cancela el análisis antes de borrarlo")
    shutil.rmtree(carpeta)
    return {"ok": True}


@app.get("/api/analisis/{aid}/jugadores")
def jugadores(aid: str):
    carpeta, e = _analisis(aid)
    ruta = carpeta / "resumen_jugadores.csv"
    if not ruta.exists():
        raise HTTPException(400, "El análisis aún no termina")
    df = pd.read_csv(ruta)
    if df.empty:
        return {"calibrado": e.get("calibrado"), "colores": {}, "jugadores": []}
    meta = json.loads((carpeta / "meta.json").read_text(encoding="utf-8"))
    colores = {k: "#%02x%02x%02x" % (v[2], v[1], v[0]) for k, v in meta["colores_equipos_bgr"].items()}
    df["equipo"] = df["equipo"].fillna("?")
    df["miniatura"] = df["id"].map(lambda i: (carpeta / "miniaturas" / f"{i}.jpg").exists())
    return {"calibrado": meta["calibrado"], "colores": colores,
            "jugadores": json.loads(df.to_json(orient="records"))}


@app.get("/api/analisis/{aid}/miniaturas/{tid}.jpg")
def miniatura(aid: str, tid: int):
    carpeta, _ = _analisis(aid)
    ruta = carpeta / "miniaturas" / f"{tid}.jpg"
    if not ruta.exists():
        raise HTTPException(404)
    return FileResponse(ruta, headers={"Cache-Control": "max-age=86400"})


@app.get("/api/analisis/{aid}/video")
def video_anotado(aid: str):
    carpeta, _ = _analisis(aid)
    ruta = carpeta / "video_anotado.mp4"
    if not ruta.exists():
        raise HTTPException(404, "Este análisis no tiene video")
    return FileResponse(ruta, media_type="video/mp4")


@app.get("/api/analisis/{aid}/posiciones.csv")
def posiciones(aid: str):
    carpeta, _ = _analisis(aid)
    return FileResponse(carpeta / "posiciones.csv", filename=f"posiciones_{aid}.csv")


class PedidoReporte(BaseModel):
    ids: list[int]
    nombre: str | None = None


@app.post("/api/analisis/{aid}/reporte")
def reporte(aid: str, p: PedidoReporte):
    carpeta, _ = _analisis(aid)
    if not p.ids:
        raise HTTPException(400, "Elige al menos un jugador")
    try:
        r, salida = generar_reporte(carpeta, p.ids, (p.nombre or "").strip() or None)
    except ErrorReporte as e:
        raise HTTPException(400, str(e)) from e
    v = int(time.time())
    base = f"/api/analisis/{aid}/reportes/{salida.name}"
    r["graficos"] = {g: f"{base}/{g}.png?v={v}" for g in ("mapa_calor", "recorrido", "velocidad")}
    return r


@app.get("/api/analisis/{aid}/reportes/{carpeta_rep}/{archivo}")
def archivo_reporte(aid: str, carpeta_rep: str, archivo: str):
    carpeta, _ = _analisis(aid)
    ruta = _dentro(carpeta, f"{carpeta_rep}/{archivo}")
    if not ruta.exists() or ruta.suffix not in (".png", ".json"):
        raise HTTPException(404)
    return FileResponse(ruta)


def crear_app():
    global trabajos
    if trabajos is None:
        trabajos = Trabajos()
    return app
