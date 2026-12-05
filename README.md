<div align="center">

# ⚽ Fútbol CV

**Análisis de partidos de fútbol con visión por computadora: desde el PC y desde el teléfono.**

Sube un video, calibra la cancha con unos toques y obtén para cada jugador su distancia recorrida,
velocidad máxima, sprints, mapa de calor y recorrido. Todo en tu computador, sin servicios en la nube.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![YOLO](https://img.shields.io/badge/Detecci%C3%B3n-YOLO11-00FFFF)
![ByteTrack](https://img.shields.io/badge/Tracking-ByteTrack-orange)
![FastAPI](https://img.shields.io/badge/App-FastAPI-009688?logo=fastapi&logoColor=white)
![Plataformas](https://img.shields.io/badge/Windows%20%7C%20macOS%20%7C%20Linux-gray)
![Licencia](https://img.shields.io/badge/Licencia-AGPL--3.0-blue)

</div>

---

## Índice

- [Qué hace](#qué-hace)
- [Cómo funciona](#cómo-funciona)
- [Instalación y primer uso](#instalación-y-primer-uso)
- [Usarla desde el teléfono](#usarla-desde-el-teléfono)
- [Guía paso a paso](#guía-paso-a-paso)
- [Métricas](#métricas)
- [Qué videos funcionan mejor](#qué-videos-funcionan-mejor)
- [Rendimiento y GPU](#rendimiento-y-gpu)
- [Línea de comandos](#línea-de-comandos)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Limitaciones conocidas](#limitaciones-conocidas)
- [Hoja de ruta](#hoja-de-ruta)
- [Créditos y licencias](#créditos-y-licencias)

---

## Qué hace

| | |
|---|---|
| 🎯 **Detección y seguimiento** | Encuentra a cada jugador y la pelota en cada frame (YOLO11) y les asigna un número que se mantiene en el tiempo (ByteTrack). |
| 👕 **Separación por equipos** | Agrupa a los jugadores según el color de la camiseta. Árbitros y arqueros quedan aparte como "Otros". |
| 📐 **Calibración de cancha** | Con 4 a 8 puntos reconocibles (esquinas, áreas, centro) convierte píxeles en metros reales mediante una homografía. |
| 🗺️ **Minimapa táctico** | El video anotado muestra la vista aérea de la cancha con la posición de todos en tiempo real. |
| 📊 **Reporte por jugador** | Distancia, velocidad máxima y media, sprints, distancia a alta intensidad, mapa de calor, recorrido y gráfico de velocidad. |
| 📱 **App de escritorio + teléfono** | Se abre con doble clic en el PC y se usa desde el teléfono escaneando un código QR (misma red WiFi). |
| 🔒 **Local y privada** | Los videos y resultados nunca salen de tu computador. |

---

## Cómo funciona

```mermaid
flowchart LR
    A[🎥 Video] --> B[YOLO11<br/>detección]
    B --> C[ByteTrack<br/>seguimiento]
    C --> D[Color de camiseta<br/>K-means → equipos]
    C --> E[Homografía<br/>píxeles → metros]
    D --> F[Video anotado<br/>+ minimapa]
    E --> F
    E --> G[posiciones.csv]
    G --> H[Métricas<br/>distancia · velocidad · sprints]
    H --> I[📊 Reporte del jugador]
```

1. **Detección:** un modelo YOLO11 preentrenado (COCO) detecta personas y la pelota.
2. **Seguimiento:** ByteTrack une las detecciones entre frames y da a cada jugador un ID.
3. **Equipos:** se toma el color mediano del torso de cada jugador (sin el verde del pasto), se agrupan
   en 2 clusters con K-means y cada jugador recibe el equipo por votación a lo largo del video.
4. **Cancha:** con los puntos de calibración se calcula una homografía que lleva los pies de cada jugador
   a coordenadas en metros sobre una cancha de 105 × 68 m (configurable).
5. **Métricas:** las trayectorias se suavizan, se descartan saltos físicamente imposibles (> 43 km/h) y se
   calculan distancias, velocidades y sprints.

---

## Instalación y primer uso

**Requisito único:** [Python 3.10 o superior](https://www.python.org/downloads/).
En Windows, durante la instalación marca **"Add python.exe to PATH"**.

```bash
git clone https://github.com/Thorencio/FutbolCV.git
```

o descarga el ZIP desde el botón verde **Code → Download ZIP**.

| Sistema | Cómo abrirla |
|---|---|
| **Windows** | Doble clic en `Abrir Futbol CV.bat` |
| **macOS** | Doble clic en `Abrir Futbol CV.command` (la primera vez: clic derecho → Abrir) |
| **Linux** | `./"Abrir Futbol CV.command"` desde una terminal |

La primera vez crea un entorno virtual e instala las dependencias de forma automática (unos minutos y
~1–2 GB, principalmente PyTorch). Las siguientes veces abre en segundos. El primer análisis descarga además
el modelo YOLO elegido (de 6 a 40 MB).

La app se abre en una ventana propia. Si el sistema no soporta la ventana integrada, se abre en el navegador
y funciona igual.

<details>
<summary><b>Instalación manual (sin los lanzadores)</b></summary>

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
python iniciar_app.py
```

Opciones de `iniciar_app.py`:

| Opción | Efecto |
|---|---|
| `--navegador` | Abre la app en el navegador en vez de una ventana |
| `--servidor` | Solo el servidor, sin ventanas (por ejemplo, un PC sin pantalla) |
| `--puerto 8765` | Puerto a usar (si está ocupado, busca el siguiente libre) |

</details>

---

## Usarla desde el teléfono

El análisis corre en el PC, que es el que tiene la potencia de cálculo. El teléfono funciona como
control remoto y visor.

1. Con la app abierta en el PC, presiona **Teléfono** (arriba a la derecha).
2. Conecta el teléfono a la **misma red WiFi** y escanea el código QR con la cámara.
3. En el navegador del teléfono elige **"Agregar a pantalla de inicio"**. Queda como un ícono de app más.

Desde el teléfono puedes subir videos grabados con él, calibrar tocando la pantalla, lanzar análisis,
seguir su progreso y ver los resultados y reportes.

> **🔒 Seguridad.** Solo entra quien escanea el QR, porque lleva un código secreto que se guarda como cookie.
> El código está en `datos/config.json`; si borras ese archivo se genera uno nuevo y hay que volver a escanear.
> Desde el mismo PC no se pide código.

**¿El teléfono no carga?**
- Windows pregunta la primera vez si permites que Python use la red: acepta para **redes privadas**.
- Comprueba que la red WiFi del PC esté marcada como *privada* y no como *pública*.
- Algunas redes de invitados o corporativas aíslan los dispositivos entre sí.

**¿Fuera de casa?** Instala [Tailscale](https://tailscale.com) (gratis) en el PC y en el teléfono, y abre
la dirección de Tailscale del PC con el mismo puerto y token.

---

## Guía paso a paso

### 1. Subir el video
En **Videos**, toca *Subir video* o arrástralo. Formatos: MP4, MOV, MKV, AVI, M4V y WEBM.

### 2. Calibrar la cancha
Toca **Calibrar** en el video:
1. Mueve el control *Momento* hasta un frame donde se vean bien las líneas.
2. Toca en la imagen un punto reconocible. Usa **+** para acercar y ser más preciso.
3. En el mapa que aparece, toca a qué punto de la cancha corresponde.
4. Repite con **4 a 8 puntos** repartidos por la zona visible, sin que queden todos en línea recta.
5. Ajusta *largo* y *ancho* si tu cancha no mide 105 × 68 m, y presiona **Guardar**.

La app dibuja las líneas de la cancha sobre la imagen para verificar el resultado: las líneas amarillas
deben calzar con las reales. El error se muestra en metros (menos de 1 m es muy bueno).

> La calibración es por video y supone que la **cámara está fija**. Si la cámara se mueve, solo vale
> para el encuadre donde se hizo.

### 3. Analizar
Toca **Analizar** y elige:

| Calidad | Modelo | Resolución | Frames | Para qué |
|---|---|---|---|---|
| **Rápida** | `yolo11n` | 960 px | 1 de cada 2 | Probar rápido |
| **Normal** | `yolo11s` | 1280 px | todos | Uso general (recomendada) |
| **Máxima** | `yolo11m` | 1920 px | todos | Jugadores lejanos y pelota; ideal con GPU |

Puedes limitar el análisis a un tramo (desde el segundo X, durante Y segundos). Los análisis se ponen en
cola y se ejecutan de a uno. Puedes cerrar la pantalla o el teléfono: el trabajo sigue en el PC.

### 4. Resultados
- **Video anotado:** número y color de equipo de cada jugador, la pelota, minimapa y leyenda.
- **Tarjetas de jugadores:** foto, número, distancia, velocidad máxima, sprints y tiempo en video.
  Se pueden filtrar por equipo y ordenar.
- **CSV:** descarga todas las posiciones frame a frame para hacer tus propios análisis.

### 5. Reporte de un jugador
Selecciona un jugador y toca **Ver reporte**. Si el tracker le asignó varios números a lo largo del video
(pasa cuando se cruza con otro o sale de cuadro), **selecciona todos sus números** y se combinan en un
solo reporte.

---

## Métricas

| Métrica | Definición |
|---|---|
| Distancia recorrida | Suma de desplazamientos de la trayectoria suavizada (m) |
| Distancia por minuto | Distancia / tiempo en que el jugador fue seguido |
| Velocidad máxima | Máximo de la velocidad suavizada en ventanas de ~0,5 s (km/h) |
| Velocidad media | Distancia / tiempo seguido (km/h) |
| Alta intensidad | Distancia recorrida a más de **19,8 km/h** |
| Sprints | Tramos a más de **25,2 km/h** que duran **al menos 1 s** |
| Mapa de calor | Tiempo pasado en cada zona de la cancha (celdas de 0,5 m con suavizado gaussiano) |
| Posición media | Promedio de las posiciones (X a lo largo, Y a lo ancho) |

Los umbrales de 19,8 y 25,2 km/h son los habituales en el análisis de rendimiento del fútbol
profesional. Se encuentran en `futbol/metricas.py` y se pueden ajustar.

**Filtros de calidad:** se descartan saltos de más de 12 m/s (errores de tracking), tramos donde el
jugador se perdió más de 1 s y posiciones a más de 5 m fuera de la cancha.

---

## Qué videos funcionan mejor

| ✅ Ideal | ⚠️ Funciona con limitaciones | ❌ No recomendado |
|---|---|---|
| Cámara **fija y elevada** a la altura de la mitad de cancha, mostrando toda la cancha o la mitad | Cámara fija baja (jugadores lejanos muy pequeños) | Transmisiones de TV con paneos, zoom y repeticiones |
| Vista panorámica de cámaras automáticas (Veo, Pixellot, Hudl, etc.) | Teléfono en trípode desde la tribuna | Videos verticales o grabados a mano |
| 1080p o más | 720p (sube la calidad a *Máxima*) | Resolución baja o mucha compresión |

**Para grabar tu propio partido:** pon el teléfono o la cámara en un trípode lo más alto posible, al
costado de la cancha y frente a la línea de mitad, apuntando un poco hacia abajo para que se vean ambas
bandas. No lo muevas durante el partido.

**Para probar sin grabar:** los clips de la competencia
[DFL – Bundesliga Data Shootout](https://www.kaggle.com/competitions/dfl-bundesliga-data-shootout/data)
de Kaggle (requiere cuenta gratuita y aceptar sus reglas) vienen de una cámara táctica amplia.

---

## Rendimiento y GPU

El análisis es intensivo. Durante el proceso la app muestra la velocidad real (frames por segundo) y el
tiempo restante estimado. En CPU, la calidad *Normal* procesa pocos frames por segundo y un partido completo
puede tardar horas: para empezar, analiza tramos de 1 a 2 minutos en calidad *Rápida*. Con una GPU el
análisis es muchas veces más rápido.

**GPU NVIDIA:** por defecto `pip` instala PyTorch sin CUDA en Windows. Para usar la GPU, después de la
primera instalación ejecuta (ajusta la versión de CUDA según [pytorch.org](https://pytorch.org/get-started/locally/)):

```bash
venv\Scripts\python -m pip install --force-reinstall torch torchvision --index-url https://download.pytorch.org/whl/cu124
```

**Mac con Apple Silicon (M1/M2/M3/M4):** se usa la aceleración del chip (MPS) automáticamente.

---

## Línea de comandos

Todo lo que hace la app también se puede usar sin interfaz, por ejemplo para procesar por lotes.

```bash
# Calibración con una ventana de OpenCV (clic en puntos + coordenadas en la terminal)
python calibrar_cancha.py --video partido.mp4 --segundo 10 --salida calibracion.json

# Análisis
python analizar_video.py --video partido.mp4 --calibracion calibracion.json \
    --inicio 60 --duracion 120 --modelo yolo11s.pt --resaltar 7

# Reporte de un jugador (uniendo varios IDs)
python reporte_jugador.py --resultados resultados --id 7,23 --nombre "Pérez"
```

<details>
<summary><b>Todas las opciones de <code>analizar_video.py</code></b></summary>

| Opción | Por defecto | Descripción |
|---|---|---|
| `--video` | — | Ruta al video (obligatoria) |
| `--salida` | `resultados` | Carpeta de salida |
| `--calibracion` | — | JSON de calibración (sin ella no hay métricas en metros) |
| `--modelo` | `yolo11s.pt` | `yolo11n/s/m/l/x.pt` o un modelo propio |
| `--tracker` | `bytetrack.yaml` | También `botsort.yaml` |
| `--imgsz` | `1280` | Resolución de inferencia |
| `--conf` | `0.25` | Confianza mínima de detección |
| `--saltar` | `1` | Procesar 1 de cada N frames |
| `--inicio` / `--duracion` | `0` / todo | Tramo a analizar, en segundos |
| `--resaltar` | — | IDs a resaltar con estela en el video |
| `--sin-video` | — | No generar el video anotado |
| `--dispositivo` | automático | `cpu`, `0` (GPU), `mps` |

</details>

**Archivos de salida:**

| Archivo | Contenido |
|---|---|
| `video_anotado.mp4` | Video con jugadores, equipos, pelota y minimapa (H.264, se reproduce en el navegador) |
| `posiciones.csv` | Una fila por detección: `frame, t, id, clase, equipo, conf, x1, y1, x2, y2, px, py, x_m, y_m` |
| `resumen_jugadores.csv` | Métricas de todos los IDs |
| `miniaturas/<id>.jpg` | Mejor recorte de cada jugador |
| `meta.json` | FPS, medidas de la cancha, colores de equipos y opciones usadas |
| `reporte_<nombre>/` | `resumen.json`, `mapa_calor.png`, `recorrido.png`, `velocidad.png` |

---

## Estructura del proyecto

```
FutbolCV/
├── Abrir Futbol CV.bat          # Lanzador Windows (instala la primera vez)
├── Abrir Futbol CV.command      # Lanzador macOS / Linux
├── iniciar_app.py               # Arranca el servidor + ventana de escritorio + QR
├── requirements.txt
│
├── app/
│   ├── servidor.py              # API FastAPI: videos, calibración, cola de análisis, reportes, QR
│   └── web/                     # Interfaz (HTML/CSS/JS sin dependencias, adaptada a teléfono)
│
├── futbol/                      # Núcleo de visión por computadora
│   ├── pipeline.py              # Detección + tracking + equipos + homografía + salida
│   ├── cancha.py                # Geometría de la cancha, homografía, minimapa
│   ├── equipos.py               # Clasificación por color de camiseta (K-means en LAB)
│   ├── metricas.py              # Trayectorias, distancias, velocidades, sprints
│   ├── reporte.py               # Gráficos del reporte (matplotlib)
│   └── visualizacion.py         # Anotaciones del video
│
├── analizar_video.py            # CLI: análisis
├── calibrar_cancha.py           # CLI: calibración con ventana de OpenCV
└── reporte_jugador.py           # CLI: reporte de un jugador
```

La carpeta `datos/` se crea al usar la app y no se sube al repositorio. Contiene los videos, las
calibraciones, los análisis, los modelos descargados y el token de acceso.

<details>
<summary><b>API del servidor</b> (para integrar con otras herramientas)</summary>

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/videos` | Lista de videos |
| `POST` | `/api/videos` | Subir video (`multipart`, campo `archivo`) |
| `DELETE` | `/api/videos/{video}` | Eliminar video |
| `GET` | `/api/videos/{video}/frame?t=10&ancho=320` | Frame en JPG |
| `GET` / `POST` / `DELETE` | `/api/videos/{video}/calibracion` | Ver, guardar o borrar la calibración |
| `GET` | `/api/cancha/referencias` | Puntos de referencia de la cancha |
| `POST` | `/api/analisis` | Nuevo análisis `{video, calidad, inicio, duracion}` |
| `GET` | `/api/analisis` | Lista de análisis con estado y progreso |
| `POST` | `/api/analisis/{id}/cancelar` | Cancelar |
| `GET` | `/api/analisis/{id}/jugadores` | Resumen de jugadores |
| `GET` | `/api/analisis/{id}/video` | Video anotado (soporta *Range*) |
| `GET` | `/api/analisis/{id}/posiciones.csv` | Datos crudos |
| `POST` | `/api/analisis/{id}/reporte` | Reporte `{ids: [7, 23], nombre}` |

Desde otro equipo, las rutas `/api/*` requieren el token (`?token=...` una vez, después queda en una cookie).

</details>

---

## Limitaciones conocidas

- **Cambios de ID:** cuando un jugador queda tapado, el tracker puede darle un número nuevo. Por eso se
  pueden unir varios números en el reporte.
- **Pelota:** el modelo genérico (COCO) la pierde con frecuencia porque es pequeña y rápida.
- **Equipos:** si ambos equipos visten colores parecidos, la separación por color falla. Arqueros y
  árbitros suelen quedar como "Otros".
- **Cámara en movimiento:** la calibración es fija, así que las métricas en metros no son confiables en
  transmisiones de TV.
- **Precisión:** depende de la calibración. Un error de 1 m afecta poco la distancia total, pero se nota en
  la velocidad máxima.

---

## Hoja de ruta

- [ ] Modelo YOLO entrenado específicamente con fútbol (jugador, arquero, árbitro, pelota)
- [ ] Detección automática de las líneas de la cancha → calibración por frame y soporte para TV
- [ ] Re-identificación de jugadores (OSNet) y lectura del número de camiseta (OCR)
- [ ] Separación de equipos con embeddings (SigLIP/CLIP) en lugar de color
- [ ] Posesión, pases, presión y formación táctica
- [ ] Comparación entre jugadores y entre partidos
- [ ] Exportar el reporte a PDF

---

## Créditos y licencias

**Fútbol CV se distribuye bajo la licencia [GNU AGPL-3.0](LICENSE).** Puedes usarlo, modificarlo y
compartirlo libremente. Si distribuyes una versión modificada, o la ofreces como servicio a otras personas
por red, debes publicar su código fuente bajo la misma licencia.

- [Ultralytics YOLO](https://github.com/ultralytics/ultralytics): detección y tracking
  (ByteTrack / BoT-SORT integrados), también bajo AGPL-3.0.
- [OpenCV](https://opencv.org), [scikit-learn](https://scikit-learn.org), [pandas](https://pandas.pydata.org),
  [matplotlib](https://matplotlib.org): visión, clustering, datos y gráficos.
- [FastAPI](https://fastapi.tiangolo.com), [pywebview](https://pywebview.flowrl.com),
  [qrcode](https://github.com/lincolnloop/python-qrcode),
  [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg): servidor, ventana de escritorio, QR y conversión de video.
- Idea del pipeline inspirada en [roboflow/sports](https://github.com/roboflow/sports).

¿Encontraste un error o tienes una idea? Abre un *issue* o un *pull request*.
