"""Métricas físicas a partir de las posiciones (en metros) de cada jugador."""
import numpy as np
import pandas as pd

VEL_MAX_FISICA = 12.0          # m/s: por encima de esto es un error de tracking
UMBRAL_ALTA_INTENSIDAD = 19.8 / 3.6   # m/s (19,8 km/h)
UMBRAL_SPRINT = 25.2 / 3.6            # m/s (25,2 km/h)
DURACION_MIN_SPRINT = 1.0             # s
HUECO_MAX = 1.0                       # s: si el jugador se pierde más que esto, no se cuenta el tramo


def trayectoria(df, ids, largo=105.0, ancho=68.0):
    """Trayectoria suavizada de un jugador (uno o varios IDs que corresponden a la misma persona).

    Devuelve un DataFrame con: frame, t, x, y (metros suavizados), dt, paso (m), vel (m/s).
    """
    ids = set(int(i) for i in ids)
    d = df[(df["clase"] == "jugador") & (df["id"].isin(ids))].dropna(subset=["x_m", "y_m"])
    if d.empty:
        return pd.DataFrame(columns=["frame", "t", "x", "y", "dt", "paso", "vel"])
    # si dos IDs aparecen en el mismo frame (solapamiento), se promedian
    d = (d.groupby("frame", as_index=False)
           .agg(t=("t", "first"), x_m=("x_m", "mean"), y_m=("y_m", "mean"))
           .sort_values("t"))
    margen = 5.0
    dentro = d["x_m"].between(-margen, largo + margen) & d["y_m"].between(-margen, ancho + margen)
    d = d[dentro].reset_index(drop=True)
    if len(d) < 2:
        d = d.rename(columns={"x_m": "x", "y_m": "y"})
        d["dt"], d["paso"], d["vel"] = 0.0, 0.0, np.nan
        return d

    paso_t = float(np.median(np.diff(d["t"]))) or 0.04
    n = max(3, int(round(0.4 / paso_t)) | 1)  # ventana impar de ~0,4 s
    for c in ("x", "y"):
        d[c] = (d[f"{c}_m"].rolling(n, center=True, min_periods=1).median()
                           .rolling(n, center=True, min_periods=1).mean())

    dt = d["t"].diff()
    paso = np.hypot(d["x"].diff(), d["y"].diff())
    vel = paso / dt
    valido = (dt > 0) & (dt <= HUECO_MAX) & (vel <= VEL_MAX_FISICA)
    d["dt"] = np.where(valido, dt, 0.0)
    d["paso"] = np.where(valido, paso, 0.0)
    v = pd.Series(np.where(valido, vel, np.nan))
    nv = max(1, int(round(0.5 / paso_t)))
    d["vel"] = v.rolling(nv, center=True, min_periods=1).mean()
    return d[["frame", "t", "x", "y", "dt", "paso", "vel"]]


def resumen(tray):
    """Resumen de rendimiento físico a partir de una trayectoria."""
    if tray.empty or tray["dt"].sum() == 0:
        return {"tiempo_seguido_s": 0.0, "distancia_m": 0.0}
    tiempo = float(tray["dt"].sum())
    distancia = float(tray["paso"].sum())
    vel = tray["vel"].fillna(0)
    alta = float(tray.loc[vel >= UMBRAL_ALTA_INTENSIDAD, "paso"].sum())

    # sprints: tramos continuos sobre el umbral que duren al menos 1 s
    en_sprint = vel >= UMBRAL_SPRINT
    grupos = (en_sprint != en_sprint.shift()).cumsum()
    sprints = 0
    dist_sprint = 0.0
    for _, g in tray[en_sprint].groupby(grupos[en_sprint]):
        if g["dt"].sum() >= DURACION_MIN_SPRINT:
            sprints += 1
            dist_sprint += float(g["paso"].sum())

    return {
        "tiempo_seguido_s": round(tiempo, 1),
        "distancia_m": round(distancia, 1),
        "distancia_por_min_m": round(distancia / (tiempo / 60), 1) if tiempo > 0 else 0.0,
        "vel_media_kmh": round(distancia / tiempo * 3.6, 2) if tiempo > 0 else 0.0,
        "vel_max_kmh": round(float(vel.max()) * 3.6, 1),
        "distancia_alta_intensidad_m": round(alta, 1),
        "sprints": sprints,
        "distancia_sprint_m": round(dist_sprint, 1),
        "posicion_media_x_m": round(float(tray["x"].mean()), 1),
        "posicion_media_y_m": round(float(tray["y"].mean()), 1),
    }


def resumen_todos(df, largo=105.0, ancho=68.0, min_segundos=3.0):
    """Tabla con el resumen de cada ID de jugador seguido al menos `min_segundos`."""
    filas = []
    jugadores = df[df["clase"] == "jugador"]
    for tid, g in jugadores.groupby("id"):
        r = resumen(trayectoria(df, [tid], largo, ancho))
        if r.get("tiempo_seguido_s", 0) < min_segundos:
            continue
        equipo = g["equipo"].dropna()
        r = {"id": int(tid),
             "equipo": equipo.mode().iloc[0] if not equipo.empty else "?",
             **r}
        filas.append(r)
    tabla = pd.DataFrame(filas)
    if not tabla.empty:
        tabla = tabla.sort_values("distancia_m", ascending=False).reset_index(drop=True)
    return tabla
